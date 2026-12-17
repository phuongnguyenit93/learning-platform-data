# Chuyển phép tính sang IJobParallelFor với NativeArray và xác nhận kết quả trong sai số cho phép

Trong một trò chơi Unity, hệ AI có thể tính **điểm ảnh hưởng theo khoảng cách** cho hàng nghìn NPC, đạn hoặc vị trí ứng viên. Vòng lặp `for` trên main thread cho kết quả đúng nhưng có thể làm tăng CPU frame time khi dữ liệu lớn. `IJobParallelFor` cho phép chia các phép tính **độc lập theo chỉ số** lên Job System, kết hợp Burst để tối ưu mã số học. Tuy nhiên, việc chuyển tính toán sang job mang theo hai nghĩa vụ: **quản lý bộ nhớ/đồng bộ an toàn** và **kiểm chứng kết quả số thực**.

Một sai lầm là so hai mảng `float` bằng `expected == actual` rồi kết luận phiên bản Burst “sai” vì khác vài đơn vị ở chữ số thập phân cuối. Sai lầm ngược lại là cho phép độ lệch quá lớn, khiến thuật toán thay đổi kết quả gameplay nhưng test vẫn PASS. Bài này xây một **CPU reference** và một **IJobParallelFor** cùng xử lý `NativeArray`, sau đó kiểm từng phần tử bằng **ngưỡng sai số tuyệt đối cộng sai số tương đối**, bao gồm xử lý `NaN` và `Infinity`.

Bài thuộc chương **Đo hiệu năng Jobs và ECS** của **GAME_UNITY**: phát triển và phát hành trò chơi với Unity, tổ chức Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ đo một phép tính thuần dữ liệu, **không yêu cầu chuyển dự án sang ECS**. Hệ ECS/DOTS có thể dùng cùng tư duy về dữ liệu liên tục và job dependencies, nhưng không phải điều kiện để triển khai ví dụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện vòng lặp có iteration độc lập phù hợp `IJobParallelFor.Execute(int index)`.
- Tạo đầu vào/đầu ra bằng `NativeArray<T>`, sử dụng `[ReadOnly]` và `[WriteOnly]` đúng ý nghĩa.
- Tách **CPU reference**, **parallel job** và **bộ so sánh kết quả** thành các trách nhiệm riêng.
- Gọi `Schedule(length, batchSize)`, giữ `JobHandle` và chỉ đọc output sau `Complete()`.
- Quản lý `Allocator.Persistent`/`TempJob`, giải phóng bằng `Dispose()` khi không còn job sử dụng.
- Hiểu vì sao floating-point operations trên CPU/Burst/thiết bị khác nhau có thể không khớp từng bit.
- Sử dụng **absolute tolerance** và **relative tolerance** phù hợp cả giá trị gần 0 và giá trị có độ lớn khác nhau.
- Loại `NaN`, `Infinity` và dữ liệu đầu vào không hợp lệ khỏi việc “so gần đúng” thông thường.
- Viết Edit Mode test với **oracle tính tay**, không chỉ cho CPU reference và job tự so lẫn nhau.
- So sánh CPU-only và Job-only trên **Player mục tiêu**, theo dõi CPU Timeline, worker threads, GC và frame median/p95.
- Đưa ra quyết định giữ vòng lặp CPU khi overhead Job System lớn hơn phần việc được chia.

## 2. Bài toán ví dụ và kết quả cần bảo toàn

Cho tập `N` vị trí `P[i]` và hệ số ảnh hưởng `W[i]`, một điểm quan sát `C`. Điểm ảnh hưởng của phần tử thứ `i` được định nghĩa:

\[
\Delta_i=P[i]-C,\qquad
s_i=\frac{W[i]}{\sqrt{1+\Delta_i\cdot\Delta_i}}.
\]

Với `W[i] >= 0` và các tọa độ hữu hạn, công thức cho kết quả hữu hạn, không âm. Nó **không mô phỏng vật lý/AI hoàn chỉnh**; chỉ là một phép tính thường gặp trong các hệ **ưu tiên mục tiêu, độ ảnh hưởng âm thanh, mật độ spawn hoặc chi phí tương tác theo khoảng cách**. Điều kiện `+1` dưới căn tránh chia cho 0 khi vị trí trùng tâm.

| Index | `P[i]` | `W[i]` | Khoảng cách bình phương | Điểm dự kiến xấp xỉ |
| --- | --- | ---: | ---: | ---: |
| 0 | `(0, 0, 0)` | 1 | 0 | 1,000000 |
| 1 | `(3, 4, 0)` | 2 | 25 | 0,392232 |
| 2 | `(0, 0, 10)` | 0 | 100 | 0 |
| 3 | `(-2, 0, 1)` | 0,7 | 5 | 0,285774 |

Ở đây `C=(0,0,0)`. Kết quả phần tử 1 là `2/sqrt(26)`, phần tử 3 là `0,7/sqrt(6)`. Các giá trị này trở thành **oracle kiểm thử độc lập**: nếu cả bản CPU lẫn Job có cùng bug, chúng vẫn phải bị phát hiện khi so với đáp án toán học.

### 2.1. Tại sao vòng lặp này có thể song song?

Mỗi phần tử chỉ đọc `P[i]`, `W[i]` và `C`, rồi ghi **`Output[i]`**. Không iteration nào cần `Output[j]` với `j != i`, và không có tài nguyên mutable dùng chung.

```mermaid
flowchart LR
    A["Main thread<br/>chuẩn bị Positions, Weights"]
    B["IJobParallelFor<br/>Execute(0), Execute(1), ..."]
    C["NativeArray<float><br/>JobOutput[i]"]
    D["JobHandle.Complete()<br/>đủ quyền đọc"]
    E["So với CPU reference<br/>abs + relative tolerance"]
    A --> B --> C --> D --> E
```

**Không đưa `GameObject` hoặc `Transform` vào job.** Nếu vị trí đến từ các Component, đọc chúng ở main thread để tạo snapshot trước khi schedule, hoặc dùng một hệ dữ liệu native làm nguồn chính. `IJobParallelFor` không cho phép tùy ý gọi `Transform.position`, `GetComponent` hoặc `Physics.Raycast` từ worker.

## 3. Chuyển đổi đúng bắt đầu bằng CPU reference

Trước khi tối ưu, phải có đường tính toán đủ đơn giản để kiểm bằng mắt. CPU reference cũng cần:

- **Cùng đầu vào** với job: cùng vị trí, cùng trọng số và cùng tâm; không lấy dữ liệu ở hai frame khác nhau.
- **Cùng công thức**: không âm thầm chuyển từ khoảng cách 3D sang 2D, từ căn bậc hai sang khoảng cách bình phương hoặc đổi đơn vị.
- **Tách output**: `ReferenceOutput` và `JobOutput` là hai mảng khác nhau để worker không ghi đè kết quả chuẩn.
- **Không đổi source data khi job chạy**: `Positions` và `Weights` giữ nguyên tới khi job Complete.
- **Oracle độc lập** cho các trường hợp đơn giản: điểm tại tâm, điểm đúng khoảng cách đã biết và trọng số bằng 0.

Một vòng lặp CPU tối giản:

```csharp
for (int i = 0; i < positions.Length; i++)
{
    referenceOutput[i] = FalloffMath.Evaluate(
        positions[i], center, weights[i]);
}
```

Trong bài lab, cả reference và job gọi **một hàm toán học thuần** để bảo đảm không có hai định nghĩa công thức khác nhau. Điều đó không thay thế **test độc lập bằng kết quả tính tay** ở mục 9.

## 4. NativeArray và quyền truy cập của job

`NativeArray<float3>` chứa các vector giá trị unmanaged; `NativeArray<float>` chứa hệ số và kết quả. Chúng giúp job xử lý dữ liệu **không phụ thuộc managed object graph** và có safety checks khi dùng Job System.

| Dữ liệu | Ai ghi? | Ai đọc? | Quy tắc |
| --- | --- | --- | --- |
| `Positions` | Main thread trước khi schedule. | CPU reference và job. | Job khai báo `[ReadOnly]`. |
| `Weights` | Main thread trước khi schedule. | CPU reference và job. | Job khai báo `[ReadOnly]`. |
| `ReferenceOutput` | CPU reference trên main. | Bộ so sánh/consumer trên main. | Không truyền vào job ví dụ. |
| `JobOutput` | Mỗi `Execute(i)` ghi `JobOutput[i]`. | Bộ so sánh/consumer sau Complete. | `[WriteOnly]` và không ghi chung một index. |
| `Center` | Main thread tạo value type. | Tất cả iterations đọc cùng bản giá trị. | Field `float3` truyền trong job struct. |

**`[ReadOnly]` không có nghĩa main được sửa `Positions` trong lúc job đọc.** Sau khi schedule, Unity Job Safety System có thể từ chối truy cập buffer từ main cho đến khi job hoàn tất và được Complete. Thay đổi dữ liệu đang được worker sử dụng có nguy cơ tạo kết quả không nhất quán.

### 4.1. Vì sao không dùng shared counter?

Sai:

```csharp
// Không làm kiểu này bên trong nhiều Execute(index):
// resultCount[0]++; // các worker cùng ghi => data race.
```

Đúng: mỗi iteration ghi `JobOutput[index]`; sau `Complete()`, main thread có thể tổng hợp `sum` hoặc schedule **reduction job** phụ thuộc vào handle của job trước. Không tắt safety checks chỉ để truy cập chéo container.

### 4.2. Allocator và vòng đời

| Allocator | Thích hợp | Quy tắc quan trọng |
| --- | --- | --- |
| `Allocator.Temp` | Scratch ngắn trên main thread. | Không dùng nó như buffer truyền vào scheduled job. |
| `Allocator.TempJob` | Job/fixture ngắn, thường kết thúc trong vài frame. | Giải phóng trong **4 frame** theo hướng dẫn Unity. |
| `Allocator.Persistent` | Các buffer dùng lại trong nhiều frame. | Owner phải `Dispose()` rõ ràng khi hết vòng đời. |

Một `NativeArray` không tự giải phóng vùng native chỉ vì C# GC thu hồi wrapper hoặc bạn set biến thành `default`. **`Complete` trước `Dispose`** nếu có job pending. Khi job được lên lịch giải phóng bằng `Dispose(JobHandle)`, phải quản lý handle giải phóng cuối; bài lab dùng chuỗi đồng bộ dễ kiểm hơn.

## 5. Mã 1 — Hàm toán học, kiểm sai số và IJobParallelFor

Tạo file `Assets/Scripts/Jobs/FalloffKernel.cs`. Cần **Jobs**, **Collections**, **Mathematics** và **Burst** packages/namespaces tương thích với Unity project. Các package có thể được cài sẵn hoặc cần thêm qua Package Manager; kiểm `.asmdef` references khi dự án dùng assembly definitions.

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

public static class FalloffMath
{
    // Phép tính thuần: không nhận GameObject/Transform.
    public static float Evaluate(
        float3 position, float3 center, float weight)
    {
        float3 delta = position - center;
        return weight / math.sqrt(1f + math.lengthsq(delta));
    }

    // Chạy trên main thread của test/validator,
    // không gọi từ Job.
    public static bool IsClose(
        float expected, float actual,
        float absoluteTolerance, float relativeTolerance)
    {
        if (float.IsNaN(expected) || float.IsNaN(actual) ||
            float.IsInfinity(expected) || float.IsInfinity(actual))
            return false;

        if (absoluteTolerance < 0f || relativeTolerance < 0f)
            return false;

        float difference = math.abs(expected - actual);
        float scale = math.max(
            math.abs(expected), math.abs(actual));

        return difference <=
            absoluteTolerance + relativeTolerance * scale;
    }
}

// Dùng cùng hàm Evaluate như CPU reference,
// nhưng chạy theo nhiều chỉ số độc lập.
[BurstCompile]
public struct FalloffParallelJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    [ReadOnly] public NativeArray<float> Weights;
    [WriteOnly] public NativeArray<float> Output;
    public float3 Center;

    public void Execute(int index)
    {
        Output[index] = FalloffMath.Evaluate(
            Positions[index], Center, Weights[index]);
    }
}
```

**Đọc code theo hợp đồng:**

1. `Evaluate` là hàm thuần; cùng input → cùng công thức. Không có allocations managed, side effects hoặc truy cập Scene.
2. `IsClose` dùng `absTol + relTol × max(|expected|, |actual|)`; từ chối `NaN/Infinity` và tolerance âm.
3. `[BurstCompile]` đánh dấu job để Burst biên dịch khi package/config hỗ trợ.
4. `Positions`/`Weights` chỉ đọc. `Output[index]` chỉ được một iteration sở hữu, không có shared mutable state.
5. `Execute(index)` có thể chạy **bất kỳ thứ tự nào**; vì thế không được dựa vào việc index 0 chạy trước index 1.

**Giới hạn áp dụng của hàm so:** dữ liệu bài lab nằm trong khoảng hữu hạn vừa phải. Với các phép tính có độ lớn gần giới hạn `float`, phép trừ `expected - actual` hoặc tính `relativeTolerance × scale` có thể overflow; khi kiểm hệ khoa học/tọa độ cực lớn, nên tính chênh lệch bằng `double` và thiết kế hợp đồng riêng. Còn trong game, cần đặc biệt kiểm **đơn vị và ý nghĩa gameplay** của sai số.

## 6. Mã 2 — MonoBehaviour chạy ba chế độ CPU, Job và Compare

Tạo `Assets/Scripts/Jobs/FalloffComparisonLab.cs`. Script **tạo dữ liệu cố định trong `OnEnable`**, chỉ cấp phát `NativeArray` một lần và tái sử dụng nhiều frame. Ba chế độ:

- **Compare:** chạy cả CPU reference và Job trên **cùng input**, kiểm từng output; chỉ để **kiểm tính đúng**, không dùng số frame time của chế độ này để so tốc độ.
- **CpuOnly:** chỉ tính bằng vòng `for` CPU, tạo baseline hiệu năng.
- **JobOnly:** chỉ chạy `IJobParallelFor`, đo chi phí schedule/complete và worker.

```csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

public sealed class FalloffComparisonLab : MonoBehaviour
{
    public enum RunMode
    {
        Compare,
        CpuOnly,
        JobOnly
    }

    [Header("Experiment")]
    [SerializeField, Range(1, 200000)]
    private int elementCount = 16384;
    [SerializeField, Range(1, 256)]
    private int batchSize = 64;
    [SerializeField]
    private RunMode mode = RunMode.Compare;

    [Header("Numerical agreement")]
    [SerializeField, Min(0f)]
    private float absoluteTolerance = 0.00001f;
    [SerializeField, Min(0f)]
    private float relativeTolerance = 0.0001f;

    private static readonly ProfilerMarker CpuMarker =
        new ProfilerMarker("Falloff.CPU");
    private static readonly ProfilerMarker ScheduleMarker =
        new ProfilerMarker("Falloff.Schedule");
    private static readonly ProfilerMarker CompleteMarker =
        new ProfilerMarker("Falloff.Complete");
    private static readonly ProfilerMarker VerifyMarker =
        new ProfilerMarker("Falloff.Verify");
    private static readonly ProfilerMarker ConsumeMarker =
        new ProfilerMarker("Falloff.Consume");

    private NativeArray<float3> positions;
    private NativeArray<float> weights;
    private NativeArray<float> referenceOutput;
    private NativeArray<float> jobOutput;

    private JobHandle pendingHandle;
    private bool jobPending;
    private bool frameReady;
    private bool loggedMismatch;
    private RunMode frameMode;

    private static readonly float3 Center =
        new float3(1.25f, -0.5f, 2.75f);

    public int LastMismatchCount { get; private set; }
    public float LastMaximumAbsoluteError { get; private set; }
    public float LastMaximumRelativeError { get; private set; }
    public double LastChecksum { get; private set; }

    private void OnEnable()
    {
        // Kích thước cố định trong mỗi lần enable.
        int n = Mathf.Clamp(elementCount, 1, 200000);

        positions = new NativeArray<float3>(
            n, Allocator.Persistent);
        weights = new NativeArray<float>(
            n, Allocator.Persistent);
        referenceOutput = new NativeArray<float>(
            n, Allocator.Persistent);
        jobOutput = new NativeArray<float>(
            n, Allocator.Persistent);

        // Deterministic input, không phụ thuộc Random global
        // hoặc Transform của scene.
        for (int i = 0; i < n; i++)
        {
            positions[i] = new float3(
                (i % 97) * 0.11f - 5f,
                (i % 31) * 0.07f - 1f,
                (i % 53) * 0.13f - 3f);
            weights[i] = 0.1f + (i % 11) * 0.15f;
        }

        frameReady = false;
        jobPending = false;
        loggedMismatch = false;
    }

    private void Update()
    {
        if (!positions.IsCreated || jobPending)
            return;

        frameMode = mode; // Chốt mode cho cả frame này.

        if (frameMode != RunMode.JobOnly)
        {
            using (CpuMarker.Auto())
            {
                for (int i = 0; i < positions.Length; i++)
                {
                    referenceOutput[i] = FalloffMath.Evaluate(
                        positions[i], Center, weights[i]);
                }
            }
        }

        if (frameMode != RunMode.CpuOnly)
        {
            var job = new FalloffParallelJob
            {
                Positions = positions,
                Weights = weights,
                Output = jobOutput,
                Center = Center
            };

            using (ScheduleMarker.Auto())
            {
                pendingHandle = job.Schedule(
                    positions.Length, Mathf.Max(1, batchSize));
            }

            jobPending = true;
        }

        frameReady = true;
    }

    private void LateUpdate()
    {
        if (!frameReady)
            return;

        if (jobPending)
        {
            using (CompleteMarker.Auto())
                pendingHandle.Complete();

            jobPending = false;
        }

        LastMismatchCount = 0;
        LastMaximumAbsoluteError = 0f;
        LastMaximumRelativeError = 0f;

        if (frameMode == RunMode.Compare)
        {
            using (VerifyMarker.Auto())
            {
                for (int i = 0; i < positions.Length; i++)
                {
                    float expected = referenceOutput[i];
                    float actual = jobOutput[i];
                    bool valid = !float.IsNaN(expected) &&
                                 !float.IsNaN(actual) &&
                                 !float.IsInfinity(expected) &&
                                 !float.IsInfinity(actual);

                    if (valid)
                    {
                        float difference = Mathf.Abs(expected - actual);
                        float scale = Mathf.Max(
                            Mathf.Abs(expected), Mathf.Abs(actual));

                        LastMaximumAbsoluteError =
                            Mathf.Max(LastMaximumAbsoluteError, difference);
                        if (scale > 0f)
                        {
                            LastMaximumRelativeError =
                                Mathf.Max(
                                    LastMaximumRelativeError,
                                    difference / scale);
                        }
                    }

                    if (!FalloffMath.IsClose(
                        expected, actual,
                        absoluteTolerance, relativeTolerance))
                    {
                        LastMismatchCount++;
                    }
                }
            }

            // Không spam Console mỗi frame khi có lỗi.
            if (LastMismatchCount > 0 && !loggedMismatch)
            {
                loggedMismatch = true;
                Debug.LogError(
                    "Falloff mismatch count: " +
                    LastMismatchCount, this);
            }
        }

        // Cùng một thao tác tiêu thụ cho hai mode benchmark.
        NativeArray<float> selected =
            frameMode == RunMode.CpuOnly
                ? referenceOutput : jobOutput;

        using (ConsumeMarker.Auto())
        {
            double sum = 0d;
            for (int i = 0; i < selected.Length; i++)
                sum += selected[i];

            LastChecksum = sum;
        }

        frameReady = false;
    }

    private void OnDisable()
    {
        // Nếu component bị tắt sau Schedule nhưng trước
        // LateUpdate, phải Complete trước Dispose.
        if (jobPending)
        {
            pendingHandle.Complete();
            jobPending = false;
        }

        frameReady = false;
        if (positions.IsCreated) positions.Dispose();
        if (weights.IsCreated) weights.Dispose();
        if (referenceOutput.IsCreated) referenceOutput.Dispose();
        if (jobOutput.IsCreated) jobOutput.Dispose();
    }
}
```

### 6.1. Đọc luồng thực thi

| Thời điểm | Compare | CpuOnly | JobOnly |
| --- | --- | --- | --- |
| `OnEnable` | Khởi tạo dữ liệu deterministic. | Như nhau. | Như nhau. |
| `Update` | Chạy CPU rồi Schedule Job. | Chỉ vòng CPU. | Chỉ Schedule Job. |
| `LateUpdate` | Complete, so từng phần tử. | Không chờ Job. | Complete để đọc Job output. |
| `Consume` | Tổng hợp Job output. | Tổng hợp CPU output. | Tổng hợp Job output. |
| `OnDisable` | Hoàn tất job còn pending, Dispose. | Dispose. | Hoàn tất pending, Dispose. |

**Vì sao tách `Schedule` ở Update và `Complete` ở LateUpdate?** Main thread có cơ hội làm công việc khác ở giữa hai callback; đây là **cơ hội chạy chồng lấn**, không phải bảo đảm. Nếu test chỉ có một component thì khoảng công việc xen giữa có thể rất nhỏ. Đọc Timeline để thấy job thực thi ở đâu và có marker chờ hay không.

**Giới hạn của lab:** `elementCount` không được thay đổi trong Play Mode khi buffers đã tạo. Thay đổi cỡ mẫu → dừng Play/re-enable component để cấp lại NativeArrays; trong ứng dụng thật cần một owner xử lý capacity resize bằng `Complete → Dispose → Allocate`. Script giả định allocation/scheduling thành công; sản phẩm cần xử lý thêm lỗi khởi tạo từng phần, job pending và thay đổi vòng đời bất thường.

### 6.2. Kết quả cần quan sát

Trong chế độ **Compare**, Console không xuất hiện lỗi mismatch, `LastMismatchCount = 0`; `LastMaximumAbsoluteError` và `LastMaximumRelativeError` là số đo quan sát, không phải ngưỡng PASS duy nhất. Khi chuyển **CpuOnly/JobOnly**, `LastChecksum` phải tương đương trong sai số phù hợp, nhưng **không tự kết luận từ checksum** vì nhiều sai lệch có thể triệt tiêu nhau. Chế độ Compare kiểm **từng phần tử** mới là chuẩn xác nhận.

## 7. Thiết lập Scene và chạy thực hành

Tạo Scene `FalloffJobLab`:

```text
FalloffJobLab
├── Main Camera
└── FalloffExperiment (FalloffComparisonLab)
```

1. Tạo hai file code ở mục 5 và 6 trong `Assets/Scripts/Jobs/`, kiểm compile không lỗi. Mở Package Manager kiểm **Jobs/Collections, Mathematics, Burst** trong phạm vi package phù hợp với bản Unity của dự án.
2. Gắn `FalloffComparisonLab` vào GameObject `FalloffExperiment`; đặt `Element Count = 16.384`, `Batch Size = 64`, `Mode = Compare`, `Absolute Tolerance = 1e-5`, `Relative Tolerance = 1e-4`.
3. Chạy Play Mode; trong Inspector ở Debug mode hoặc một GUI debug, quan sát `LastMismatchCount`. Các public properties **không tự xuất hiện như serialized fields trong Inspector mặc định**; để đọc, đặt breakpoint hoặc dùng Debug UI riêng. Trong demo, script chỉ ghi Console nếu phát hiện mismatch.
4. Thử `Element Count = 128`, `4.096`, `65.536` (dừng Play rồi đặt lại trước khi chạy). Mỗi lần phải kiểm đúng logic trước khi so tốc độ.
5. Đổi `Mode = CpuOnly` rồi `JobOnly`, giữ nguyên `Element Count`/`Batch Size` và điều kiện đo.
6. Mở **Window > Analysis > Profiler > CPU Usage**; xem các marker `Falloff.CPU`, `Falloff.Schedule`, `Falloff.Complete`, `Falloff.Verify` và `Falloff.Consume` ở **Hierarchy** và **Timeline**.
7. Tạo Development Player, kiểm trên thiết bị mục tiêu. Khi benchmark, **không dùng Compare mode** vì nó chạy cả hai đường và kiểm từng output mỗi frame.

**Bài lab cố ý không sử dụng GameObject targets** để tránh chi phí `Transform.position` và biến động Scene che thời gian tính toán. Nếu game thực có Transform, hãy đo **bước snapshot vào NativeArray** như một khoản riêng; một job tính nhanh nhưng copy dữ liệu tốn hơn vẫn có thể làm toàn frame chậm hơn.

## 8. Xác nhận sai số: tuyệt đối và tương đối

Kiểm số thực thường dùng:

\[
\left|a-b\right|
\le
\varepsilon_{\text{abs}}
+
\varepsilon_{\text{rel}}\max(|a|,|b|).
\]

Trong bài, `a` là CPU reference; `b` là Job output; `εabs` và `εrel` **không âm**. Phép so này cho phép:

- **Giá trị gần 0:** absolute tolerance chi phối, tránh phép chia cho gần 0 làm relative error khó diễn giải.
- **Giá trị lớn hơn:** relative tolerance cho phép ngưỡng thay đổi theo độ lớn; không áp một sai số tuyệt đối bất hợp lý cho mọi đơn vị.
- **Giá trị vừa phải:** cả hai đóng góp và việc chọn ngưỡng phải có lý do từ gameplay.

### 8.1. Ví dụ tính tay với ngưỡng minh họa

Chọn `εabs = 0,00001`, `εrel = 0,0001`:

| CPU reference `a` | Job output `b` | Sai số tuyệt đối | Ngưỡng gần đúng | PASS? |
| --- | --- | ---: | ---: | --- |
| 1,000000 | 1,000050 | 0,000050 | 0,000110 | Có |
| 1,000000 | 1,000500 | 0,000500 | 0,000110 | Không |
| 0,000000 | 0,000008 | 0,000008 | 0,000010 | Có |
| 0,000000 | 0,000020 | 0,000020 | 0,000010 | Không |
| 1000,0000 | 1000,0500 | 0,050000 | 0,100015 | Có |
| 1000,0000 | 1000,2000 | 0,200000 | 0,100030 | Không |

Các giá trị **1000** trong bảng chỉ minh họa công thức so sánh, **nằm ngoài miền output thường gặp của dữ liệu lab**. Đây là **ngưỡng giả định**, không phải “sai số chuẩn cho mọi Burst job”.

### 8.2. Chọn tolerance theo đơn vị và quy tắc game

| Dữ liệu | Sai số hợp lý phải dựa vào | Cạm bẫy |
| --- | --- | --- |
| Điểm ảnh hưởng chuẩn hóa [0,1] | Khoảng cách giữa các quyết định/threshold gameplay. | Tolerance quá rộng có thể đổi mục tiêu được chọn. |
| Vị trí mét | Khoảng sai lệch cho phép về animation/physics/camera. | 1e-4 m có thể phù hợp hệ này nhưng không phải collision authority khác. |
| Góc quay | Đơn vị radian/độ và phép so modulo 360°. | So trực tiếp 359,999° với 0,001° gây “lệch 359,998°” sai nghĩa. |
| Quaternion | Khoảng cách góc hoặc `abs(dot(q1,q2))`. | `q` và `-q` mô tả cùng một rotation, so từng thành phần dễ báo sai. |
| Số nguyên ID, index, inventory count | **Khớp chính xác**. | Không nên dùng floating tolerance cho identity/currency dạng int. |
| Dữ liệu lặp tích lũy qua nhiều frame | Error bound theo thời gian và thuật toán. | Sai số nhỏ mỗi tick có thể cộng dồn hoặc bị khuếch đại. |

**Đừng chỉ chọn epsilon đủ lớn để tất cả test PASS.** Hãy bắt đầu bằng **độ chính xác do gameplay cần**, thử giá trị ở biên quyết định, rồi nới ngưỡng chỉ khi có bằng chứng sai số số học hợp lý và không làm thay đổi hành vi.

### 8.3. NaN, Infinity và signed zero

- `NaN` không biểu diễn một kết quả điểm ảnh hưởng hợp lệ; phép so chuẩn như `NaN == NaN` là false. Bộ `IsClose` **trả false** cho cả expected/actual là NaN.
- `Infinity` có thể xuất hiện khi overflow, chia cho 0 trong công thức khác hoặc dữ liệu đầu vào bất thường; bài lab coi là **lỗi**, kể cả hai bên đều Infinity.
- `+0f` và `-0f` có bit sign khác nhưng nhiều phép so số học coi bằng nhau. Nếu ý nghĩa application phụ thuộc signed zero, đó là **hợp đồng riêng**, không dùng so gần đúng mặc định.
- Một giá trị `NaN` có thể làm điều kiện `difference > tolerance` trả false; vì vậy **phải kiểm finite trước**, không chỉ nhìn hiệu tuyệt đối.

## 9. Edit Mode test: kiểm oracle độc lập, rồi so CPU và Job

Tạo test assembly Edit Mode qua **Unity Test Framework/Test Runner** và file `Assets/Tests/EditMode/FalloffJobTests.cs`. Test dùng `Allocator.TempJob`, hoàn tất `JobHandle` rồi Dispose trong cùng vòng chạy. Kết quả toán học được tính độc lập bằng `Mathf.Sqrt` cho các trường hợp dễ kiểm.

```csharp
using NUnit.Framework;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

public sealed class FalloffJobTests
{
    [Test]
    public void ParallelJob_AgreesWithOracleAndCpuReference()
    {
        const int count = 4;
        NativeArray<float3> points = default;
        NativeArray<float> weights = default;
        NativeArray<float> output = default;
        JobHandle handle = default;
        bool scheduled = false;

        try
        {
            points = new NativeArray<float3>(
                count, Allocator.TempJob);
            weights = new NativeArray<float>(
                count, Allocator.TempJob);
            output = new NativeArray<float>(
                count, Allocator.TempJob);

            points[0] = new float3(0f, 0f, 0f);
            points[1] = new float3(3f, 4f, 0f);
            points[2] = new float3(0f, 0f, 10f);
            points[3] = new float3(-2f, 0f, 1f);

            weights[0] = 1f;
            weights[1] = 2f;
            weights[2] = 0f;
            weights[3] = 0.7f;

            var job = new FalloffParallelJob
            {
                Positions = points,
                Weights = weights,
                Output = output,
                Center = float3.zero
            };

            handle = job.Schedule(count, 2);
            scheduled = true;
            handle.Complete();
            scheduled = false;

            // Oracle độc lập với shared helper Evaluate.
            float[] oracle =
            {
                1f,
                2f / Mathf.Sqrt(26f),
                0f,
                0.7f / Mathf.Sqrt(6f)
            };

            for (int i = 0; i < count; i++)
            {
                float cpu = FalloffMath.Evaluate(
                    points[i], float3.zero, weights[i]);

                Assert.IsTrue(FalloffMath.IsClose(
                    oracle[i], cpu, 1e-5f, 1e-4f),
                    "CPU reference sai tại index " + i);

                Assert.IsTrue(FalloffMath.IsClose(
                    oracle[i], output[i], 1e-5f, 1e-4f),
                    "Job output sai tại index " + i);

                Assert.IsTrue(FalloffMath.IsClose(
                    cpu, output[i], 1e-5f, 1e-4f),
                    "CPU và Job khác nhau tại index " + i);
            }
        }
        finally
        {
            if (scheduled)
                handle.Complete();

            if (points.IsCreated) points.Dispose();
            if (weights.IsCreated) weights.Dispose();
            if (output.IsCreated) output.Dispose();
        }
    }

    [Test]
    public void Tolerance_HandlesNearZeroAndNonFinite()
    {
        Assert.IsTrue(FalloffMath.IsClose(
            0f, 0.000008f, 0.00001f, 0.0001f));
        Assert.IsFalse(FalloffMath.IsClose(
            0f, 0.00002f, 0.00001f, 0.0001f));
        Assert.IsFalse(FalloffMath.IsClose(
            float.NaN, float.NaN, 1e-5f, 1e-4f));
        Assert.IsFalse(FalloffMath.IsClose(
            float.PositiveInfinity,
            float.PositiveInfinity, 1e-5f, 1e-4f));
        Assert.IsFalse(FalloffMath.IsClose(
            1f, 1f, -1f, 1e-4f));
    }
}
```

**Điều được kiểm:**

1. Job nhận dữ liệu thuần đúng độ dài và viết **từng output[index]**.
2. `Complete` bảo đảm kết quả đã sẵn sàng trước khi test đọc mảng.
3. CPU/Job có cùng formula nhưng còn phải khớp với **oracle độc lập**.
4. Gần 0, NaN, Infinity và tolerance âm được xử lý theo chính sách rõ ràng.
5. Teardown trong `finally` Dispose các mảng ngay cả khi một assertion thất bại sau khi job đã hoàn tất.

**Giới hạn:** nếu `Schedule` ném exception *sau khi một công việc đã được đưa vào scheduler nhưng trước khi gán handle*, test fixture cần cơ chế owner mạnh hơn để giữ mọi handle phát sinh. Mã minh họa giả định lập lịch thành công với đầu vào hợp lệ. Một test Edit Mode cũng **không chứng minh tốc độ thực trên mobile/console** hay tính đúng của dây nối Prefab/Scene; kiểm riêng trên Player.

## 10. Burst, thứ tự phép toán và sai khác giữa nền tảng

CPU reference và job cùng công thức không có nghĩa **nhất thiết trả cùng bit pattern**:

- IEEE-754 `float` chỉ có độ chính xác hữu hạn; biểu diễn thập phân không luôn chính xác.
- Thứ tự tính toán khác có thể làm thay đổi rounding: `(a+b)+c` không nhất thiết bằng `a+(b+c)` ở cấp bit.
- Burst có tùy chọn **FloatMode** / **FloatPrecision** phù hợp thuật toán và package/version; chế độ tối ưu nhanh có thể cho phép biến đổi đại số, phép tính fused và giả định về NaN/Infinity.
- CPU, vector instruction set, graphics/worker environment và compiler backend có thể cho kết quả hơi khác; không dùng so bằng tuyệt đối làm tiêu chuẩn mặc định.
- Một số thuật toán không ổn định số học (trừ hai số gần nhau, tổng hàng triệu giá trị rất khác độ lớn, phép nghịch đảo gần 0) có thể làm sai số lớn hơn nhiều một epsilon nhỏ.

### 10.1. Strict, Fast và độ chính xác

```csharp
using Unity.Burst;

// Ví dụ cấu hình cho một job thích hợp khi cần
// ưu tiên ràng buộc phép toán rõ ràng.
// Đặt attribute này trên struct job trong mã thật:
[BurstCompile(
    FloatMode = FloatMode.Strict,
    FloatPrecision = FloatPrecision.Standard)]
public struct BurstSettingsExample
{
    // Chỉ minh họa cấu hình attribute,
    // không phải một IJob có thể Schedule.
}
```

- **`FloatMode.Strict`** hạn chế những tối ưu làm thay đổi ý nghĩa phép toán dấu phẩy động, phù hợp khi độ ổn định số học quan trọng.
- **`FloatMode.Fast`** cho phép nhiều biến đổi hơn, có thể thay đổi rounding và có giả định liên quan NaN/Infinity; chỉ dùng khi input contract và game logic cho phép.
- **`FloatPrecision`** điều khiển độ chính xác của một số phép toán built-in theo Burst documentation; không nên xem “High” đồng nghĩa **kết quả khớp bit 100% trên mọi CPU**.

Ví dụ attribute ở trên **không cần copy vào bài lab**: `FalloffParallelJob` đã có `[BurstCompile]`. Khi muốn A/B FloatMode, hãy thay attribute **trên chính job đó**, build lại và dùng cùng đầu vào/oracle; không tạo hai job trùng tên.

**Không dùng Fast mode** nếu đầu vào có thể là NaN/Infinity mà thuật toán dựa vào hành vi đặc biệt của chúng. Với hệ physics/network lockstep thật sự cần determinism giữa thiết bị, cần thiết kế **deterministic simulation** riêng, không cho rằng epsilon test đủ để bảo đảm tái phát lại giống từng tick.

### 10.2. Sai số trong phép reduction

Bài lab ghi **mỗi Output[i] độc lập** nên thứ tự Execute không làm đổi thứ tự phép cộng giữa các phần tử. Nhưng nếu song song hóa tính **tổng** hoặc **trung bình** rồi ghép partial sums theo thứ tự khác, kết quả float có thể khác vì tính không kết hợp chính xác. Nên so tổng bằng tolerance phù hợp, kiểm bound theo số lượng phần tử, hoặc cân nhắc accumulator `double` khi có lý do.

**Không cho mọi Execute cùng ghi `sum[0] += value`**. Đó là race condition, không phải chỉ là sai khác rounding.

## 11. Benchmark CPU và Job: đo điều gì để quyết định?

### 11.1. Ba chế độ mang ý nghĩa khác nhau

| Mode | Công việc trong một frame | Dùng để |
| --- | --- | --- |
| **Compare** | CPU compute + Job compute + so từng phần tử + consume. | **Xác nhận đúng** với tolerance. |
| **CpuOnly** | CPU compute + consume. | Baseline chi phí vòng lặp tuần tự. |
| **JobOnly** | Schedule Job + worker compute + Complete + consume. | Đo chi phí thật khi dùng Job System. |

**Không so FPS của Compare với CpuOnly rồi kết luận Job chậm.** Compare cố ý tính hai lần và thêm verification. Để benchmark, tách CpuOnly/JobOnly, giữ cùng `elementCount` và `positions/weights`, tắt Deep Profile trong baseline, bỏ các frame warm-up.

### 11.2. Đọc Profiler

| Marker / vùng | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| `Falloff.CPU` | CPU loop đơn luồng. | Chi phí có đủ lớn để đáng schedule không? |
| `Falloff.Schedule` | Phần gọi lập lịch trên main thread. | Có vượt chi phí tính toán khi N nhỏ không? |
| **Job Worker lanes** | Thời điểm job thực thi. | Có đủ việc để worker chạy song song không? |
| `Falloff.Complete` | Main thread chờ/đồng bộ quyền đọc output. | Có stall vì Schedule muộn, worker bận, job quá nhỏ không? |
| `Falloff.Verify` | Chi phí so 2 mảng trong Compare mode. | **Loại khỏi so sánh hiệu năng CPU-vs-Job.** |
| `Falloff.Consume` | Tổng hợp kết quả sau khi đã sẵn sàng. | CPU/Job có cùng consumer cost không? |
| CPU Usage / Memory | `GC.Alloc`, main active time, frame time. | Có cấp phát ngoài hot path không? |

**Một worker job 0,3 ms không đồng nghĩa phần thay thế “tốn chỉ 0,3 ms”.** Tổng chi phí cần xét `Schedule + waiting/Complete + apply/consumer + snapshot nếu có`, trong đó các phần có thể **chồng lấn**. Timeline giúp phân biệt worker work với main đang chờ.

### 11.3. Quy trình A/B trên thiết bị đích

1. Ghi Unity version, Burst/Jobs/Mathematics package versions, platform, build type, graphics API, resolution và frame cap.
2. Dùng **Development Build**, kết nối Unity Profiler tới đúng Player. Editor chỉ phù hợp kiểm thử ban đầu.
3. Chạy **Compare** đủ nhiều để kiểm đúng logic; chụp số mismatch/max error.
4. Chuyển **CpuOnly**, warm-up rồi chụp khoảng **200–500 frame** ổn định, ghi median/p95.
5. Chuyển **JobOnly**, giữ tất cả điều kiện còn lại, warm-up Burst/compiler rồi chụp tương đương.
6. Lặp với `Element Count` **128**, **4.096**, **65.536** và `Batch Size` thử **16/64/128**; mỗi lần phải đảm bảo input logic vẫn giống nhau.
7. Đọc **CPU Timeline** trên Main/Job Worker, Hierarchy theo Total/Self/Calls, và vùng Complete wait.
8. So sánh **frame median/p95**, CPU active time, GC/frame, native memory, kết quả số học và độ phức tạp mã.
9. Nếu Job chỉ nhanh ở một marker nhỏ nhưng frame không khá hơn, kiểm **critical path**, GPU bottleneck và chi phí gather/apply.

**Nhiệt độ, pin và tác vụ nền** có thể làm nhiễu benchmark trên mobile. Không biến một capture đơn lẻ thành kết luận tổng quát cho mọi thiết bị.

### 11.4. Bảng ghi số liệu — để trống tới khi đo thật

| Biến thể | N | Batch | Median frame ms | p95 frame ms | Complete wait ms | Mismatch | Ghi chú |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Compare | 4.096 | 64 | … | … | … | … | Kiểm correctness, không benchmark A/B. |
| CpuOnly | 4.096 | — | … | … | — | — | Baseline. |
| JobOnly | 4.096 | 64 | … | … | … | — | Worker/overhead. |
| CpuOnly | 65.536 | — | … | … | — | — | Cùng input. |
| JobOnly | 65.536 | 16 | … | … | … | — | Thử batch nhỏ. |
| JobOnly | 65.536 | 128 | … | … | … | — | Thử batch lớn. |

Dấu **…** là ô điền **số đo thật**, không phải kết quả giả định. Mismatch trong chế độ JobOnly không tự hiển thị vì không chạy reference; xác nhận trước bằng Compare hoặc automated tests.

## 12. Những lỗi thường gặp khi chuyển code

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Safety exception khi đọc `JobOutput`. | Đọc từ main trước `Complete`. | Complete đúng handle rồi mới truy cập. |
| `NativeArray has been deallocated`. | Dispose khi job còn chạy hoặc double dispose. | Một owner, Complete trước Dispose. |
| Compile job lỗi khi dùng `Transform`. | Truy cập managed Unity Object trong Execute. | Snapshot `float3` trên main thread. |
| Job output khác CPU rất ít. | Rounding/FloatMode/Burst differences. | So abs+rel tolerance, kiểm oracle và gameplay threshold. |
| Job output khác nhiều lần chạy. | Race, input bị sửa, out-of-bounds, uninitialized data. | Kiểm ownership/index/dependency trước khi nới tolerance. |
| Output có NaN mà validator báo PASS. | Chỉ so `absDiff > epsilon`; điều kiện NaN trả false. | Kiểm finite trước mọi phép so. |
| Test FAIL ở giá trị gần 0. | Chỉ dùng relative tolerance. | Bổ sung absolute tolerance. |
| Test PASS dù target khác hẳn gameplay. | Tolerance quá lớn hoặc chỉ so checksum. | Kiểm từng phần tử và threshold behavior. |
| Khi N nhỏ Job chậm hơn CPU. | Schedule/Complete overhead lớn hơn compute. | Giữ CPU loop, batch hoặc gộp công việc. |
| Complete kéo dài khi bật JobOnly. | Job chưa dispatch/worker bận hoặc Complete quá sớm. | Schedule sớm, Complete muộn, xem Timeline. |
| `GC.Alloc` tăng dù dùng NativeArray. | Allocations từ debug logging, snapshot hoặc mã khác. | Sort GC Alloc, tách hệ đo khỏi gameplay. |
| Tăng N trong Play Mode gây IndexOutOfRange. | Input array đổi nhưng NativeArray vẫn giữ capacity cũ. | Recreate buffers an toàn sau Complete. |
| Kết quả khác giữa Android và Windows. | CPU instruction/Burst backend/float precision khác. | Kiểm cùng oracle và tolerance theo target. |
| Tính tổng parallel thay đổi mỗi lần. | Reduction không có thứ tự cố định hoặc race. | Phân biệt roundoff hợp lệ với concurrent writes sai. |
| Memory Profiler tăng qua nhiều Scene. | Persistent NativeArrays không Dispose. | Kiểm OnDisable/OnDestroy, owner và leak tracking. |
| Job cải thiện compute nhưng FPS không đổi. | Main/render/GPU mới là giới hạn hoặc overhead lớn. | Đo end-to-end CPU/GPU trên thiết bị đích. |

**Thứ tự gỡ lỗi:** **đầu vào có giống nhau? → từng index được ghi đúng? → đúng dependency/Complete? → hữu hạn và đúng oracle? → áp tolerance có ý nghĩa? → đo performance trên Player**. Không dùng việc “tăng tolerance đến khi xanh” để che race hoặc thuật toán sai.

## 13. Ca biên bắt buộc nghĩ tới

### 13.1. Dữ liệu và quyền truy cập

- **N = 0:** không schedule công việc; xử lý output rỗng và không chia cho length khi tính trung bình. Lab kẹp `N >= 1` để gọn.
- **N rất lớn:** tổng native footprint của 2 input và 2 output tăng theo N; kiểm budget thiết bị trước khi đặt N hàng triệu.
- **Weight âm:** công thức vẫn cho số âm, nhưng bài lab định nghĩa input weight không âm. Validation nên từ chối âm nếu game yêu cầu; không âm thầm clamp dữ liệu sản phẩm mà không thông báo.
- **Tọa độ cực lớn:** `math.lengthsq` có thể overflow về Infinity; muốn hỗ trợ thế giới lớn phải thay thuật toán/range hoặc precision phù hợp.
- **Input bị đổi trong khi job chạy:** kể cả người dùng thay Inspector field, phải snapshot/hoàn tất buffer cũ trước khi truyền dữ liệu mới; không cho hai owner cùng ghi một NativeArray.
- **Tắt component/Scene unload khi job pending:** `OnDisable` trong lab Complete trước Dispose.

### 13.2. Sai số tác động tới luật gameplay

Giả sử điểm ảnh hưởng dùng để kích hoạt cảnh báo khi `score >= 0,5`. Nếu CPU cho `0,49999` còn Job cho `0,50001`, độ lệch tuyệt đối chỉ `0,00002` nhưng hai bên **ra quyết định khác nhau**. Dù phép so số học có thể PASS với epsilon đã chọn, hệ thống cần test **điều kiện biên gameplay** và một chính sách ổn định: ví dụ hysteresis, threshold có margin, hoặc yêu cầu thuật toán/precision chặt hơn.

Không dùng tolerance để hợp thức hóa sự khác biệt của **ID, kết quả random authoritative, thứ tự inventory, giao dịch hoặc collision hit**. Với quyết định rời rạc, nhiều lúc cần **khớp chính xác outcome** dù input số thực được so gần đúng.

## 14. Bài tập tự kiểm tra

Các bài độc lập; hãy tự giải trước phần tự đối chiếu.

### Bài 1 — Tính bằng tay

`C=(0,0,0)`, `P=(3,4,0)`, `W=2`. Tính `score = W/sqrt(1+distance²)` và làm tròn 6 chữ số sau dấu phẩy.

### Bài 2 — Đọc/ghi NativeArray

Trong `FalloffParallelJob`, vì sao `Positions` và `Weights` đánh dấu `[ReadOnly]`, `Output` đánh dấu `[WriteOnly]`? Nếu mọi `Execute` ghi vào `Output[0]` thay vì `Output[index]`, lỗi gì xảy ra?

### Bài 3 — Complete

Job đã Schedule, một method khác trên main lập tức đọc `JobOutput[3]`. Cần làm gì trước? Có nên Complete ngay sau Schedule trong mọi thiết kế không?

### Bài 4 — Absolute tolerance

`a=0`, `b=0,000008`, `absTol=0,00001`, `relTol=0,0001`. PASS hay FAIL? Vì sao chỉ dùng relative tolerance dễ lỗi ở gần 0?

### Bài 5 — Relative tolerance

`a=1000`, `b=1000,05`, `absTol=0,00001`, `relTol=0,0001`. Ngưỡng và kết luận PASS/FAIL theo công thức bài học?

### Bài 6 — NaN

Một job trả `float.NaN`. Nếu validator chỉ làm `if (Mathf.Abs(a-b) > epsilon) fail;`, vì sao nó có thể không phát hiện? Bộ `IsClose` phải làm gì?

### Bài 7 — CPU và Job cùng lỗi

CPU reference và Job dùng cùng công thức nhưng cả hai vô tình bỏ `+1` dưới căn. So với nhau vẫn khớp. Test nào có thể phát hiện lỗi?

### Bài 8 — Burst precision

Vì sao `FloatMode.Fast` có thể cho kết quả khác dù toán học nhìn giống? Có nên dùng tolerance rất lớn để mọi bản đều PASS không?

### Bài 9 — Đo hiệu năng công bằng

Một nhóm so **Compare mode** với **CpuOnly**, thấy Compare chậm rồi nói Job không hữu ích. Lỗi của cách đo là gì? Hai mode nào cần so?

### Bài 10 — Tình huống ra quyết định

Ở sát ngưỡng 0,5, CPU trả 0,49999 và Job 0,50001. Với `absTol=0,00001` và `relTol=0,0001`, phép so gần đúng có thể PASS không? Dù vậy vì sao gameplay cần test riêng?

### Tự đối chiếu

1. **Bài 1:** `distance²=3²+4²=25`; score `2/sqrt(26) ≈ 0,392232`.
2. **Bài 2:** Hai input chỉ đọc; output chỉ ghi per-index. Ghi chung `Output[0]` gây race và sai kết quả; safety có thể chặn.
3. **Bài 3:** `handle.Complete()` trước khi đọc. Nên Schedule sớm và Complete tại nơi cần kết quả khi có việc độc lập xen giữa.
4. **Bài 4:** PASS vì `0,000008 <= 0,00001 + 0,0001×0,000008`. Relative-only rất nhỏ gần zero.
5. **Bài 5:** Ngưỡng `≈ 0,00001 + 0,0001×1000,05 = 0,100015`; sai số `0,05` nên PASS.
6. **Bài 6:** Phép so `NaN > epsilon` là false nên không vào nhánh fail. Phải từ chối NaN/Infinity trước khi tính tolerance.
7. **Bài 7:** Oracle tính tay ở `(0,0,0)`, `(3,4,0)` hoặc unit test dùng `Mathf.Sqrt(1+distance²)` độc lập; cả hai bản phải so với oracle.
8. **Bài 8:** Fast cho phép tối ưu số thực/đổi thứ tự/fused operations và giả định input; tolerance chọn theo yêu cầu gameplay, không nới để che lỗi.
9. **Bài 9:** Compare tính **cả hai đường và kiểm từng phần tử**, không phải benchmark. So **CpuOnly với JobOnly** ở cùng input/batch/build/thiết bị.
10. **Bài 10:** Có: chênh `0,00002` nhỏ hơn ngưỡng `≈ 0,00006`. Nhưng CPU/Job nằm ở hai phía threshold, nên kết quả kích hoạt cảnh báo khác; phải kiểm outcome gameplay hoặc bổ sung hysteresis/margin.

## 15. Checklist và tài liệu chính thức

- [ ] Bài toán được định nghĩa bằng công thức và **đơn vị input/output**, có test oracle tính tay.
- [ ] Vòng lặp có iteration độc lập, `IJobParallelFor` chỉ ghi `Output[index]`.
- [ ] NativeArrays được cấp đủ độ dài, khởi tạo input đầy đủ trước khi Schedule.
- [ ] `[ReadOnly]`, `[WriteOnly]` mô tả chính xác quyền truy cập; không có shared writer/race.
- [ ] Job không truy cập `GameObject`/`Transform`/MonoBehaviour API ngoài hợp đồng worker.
- [ ] Main giữ input bất biến trong lúc Job dùng chúng, và `Complete` trước khi đọc output.
- [ ] `Allocator.TempJob`/`Persistent` phù hợp lifetime; Dispose đủ containers sau khi job hoàn tất.
- [ ] CPU reference và Job dùng cùng input/cùng hàm; output để **hai mảng riêng**.
- [ ] Test có oracle độc lập để bắt lỗi giống nhau ở cả CPU lẫn Job.
- [ ] Validator dùng **absolute + relative tolerance**, kiểm `NaN/Infinity` và không lạm dụng epsilon.
- [ ] Dữ liệu gần 0, gần threshold, cực trị hợp lệ, weight 0 và giá trị trên biên đã được thử.
- [ ] Nếu Burst FloatMode/precision thay đổi, chạy lại test trên các target thực.
- [ ] Không dùng Compare mode làm benchmark; so CpuOnly/JobOnly và giữ điều kiện đo.
- [ ] Đọc CPU Timeline cho Main/Job Worker, chi phí Schedule/Complete/Consume và GC.
- [ ] Báo median/p95, stalls, lỗi numeric và kết quả gameplay thay vì chỉ báo worker time.
- [ ] Job System chỉ được giữ lại khi hiệu quả end-to-end đủ lớn và tính đúng được xác nhận.

### Tài liệu Unity chính thức

- [Unity Scripting API — IJobParallelFor](https://docs.unity3d.com/ja/6000.0/ScriptReference/Unity.Jobs.IJobParallelFor.html): `Execute(index)` độc lập, `Schedule` và batch size.
- [Unity Manual — Create and run a job](https://docs.unity3d.com/cn/2022.3/Manual/JobSystemCreatingJobs.html): `JobHandle`, `Complete` và quyền truy cập container.
- [Unity Manual — NativeContainer](https://docs.unity3d.com/cn/2023.1/Manual/JobSystemNativeContainer.html): allocators, safety và ReadOnly.
- [Unity Scripting API — NativeArray.Dispose](https://docs.unity3d.com/cn/6000.0/ScriptReference/Unity.Collections.NativeArray_1.Dispose.html): giải phóng memory và dispose theo handle.
- [Unity Burst — FloatMode](https://docs.unity3d.com/ja/Packages/com.unity.burst%401.8/api/Unity.Burst.FloatMode.html): Strict/Fast và giới hạn biến đổi số thực.
- [Unity Burst — FloatPrecision](https://docs.unity3d.com/ja/Packages/com.unity.burst%401.8/api/Unity.Burst.FloatPrecision.html): độ chính xác của phép toán hỗ trợ.
- [Unity Burst — BurstCompileAttribute](https://docs.unity3d.com/ja/Packages/com.unity.burst%401.8/api/Unity.Burst.BurstCompileAttribute.html): cấu hình compile của job.
- [Unity Scripting API — IJobFor](https://docs.unity3d.com/cn/6000.0/ScriptReference/Unity.Jobs.IJobFor.html): lựa chọn mới hơn khi muốn schedule vòng lặp tuần tự hoặc song song.

**Ghi nhớ:** chuyển vòng lặp sang `IJobParallelFor` chỉ an toàn khi **dữ liệu là NativeContainer phù hợp, mỗi iteration độc lập, output được đọc sau Complete và mọi container có owner Dispose rõ**. Kết quả `float` của Burst/CPU được so bằng **sai số tuyệt đối cộng sai số tương đối** theo hợp đồng gameplay, không bằng `==` một cách máy móc và không nới tolerance để che bug.

Trong **GAME_UNITY**, cách làm có thể kiểm chứng là **định nghĩa công thức → CPU reference + oracle → NativeArray → IJobParallelFor → Complete → so từng phần tử trong tolerance → đo CpuOnly/JobOnly trên thiết bị đích**. Một phép tính chạy song song chỉ được xem là cải thiện khi **vẫn đúng kết quả** và **giảm chi phí frame thật**, không chỉ làm Job Worker xuất hiện trong Profiler.
