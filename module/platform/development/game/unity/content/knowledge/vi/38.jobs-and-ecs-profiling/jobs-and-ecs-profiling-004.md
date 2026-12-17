# So sánh khi bật và tắt Burst rồi tìm thời gian chờ JobHandle trên Profiler trong Unity

Một nhóm phát triển game Unity chuyển phép cập nhật vị trí cho 20.000 đơn vị AI từ vòng lặp `MonoBehaviour.Update` sang `IJobParallelFor`. **Worker Threads có hoạt động**, nhưng CPU Main Thread vẫn có một đoạn dài ở `WaitForJobGroupID` và FPS chỉ tăng nhẹ. Bật **Burst Compiler** khiến phép tính nhanh hơn, song đợt giật hình khi đọc kết quả vẫn có thể xuất hiện. Vấn đề không chỉ là *Job chạy nhanh bao nhiêu*, mà còn là **khi nào main thread yêu cầu kết quả và phải đồng bộ với JobHandle**.

Bài thuộc chương **Đo hiệu năng Jobs và ECS** trong module **GAME_UNITY**, nơi C#/MonoBehaviour, Scene, GameObject/prefab, hệ thống vật lý, animation, tài nguyên và đo hiệu năng trên thiết bị đích cùng tạo thành vòng chơi. Ta dùng một Job tính toán có thể tái lập để **so sánh Burst ON/OFF**, định vị các marker chờ `JobHandle.Complete` trong **Unity Profiler**, rồi thử thay đổi thời điểm chờ. Cuối bài có mẫu C#, kiểm thử NUnit, bảng phân tích số đo và bài thực hành có đáp án; các số liệu benchmark minh họa không phải kết quả đo thực từ thiết bị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **C# Job System**, **Burst Compiler** và **ECS/DOTS**; không coi chúng là cùng một tính năng.
2. Thiết lập phép so sánh Burst bật/tắt với **cùng workload, số worker, batch size, dữ liệu đầu vào và build target**.
3. Đọc **CPU Usage > Timeline/Hierarchy**, tìm vùng `JobHandle.Complete`, `WaitForJobGroupID` và việc thực thi trên Job Worker Threads.
4. Giải thích `Schedule`, `JobHandle`, `Complete`, dữ liệu `NativeArray<T>` và phụ thuộc giữa các Job.
5. Phân biệt **thời gian Job tính toán**, **chi phí scheduling** và **thời gian main thread bị đồng bộ**.
6. So sánh hoàn tất **cùng frame** với mô hình đọc kết quả **frame kế tiếp** khi độ trễ gameplay cho phép.
7. Dùng `ProfilerMarker` để gắn phạm vi đo; đọc p50/p95 thay vì chỉ lấy FPS trung bình.
8. Phân tích tình huống ECS nơi hệ thống khác chạm component dữ liệu trước khi Job hoàn tất.

## 2. Burst, Job System và ECS liên quan ra sao?

| Thành phần | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| **C# Job System** | Lên lịch các công việc độc lập hoặc có dependency chạy trên worker threads. | Job chạy nhanh hơn code tuần tự trong mọi workload. |
| **Burst Compiler** | Biên dịch các đoạn C# tương thích, thường có `[BurstCompile]`, thành native code tối ưu. | Xóa mọi sync point hoặc giúp thuật toán sai trở thành đúng. |
| **NativeArray/NativeContainer** | Lưu dữ liệu dạng phù hợp để Job truy cập với safety/dependency rules. | Tự quản lý Dispose hoặc tự đồng bộ với main thread. |
| **Entities/ECS** | Tổ chức entity/component data và scheduling theo hệ thống; một số hệ thực thi Job Burst. | Toàn bộ `System` hoặc mọi lời gọi C# tự Burst-compile. |
| **Unity Profiler** | Hiển thị CPU, worker activity và các mẫu đồng bộ theo công cụ/version. | Một marker duy nhất nói hết nguyên nhân của frame chậm. |

**Burst có thể dùng với C# Jobs mà không cần ECS.** Ngược lại, dự án ECS có thể có các system chạy trên main thread hoặc những đoạn mã không tương thích Burst. Để so sánh trung thực, trước tiên tạo **một Job có workload xác định**, rồi mới xem chuỗi phụ thuộc của hệ ECS thực.

### 2.1. Vì sao Burst có thể nhanh hơn nhưng FPS vẫn không tăng?

Giả sử trong một frame:

~~~text
Main Thread          Job Workers
     | Schedule --------> [ Job tính toán ]
     |                    [              ]
     | Complete()         [              ]
     | [chờ / phụ giúp Job]--------------|
     | đọc Output          Job hoàn tất
     | render / gameplay
~~~

Burst có thể làm đoạn tính toán trên worker ngắn hơn. Tuy nhiên:

- Nếu **main thread gọi Complete quá sớm**, nó vẫn phải đợi kết quả.
- Nếu **CPU main thread vốn bị script/physics/render submission khác giới hạn**, giảm thời gian Job có thể không làm frame ngắn tương ứng.
- Nếu Job quá nhỏ, **scheduling, dependency tracking và đồng bộ** có thể lớn hơn thời gian tính toán.
- Nếu worker đang bận nhiều Job khác, **job quan trọng vẫn có thể hoàn tất muộn**.
- Nếu GPU hoặc VSync giới hạn FPS, mức giảm CPU có thể không hiển thị trong FPS.

Đặc biệt, `JobHandle.Complete()` **không chỉ đơn thuần “ngồi chờ”**: theo cơ chế Job System, thread gọi `Complete` có thể tham gia thực thi Job hoặc dependency đang cần hoàn tất. Vì vậy một vùng `WaitForJobGroupID` dài là **dấu hiệu có điểm đồng bộ đáng điều tra**, không tự động chứng minh worker thread bị nhàn rỗi hoặc Burst chưa hoạt động.

## 3. Điều kiện chuẩn bị và cách bật/tắt Burst

Trong dự án mẫu, sử dụng Unity Editor hỗ trợ C# Job System, package **Burst** và **Mathematics** (cùng **Collections**/Jobs APIs theo phiên bản), Unity Test Framework nếu muốn chạy test. Tên chính xác và cách cài package phụ thuộc phiên bản Unity; bài này không khóa một bản package riêng.

### 3.1. So sánh trong Editor

1. Xác nhận Job có `[BurstCompile]` và code dùng kiểu dữ liệu tương thích, ví dụ `NativeArray<float>`, `Unity.Mathematics.math`.
2. Trong menu **Jobs > Burst**, tìm tùy chọn tương ứng **Enable Compilation** của phiên bản Unity/Burst đang sử dụng.
3. Khi **ON**, xác nhận Burst thực sự biên dịch Job bằng **Burst Inspector** hoặc thông tin package; một checkbox ON không chứng minh đoạn code đã được tối ưu.
4. Khi **OFF**, cùng Job chạy bằng đường fallback không Burst trong Editor. Không thay algorithm, job count hay batch size.
5. Chạy **warmup** và bỏ những frame đầu: Burst trong Editor có quá trình biên dịch **JIT**, đôi khi bất đồng bộ; đừng lấy frame compile ban đầu làm thời gian thực thi ổn định.

**Cấu hình kiểm thử:** Jobs Debugger, Safety Checks, Deep Profiling, Domain Reload, script recompilation và Profiler attachment có thể thay đổi overhead. Giữ chúng **nhất quán giữa hai lượt**, hoặc ghi rõ khác biệt. Không tắt Safety Checks để “giải quyết” lỗi race/NativeArray đang được Job sử dụng.

### 3.2. So sánh trong Player build

Burst trong Editor và Player **không được điều khiển hoàn toàn bởi cùng menu**:

- Trong **Editor Play Mode**, Burst thường sử dụng đường biên dịch **JIT** của package.
- Trong **Player build**, Burst dùng **AOT** theo cấu hình build/target tương ứng; các thiết lập **Burst AOT Settings** có thể ghi đè lựa chọn ở menu Editor.
- Muốn thử Player **Burst ON vs OFF**, tạo **hai build có cùng source/settings khác ngoài lựa chọn Burst AOT tương ứng**, không suy rằng tắt menu Editor là Player cũng tắt.
- Khi đo IL2CPP/Android/iOS, ghi đầy đủ **Unity version, Burst package version, scripting backend, Graphics API, kiến trúc CPU và build revision**.

Không bật/tắt Burst trong lúc một workload đang chạy rồi trộn mẫu trước/sau vào cùng cửa sổ Profiler. Nếu dự án dùng menu Editor để chuyển trạng thái, thực hiện lại warmup và đánh dấu rõ giai đoạn thu thập.

## 4. `Schedule`, `JobHandle` và `Complete`: hợp đồng dữ liệu

Một Job chạy trên worker **không được tùy ý truy cập GameObject, Transform, MonoBehaviour hoặc API Unity không hỗ trợ thread**. Thay vào đó, main thread chụp dữ liệu cần thiết vào `NativeArray`/container thích hợp, Schedule Job, rồi chỉ đọc kết quả khi Job hoàn tất đúng quy tắc.

~~~text
Main thread: chuẩn bị input NativeArray (nếu không có Job khác sử dụng)
      |
      v
job.Schedule(length, batchSize) -> JobHandle
      |
      +-----------------------> Job worker: Execute(index) ...
      |                                  |
      |       Main thread làm việc khác  |
      |                                  |
      v                                  v
handle.Complete() <----------------------+
      |
      v
Đọc Output NativeArray / áp vào Transform hoặc hệ ECS tiếp theo
      |
      v
Dispose containers khi không còn Job nào dùng
~~~

**Ba quy tắc bắt buộc:**

1. **Không đọc/ghi NativeArray xung đột khi Job còn sử dụng.** Safety system có thể báo lỗi; bỏ Safety Checks không làm data race biến mất.
2. `handle.IsCompleted` chỉ cho biết trạng thái hoàn tất được báo; **không thay cho `handle.Complete()`** trong việc hoàn tất hợp đồng đồng bộ/quyền sở hữu các NativeContainer về main thread.
3. `NativeArray<T>` dùng `Allocator.Persistent` phải có đường `Dispose` phù hợp. Với Job đang dùng container, **Complete trước rồi mới Dispose** (hoặc dùng cơ chế Dispose phụ thuộc JobHandle được thiết kế riêng).

### 4.1. Không coi mọi Job đều độc lập

Giả sử `JobA` tính vận tốc và `JobB` đọc vận tốc để tính vị trí. Nếu B phụ thuộc output của A, truyền **JobHandle của A** làm dependency khi schedule B; sau đó **Complete handle cuối** trước khi main thread đọc kết quả.

~~~csharp
JobHandle a = velocityJob.Schedule(count, batchSize);
JobHandle b = positionJob.Schedule(count, batchSize, a);

// Chỉ cần dữ liệu cuối lúc này: đồng bộ chuỗi A -> B.
b.Complete();
~~~

Đoạn mã giả định `velocityJob`, `positionJob` là hai `IJobParallelFor` có dữ liệu và quyền truy cập hợp lệ; nó minh họa **luồng dependency**, không phải class hoàn chỉnh để copy riêng. Nếu A và B thực sự độc lập, đừng tạo dependency không cần thiết; nó có thể giảm khả năng chạy song song.

## 5. Đọc dấu chờ trong Unity Profiler

Chọn **Window > Analysis > Profiler > CPU Usage**, chuyển **Timeline** rồi phóng tới một frame gameplay chậm. Mở các thread **Main Thread** và **Job Worker** (tên có thể khác tùy Unity version/platform). Tìm các marker:

| Dấu hiệu trên Profiler | Diễn giải | Cách tìm nguyên nhân |
| --- | --- | --- |
| `Gameplay.Job.Schedule` (marker tự đặt) | Thời gian main thread chuẩn bị/lên lịch. | So số Job, batch size, NativeContainer và per-frame allocations. |
| `Gameplay.Job.Complete` (marker tự đặt) | Tổng khoảng gọi Complete trong code. | Xem phần bên trong: chờ, chạy phụ Job hay overhead. |
| `JobHandle.Complete` | **Sync point** được báo bởi Job System. | Dùng call stack/Timeline để tìm script/system gọi Complete. |
| `WaitForJobGroupID` hoặc marker tương tự | Main thread gặp đồng bộ với group Job chưa xong; có thể xuất hiện **work stealing**. | Mở Job Worker Threads và Flow Events để xem dependency và Job nào kết thúc gần điểm đó. |
| `Job.Worker`/samples của Job trên worker | Khoảng Job thực thi trên thread worker. | So độ dài, số core bận và các Job khác cùng tranh tài nguyên. |
| `Semaphore.WaitForSignal`/Idle trên worker | Thread không có việc hoặc đang chờ tín hiệu. | Phân biệt worker nhàn với main thread đang chờ dữ liệu. |
| `GC.Alloc`/`GC.Collect` | Cấp phát managed hoặc thu gom bộ nhớ. | Không quy mọi spike thành chi phí Burst. |

Tên marker **có thể đổi giữa phiên bản**; ví dụ `WaitForJobGroupID` được dùng nhiều trong Unity Profiler, một số tài liệu/phiên bản cũ dùng tên gần giống `WaitForJobGroup`. Tìm cả hai và ưu tiên call stack/cấu trúc Timeline thực tế thay vì dựa vào một tên duy nhất.

### 5.1. Cách lần theo một stall

1. Chọn **một frame chậm** trên CPU Usage; ghi **Main Thread frame duration**.
2. Trên Main Thread, mở marker `Gameplay.Job.Complete` rồi xem có `JobHandle.Complete` hoặc `WaitForJobGroupID` bên trong không.
3. Ghi **thời điểm bắt đầu Schedule**, **thời điểm bắt đầu Complete** và **thời điểm Complete kết thúc**.
4. Mở các Job Worker Threads ở cùng trục thời gian; đối chiếu Job có chạy ngay sau Schedule hay phải xếp hàng vì Job khác.
5. Nếu Unity version hỗ trợ, bật **Flow Events** cho Jobs để lần theo **đường phụ thuộc**, không đoán theo vị trí gần nhau của các thanh màu.
6. Bật **call stack recording có chọn lọc** cho marker đồng bộ hoặc dùng Hierarchy/Call Stacks để truy ngược caller; ghi chú overhead của việc capture stacks.
7. Đổi cách bố trí `Schedule`/`Complete` rồi đo lại cùng workload; nếu stall biến mất nhưng output được dùng trễ một frame, phải ghi rõ trade-off gameplay.

### 5.2. Ba tình huống dễ nhầm

**Tình huống A:** Burst OFF, mỗi Job mất ~4 ms; main thread Schedule rồi Complete ngay, `WaitForJobGroupID` dài. Burst ON rút Job xuống ~1 ms và wait giảm. Đây có thể là lợi ích từ tính toán được Burst tăng tốc.

**Tình huống B:** Burst ON nhưng main thread gọi Complete quá sớm, vẫn chờ ~1 ms. Lùi điểm Complete đến sau công việc độc lập có thể giảm wait **mà không thay một dòng math nào**.

**Tình huống C:** Một Burst Job 0,5 ms nhưng gameplay p95 vẫn 22 ms vì Animation/Physics/Render Thread hoặc GPU bị nghẽn. Tối ưu tiếp Job có thể không đem lại khác biệt FPS đáng kể.

**Không lấy thời gian của vùng `WaitForJobGroupID` rồi gọi ngay là “CPU worker time”.** Worker có thể thực thi trước đó, đang thực thi hoặc main thread tham gia chạy Job trong giai đoạn Complete; cần Timeline và dependency để giải thích.

## 6. C#: một `IJobParallelFor` để so Burst ON/OFF

Để không trộn lẫn thay đổi thuật toán với thay đổi compiler, ta giữ nguyên một phép tính lặp trên mảng. Việc tính `sqrt` và `sin` ở đây **chỉ tạo tải CPU mô phỏng**; nó chưa mô phỏng đầy đủ data locality, cache misses hay logic AI trong game thật.

Tạo file **`BurstMathJob.cs`** trong runtime assembly:

~~~csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

[BurstCompile]
public struct BurstMathJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> Input;
    [WriteOnly] public NativeArray<float> Output;
    public int Iterations;

    public void Execute(int index)
    {
        float value = Input[index];

        for (int i = 0; i < Iterations; i++)
        {
            value = math.sqrt(value * value + 1.01f)
                  * 0.995f
                  + math.sin(value * 0.1f) * 0.005f;
        }

        Output[index] = value;
    }
}
~~~

**Vì sao mã trên phù hợp để học?**

- `[BurstCompile]` đánh dấu loại Job để Burst có thể biên dịch khi môi trường cho phép.
- `IJobParallelFor` chia phép tính theo **index độc lập**; mỗi index chỉ ghi `Output[index]`, không tranh chấp cùng phần tử.
- `[ReadOnly] Input` biểu thị truy cập chỉ đọc, giúp Job System phân tích dependency/safety; `[WriteOnly] Output` chỉ được ghi.
- `Unity.Mathematics.math` cung cấp các phép toán thích hợp cho mã Burst-compatible hơn việc gọi tùy tiện API UnityEngine từ worker.
- Không có `GameObject`, `Transform`, `Debug.Log` hoặc cấp phát managed bên trong `Execute`.

Kết quả có thể khác đôi chút giữa đường Burst/non-Burst vì tối ưu hóa và xử lý floating point; **so sánh với dung sai hợp lý**, không bắt buộc bit-identical trong mọi nền tảng.

### 6.1. Driver có marker Schedule, Complete, ReadResult

Tạo **`BurstJobProfilerDemo.cs`** và gắn lên một GameObject trong Scene `JobsProfilerArena`. Script chủ động có hai mode:

- **SameFrame**: Schedule rồi Complete trong cùng `Update`; dễ thấy điểm đồng bộ xuất hiện sớm.
- **NextFrame**: Complete Job từ frame trước ở đầu `Update` rồi mới Schedule Job kế tiếp. Kết quả mang **độ trễ một frame**; có thể ít chờ hơn khi công việc đã hoàn tất trong lúc main thread xử lý các nhiệm vụ khác.

~~~csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Profiling;
using UnityEngine;

public sealed class BurstJobProfilerDemo : MonoBehaviour
{
    public enum CompletionMode
    {
        SameFrame,
        NextFrame
    }

    [SerializeField] private CompletionMode completionMode =
        CompletionMode.SameFrame;
    [SerializeField, Min(1)] private int elementCount = 16384;
    [SerializeField, Min(1)] private int iterations = 128;
    [SerializeField, Min(1)] private int batchSize = 64;

    private static readonly ProfilerMarker ScheduleMarker =
        new ProfilerMarker("Gameplay.Job.Schedule");
    private static readonly ProfilerMarker CompleteMarker =
        new ProfilerMarker("Gameplay.Job.Complete");
    private static readonly ProfilerMarker ReadMarker =
        new ProfilerMarker("Gameplay.Job.ReadResult");

    private NativeArray<float> input;
    private NativeArray<float> output;
    private JobHandle pendingHandle;
    private bool hasPending;
    private float latestResult;

    public float LatestResult => latestResult;

    private void Start()
    {
        int length = Mathf.Clamp(elementCount, 1, 1000000);
        input = new NativeArray<float>(
            length, Allocator.Persistent);
        output = new NativeArray<float>(
            length, Allocator.Persistent);

        for (int i = 0; i < input.Length; i++)
            input[i] = 0.05f + (i % 1000) * 0.001f;

        // Một lượt warmup: không đưa nó vào benchmark.
        var warmup = new BurstMathJob
        {
            Input = input,
            Output = output,
            Iterations = Mathf.Clamp(iterations, 1, 2048)
        };

        warmup.Schedule(input.Length,
            Mathf.Max(1, batchSize)).Complete();
        latestResult = output[0];
    }

    private void Update()
    {
        if (!input.IsCreated || !output.IsCreated)
            return;

        // Với NextFrame, hoàn tất Job của frame trước.
        // Với SameFrame, bình thường không có Job tồn.
        CompletePending();

        var job = new BurstMathJob
        {
            Input = input,
            Output = output,
            Iterations = Mathf.Clamp(iterations, 1, 2048)
        };

        using (ScheduleMarker.Auto())
        {
            pendingHandle = job.Schedule(
                input.Length, Mathf.Max(1, batchSize));
            hasPending = true;
        }

        if (completionMode == CompletionMode.SameFrame)
            CompletePending();
    }

    private void CompletePending()
    {
        if (!hasPending)
            return;

        using (CompleteMarker.Auto())
            pendingHandle.Complete();

        hasPending = false;

        // Chỉ đọc Output sau Complete.
        using (ReadMarker.Auto())
            latestResult = output[0];
    }

    private void OnDisable()
    {
        // Dừng script nhưng không để Job đang dùng mảng tiếp tục.
        CompletePending();
    }

    private void OnDestroy()
    {
        CompletePending();

        if (output.IsCreated)
            output.Dispose();

        if (input.IsCreated)
            input.Dispose();
    }
}
~~~

### 6.2. Đọc đúng cách hoạt động của driver

- `Allocator.Persistent` cấp phát hai mảng **một lần**, thay vì tạo `NativeArray` mới mỗi `Update`. Do đó phép đo tập trung vào tính toán/scheduling, ít bị nhiễu bởi cấp phát.
- `Start` chạy một lượt Job để làm nóng. Trong Editor, **một lượt chưa chắc đủ** cho Burst JIT biên dịch xong; phải bỏ thêm frame đầu và kiểm Burst Inspector/Compilation state.
- `ScheduleMarker` đo **chi phí gọi `Schedule` trên main thread**, **không** bao trùm toàn thời gian worker chạy Job.
- `CompleteMarker` đo thời gian ở `Complete`; có thể chứa **wait**, **thực thi Job phụ giúp trên main thread** hoặc synchronization overhead.
- `ReadMarker` chỉ được mở sau khi Job hoàn tất, bảo đảm dữ liệu đầu ra đã trở lại quyền truy cập an toàn của main thread.
- `NextFrame` không đọc cùng output khi Job còn chạy, vì `CompletePending` luôn chạy trước khi lập lịch lần mới dùng cùng mảng.
- `OnDisable` và `OnDestroy` hoàn tất Job đang chạy **trước khi Dispose**, tránh giải phóng container còn được worker sử dụng.

**Không lạm dụng NextFrame:** nếu Job tính va chạm/hit phải tác động **ngay trong frame hiện tại**, chuyển sang NextFrame có thể làm gameplay sai. Đây là quyết định latency–throughput có chủ đích. Với dữ liệu cập nhật AI định kỳ, prediction hoặc animation buffer, trễ một frame có thể chấp nhận nếu đã kiểm cảm giác chơi; với logic bắt buộc đồng bộ, cần tối ưu Job/dependency hoặc chia workload hợp lý.

### 6.3. Giới hạn quan trọng của ví dụ

Đây là **microbenchmark** phục vụ học Profiler. Nó **chưa đo cost áp kết quả lên hàng nghìn `Transform`**, cũng không mô phỏng Job của Animation, Physics hoặc Entities trong game thật. Những hệ thống này có thể thêm sync point và sắp xếp worker khác đi.

Khi chuyển `CompletionMode` trong Inspector, có thể có một Job đã Schedule ở frame trước. Driver luôn gọi `CompletePending` ở đầu frame sau nên không ghi chồng lên output đang được dùng. Tuy nhiên những frame ngay khi đổi mode **không đại diện cho steady-state**; loại bỏ chúng khỏi báo cáo A/B.

`IJobParallelFor.Schedule(length, batchSize)` dùng `batchSize` để nhóm các index. Batch quá nhỏ khiến chi phí chia Job/điều phối lớn; batch quá lớn làm giảm khả năng chia tải trên nhiều worker. Để cô lập Burst, **giữ batchSize cố định** giữa ON/OFF; sau đó có thể tạo vòng thí nghiệm **riêng** cho batch size.

## 7. Kiểm thử dữ liệu trước khi tin benchmark

Nếu đổi compiler mà output sai, một phép đo “nhanh hơn” không có ý nghĩa. Tạo test `BurstMathJobTests.cs` trong **EditMode Test Assembly** đã tham chiếu đúng runtime assembly, Unity Collections/Jobs/Mathematics và NUnit:

~~~csharp
using NUnit.Framework;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

public sealed class BurstMathJobTests
{
    private static float Reference(float value, int iterations)
    {
        for (int i = 0; i < iterations; i++)
        {
            value = math.sqrt(value * value + 1.01f)
                  * 0.995f
                  + math.sin(value * 0.1f) * 0.005f;
        }

        return value;
    }

    [Test]
    public void ParallelJob_MatchesReferenceWithinTolerance()
    {
        var input = new NativeArray<float>(
            4, Allocator.TempJob);
        var output = new NativeArray<float>(
            4, Allocator.TempJob);

        JobHandle handle = default;
        bool running = false;

        try
        {
            input[0] = 0.1f;
            input[1] = 0.5f;
            input[2] = 1.0f;
            input[3] = 1.5f;

            var job = new BurstMathJob
            {
                Input = input,
                Output = output,
                Iterations = 32
            };

            handle = job.Schedule(input.Length, 2);
            running = true;
            handle.Complete();
            running = false;

            for (int i = 0; i < input.Length; i++)
            {
                float expected = Reference(input[i], 32);
                Assert.That(
                    output[i],
                    Is.EqualTo(expected).Within(0.01f));
                Assert.IsFalse(float.IsNaN(output[i]));
                Assert.IsFalse(float.IsInfinity(output[i]));
            }
        }
        finally
        {
            // Không Dispose khi còn Job chưa Complete.
            if (running)
                handle.Complete();

            output.Dispose();
            input.Dispose();
        }
    }
}
~~~

Đây là kiểm thử **đúng phép tính và hợp đồng quản lý NativeArray**, không phải benchmark tốc độ. Khi Burst ON/OFF dùng cùng job, hai đường code có thể cho chênh lệch floating-point nhỏ; dung sai `0.01f` là lựa chọn thử nghiệm của hàm này, **không phải** dung sai chuẩn cho vật lý/gameplay.

### 7.1. Test tích hợp cần tách khỏi benchmark

| Kiểm tra | Mục tiêu | Công cụ |
| --- | --- | --- |
| Job trả output hữu hạn/gần reference | Không đánh đổi tính đúng lấy tốc độ. | EditMode NUnit. |
| NativeArray được Dispose đúng vòng đời | Không tạo leak hoặc truy cập sau hủy. | PlayMode test + safety checks/Profiler. |
| SameFrame và NextFrame dùng cùng data contract | Đầu ra nhất quán, khác chủ yếu latency. | PlayMode với dữ liệu/khung hình kiểm soát. |
| Bật/tắt Burst thật sự đổi đường biên dịch | So sánh không vô tình chạy fallback cả hai lượt. | Burst Inspector, log/config build. |
| Frame time cải thiện trong game | Kết quả có tác động sau khi tích hợp Scene/AI. | CPU Profiler và Player build. |

**Không viết Unit Test kiểu “Burst phải nhanh hơn 2 lần”**: tốc độ phụ thuộc CPU, worker count, workload, safety checks, thermal và hệ điều hành. Benchmark cần chạy trên môi trường đo có kiểm soát, không dựa vào một giới hạn thời gian cố định trong CI để chứng minh tối ưu.

## 8. Thiết kế phép so sánh A/B đủ công bằng

Để trả lời **hai câu hỏi độc lập** — *Burst có tăng tốc phép tính?* và *di chuyển Complete có giảm sync stall?* — nên làm phép thử **2 × 2**:

| Ca | Burst | Completion mode | Câu hỏi |
| --- | --- | --- | --- |
| **A** | OFF | SameFrame | Chi phí nền của Job khi không Burst. |
| **B** | ON | SameFrame | Burst giúp bao nhiêu khi điểm chờ không đổi? |
| **C** | OFF | NextFrame | Đổi thời điểm chờ có giúp dù không Burst? |
| **D** | ON | NextFrame | Kết hợp Burst và chồng lấp công việc cải thiện thế nào? |

**Giữ cố định** `elementCount = 16384`, `iterations = 128`, `batchSize = 64`, mảng Input, scene, camera, thiết bị, build target, Jobs Debugger/Safety Checks, Profiler mode và tất cả công việc khác. Nếu sửa cả `batchSize` hoặc thêm bớt worker song song trong lúc bật Burst, không thể quy chênh lệch cho riêng compiler.

### 8.1. Giai đoạn warmup và lấy mẫu

1. Mở Scene `JobsProfilerArena` và chọn ca A, chạy **warmup đủ để Burst/Job pipeline ổn định**, bỏ frame khi vừa compile/recompile/GC lớn không đại diện.
2. Chạy cùng camera/workload ít nhất **vài trăm frame hợp lệ**; ví dụ 600 frame sau warmup, có thể tăng với test kéo dài.
3. Ghi **CPU main-thread frame time p50/p95**, thời gian marker `Gameplay.Job.Schedule`, `Gameplay.Job.Complete`, worker busy time và tần suất `WaitForJobGroupID`.
4. Đổi **chỉ Burst ON/OFF**, làm nóng lại và đo ca B. Sau đó đo C/D với completion mode thay đổi.
5. Thử trên **Player build target** nếu muốn kết luận phát hành: trong Editor Burst JIT, còn Player Burst AOT; tạo hai bản build có đúng cấu hình Burst AOT cần so.
6. Ghi **GPU frame time** nếu có để kiểm game thực có GPU-bound không; microbenchmark chạy trong một Scene trống thường thiên về CPU nên chưa đại diện cho gameplay đầy đủ.
7. Lặp lại các ca theo thứ tự đảo/luân phiên khi cần để giảm bias do **nhiệt độ và background load**, thay vì luôn OFF rồi ON sau khi thiết bị đã nóng.

Không bật **Deep Profile** cho một lượt mà tắt ở lượt khác. Bản Development có Profiler thường có overhead: dùng kết quả đó để **xác định chỗ tắc**, sau đó xác nhận cải thiện bằng timing nhẹ hơn trong Player/Release phù hợp.

### 8.2. Bảng số liệu minh họa, không phải benchmark thật

Giả sử một thiết bị đã hoàn tất warmup và có các phép đo sau:

| Ca | Main Thread p95 | `Schedule` p50 | `Complete` p50 | Có `WaitForJobGroupID`? |
| --- | ---: | ---: | ---: | --- |
| A — OFF, SameFrame | 21,2 ms | 0,19 ms | 5,2 ms | Có, thường xuyên. |
| B — ON, SameFrame | 15,9 ms | 0,20 ms | 1,2 ms | Có, ngắn hơn. |
| C — OFF, NextFrame | 17,4 ms | 0,19 ms | 1,0 ms | Có ở một số frame. |
| D — ON, NextFrame | 14,6 ms | 0,20 ms | 0,12 ms | Hiếm trong tải thử. |

**Đây là số liệu giả định để tập phân tích.** `Complete` p50 từ 5,2 → 1,2 ms khi đổi A → B **gợi ý Burst giảm chi phí đường Job**, nhưng không phải phép tính chính xác “Burst nhanh 4,33×” vì marker Complete bao gồm đồng bộ và có thể có thực thi trên main thread. Muốn đo **thời gian tính toán worker thực**, phải xem job samples/Timeline và bối cảnh đồng bộ.

So B → D, thời gian `Complete` giảm từ 1,2 → 0,12 ms với **Burst vẫn ON**, gợi ý **độ trễ chờ** được giảm khi lịch đọc kết quả dời sang frame kế tiếp. Đổi lại, kết quả dùng cho gameplay **không còn là dữ liệu mới nhất cùng frame**. Không được chọn D nếu điều đó làm AI, camera hay va chạm mất tính đúng.

### 8.3. Phân biệt tổng thời gian và thời gian có thể chồng lấp

Ví dụ một Job mất khoảng **5,7 ms theo thời gian thực** kể từ khi bắt đầu đến khi hoàn tất. Main thread gọi Complete chỉ **0,3 ms sau Schedule**, nên có thể phải xử lý/chờ phần lớn thời gian. Nếu thay bằng:

~~~text
Thời điểm (minh họa)

0,0 ms: Schedule Job ---------------------> Job chạy trên workers
0,3 ms: Main tiếp tục việc độc lập          |
      : Animation UI, logic không đọc Output |
5,0 ms: Main gọi Complete                   |
5,7 ms: Job hoàn tất -----------------------+
        Main đọc kết quả an toàn
~~~

thì khoảng chờ tại Complete có thể giảm đáng kể dù **Job không chạy nhanh hơn**. Nhưng nếu công việc main thread “độc lập” cũng đang cạnh tranh nặng với workers trên cùng CPU, mức giảm có thể khác; đây là timeline khái niệm, không phải công thức cộng thời gian tuyệt đối.

### 8.4. Cách báo kết quả thay vì chỉ báo “x lần nhanh hơn”

Một báo cáo hữu ích cho team GAME_UNITY cần có:

~~~text
Scenario: JobsProfilerArena / 16384 elements / 128 iterations / batch 64
Target: Android ARM64 / Unity + Burst versions / build revision
Mode: Burst ON, SameFrame
Profiler: CPU Timeline, sampling window 600 valid frames
Main p50/p95: ... / ... ms
Schedule p50/p95: ... / ... ms
Complete p50/p95: ... / ... ms
WaitForJobGroupID: count, peak, caller and dependency path
Job worker activity: ... (không cộng elapsed của nhiều core thành frame time)
Correctness: output within tolerance vs reference
Cold compile frames excluded: YES
Conclusions / blockers: ...
~~~

Nếu GPU/thermal hoặc OS scheduler biến động mạnh, ghi rõ hạn chế và đo lại thay vì chốt một con số tốc độ đơn lẻ.

## 9. Tìm gốc `JobHandle` stall trong ECS/Entities

Trong một dự án dùng Entities, một system có thể Schedule Job tính dữ liệu component, trong khi system khác hoặc gameplay bridge lên MonoBehaviour cần đọc/ghi cùng dữ liệu **quá sớm**. ECS có cơ chế quản lý dependencies và các điểm đồng bộ của riêng phiên bản package.

### 9.1. Một chuỗi phụ thuộc dễ gây chờ

~~~text
SimulationSystem (Burst-compatible Job)
      |
      | ghi LocalTransform / Velocity / dữ liệu riêng
      v
JobHandle (đang chạy)
      |
      | hệ tiếp theo trên main thread muốn truy cập
      | cùng component dữ liệu ngay lập tức
      v
Sync point / CompleteDependency / JobHandle.Complete
      |
      +--> Timeline: WaitForJobGroupID (nếu có chờ)
      |
      v
Main thread đọc kết quả, cập nhật Camera / UI / GameObject bridge
~~~

Đây là **sơ đồ phụ thuộc**, không phải tên API cố định cho mọi version Entities. Entities 0.x, 1.x và các gói liên quan có sự khác biệt ở `SystemBase`, `ISystem`, `SystemAPI`, `IJobEntity`, `IJobChunk` và cách lập lịch. Hãy dùng API phù hợp với **package version thật của dự án**, không chép công thức từ một tutorial phiên bản khác.

### 9.2. Cách khoanh vùng với ECS

1. Trong Profiler Timeline tìm **main thread sync marker**, ghi system/caller gắn với `Complete`/đọc component.
2. Mở worker threads để nhận ra **Job sản xuất dữ liệu** và các Job cạnh tranh core.
3. Dùng tooling hỗ trợ bởi Entities package đang dùng (ví dụ **Systems window/Entities Profiler** hoặc module profiling liên quan) để biết **system order, dependency và thời gian chạy**.
4. Kiểm xem có code bridge MonoBehaviour gọi API truy cập component ngay sau khi system vừa Schedule không.
5. Xem các thao tác **structural changes** (tạo/xóa entity, thêm/xóa component) được thực hiện ở đâu. Một số thao tác hoặc cách truy cập dữ liệu có thể buộc hoàn tất Job đang sử dụng dữ liệu đó.
6. Nếu phù hợp, defer structural changes qua **EntityCommandBuffer** và playback ở điểm được quản lý; không giả định ECB **loại bỏ mọi sync point** — nó chuyển/nhóm công việc và vẫn phải bảo đảm ordering.
7. Chuyển yêu cầu đọc kết quả sang system/phase sau hoặc cho dependency tiếp tục bằng JobHandle nếu gameplay cho phép, thay vì buộc main thread `Complete` sớm.
8. Giữ kiểm thử tính đúng: không đổi thứ tự cập nhật simulation, animation hoặc physics một cách mù quáng chỉ để xóa marker chờ.

Một lời khuyên nguy hiểm là “thấy `WaitForJobGroupID` thì tắt Safety Checks hoặc bỏ `Complete`”. Làm thế có thể phá quyền sở hữu NativeContainers, tạo race và lỗi chỉ xuất hiện trên thiết bị. Cần **giải quyết dependency và thời điểm tiêu thụ dữ liệu**, không che symptom.

### 9.3. Những đường tối ưu hợp lý

| Quan sát | Hướng thử | Rủi ro phải kiểm |
| --- | --- | --- |
| Burst OFF và worker tính chậm | Bật Burst cho Job tương thích, kiểm compiled output. | Floating-point differences; code path chưa thật sự Burst. |
| Burst ON nhưng Job kéo dài | Chia việc hợp lý, cải thiện data layout và batch size. | Overhead tăng hoặc imbalance giữa workers. |
| Main thread gọi Complete ngay | Schedule sớm hơn, Complete muộn hơn. | Output có còn kịp dùng trong frame? |
| Hệ thống đọc dữ liệu chỉ để hiển thị | Dùng snapshot trước hoặc cập nhật UI ở phase sau. | UI có thể trễ một frame. |
| Structural changes gây điểm đồng bộ | Group/defer qua ECB đúng hệ thống. | Ordering, entity lifetime, playback cost. |
| Nhiều Job độc lập lại nối dependency nối tiếp | Bỏ dependency không cần, schedule song song. | Phải chứng minh dữ liệu không xung đột. |
| Worker luôn bận nhưng frame vẫn chậm | Giảm tổng workload/oversubscription, xem worker count và core allocation. | Tranh CPU với Render Thread/OS. |

**Ưu tiên đo phần lớn nhất.** Nếu scheduler overhead ~0,2 ms còn Job/Complete ~6 ms, tối ưu quá sớm một vài microseconds trong code schedule không giải quyết chính nút thắt.

## 10. Bài thực hành: đo Burst và truy dấu `JobHandle.Complete`

### Bối cảnh

Team **ForestRunner** có Scene `JobsProfilerArena` với một GameObject gắn `BurstJobProfilerDemo`. Game mục tiêu chạy **60 FPS** trên Android ARM64, nhưng một bản thử thỉnh thoảng chậm hơn `16,67 ms`. Dữ liệu AI được mô phỏng bằng **16.384 phần tử**, mỗi phần tử có **128 vòng phép toán**, `batchSize = 64`. Đội muốn biết việc **bật Burst** và **lùi thời điểm Complete** tác động khác nhau thế nào.

### Nhiệm vụ

1. Xác minh đã có Burst package, Job System/Collections, Mathematics và Test Framework đúng version project. Tạo `BurstMathJob.cs` và `BurstJobProfilerDemo.cs` như mục 6; xây Scene thử với một driver.
2. Mở **Profiler > CPU Usage > Timeline**, bật hiển thị Main Thread và Job Worker Threads. Tìm marker tùy biến `Gameplay.Job.Schedule`, `Gameplay.Job.Complete` và các vùng `JobHandle.Complete`/`WaitForJobGroupID`.
3. Chạy **Burst OFF / SameFrame** sau warmup. Ghi Main Thread p95, `Complete` p50/p95 và những Job đang chạy ở worker.
4. Chạy **Burst ON / SameFrame** trong Editor với cùng input/batch/iteration. Dùng Burst Inspector xác nhận Job được Burst-compile, loại bỏ giai đoạn JIT warmup rồi đo lại.
5. Chạy **Burst OFF / NextFrame** và **Burst ON / NextFrame**, mỗi lần bỏ khung chuyển mode khỏi tập mẫu. Ghi trade-off **kết quả trễ một frame**.
6. Mở một frame có `WaitForJobGroupID` dài, xem Job Worker Thread và dùng **Flow Events/call stack** nếu có. Trả lời: caller nào làm main thread phải đồng bộ?
7. Chạy `BurstMathJobTests`, đảm bảo output hữu hạn và gần reference. Thử bật Safety Checks để kiểm các truy cập chưa Complete, nhưng **không** sử dụng kết quả đo có cấu hình Safety Checks khác nhau làm số so sánh Burst.
8. Tạo hai **Player builds Burst AOT ON/OFF** phù hợp target và đo ít nhất một lượt ở Player. Ghi Unity/Burst version, CPU architecture, Graphics API và Profiler overhead.
9. Nếu game thật dùng ECS, tìm một system vừa Schedule Job rồi system khác/MonoBehaviour bridge truy cập cùng component; đề xuất một thay đổi **không làm sai gameplay** để giảm đồng bộ sớm.

### Dữ liệu mẫu để tự tính

Dùng bảng **giả định** dưới đây (không thay thế số đo thực):

| Ca | Main p95 | Complete p50 | Schedule p50 |
| --- | ---: | ---: | ---: |
| A — Burst OFF, SameFrame | 21,2 ms | 5,2 ms | 0,19 ms |
| B — Burst ON, SameFrame | 15,9 ms | 1,2 ms | 0,20 ms |
| C — Burst OFF, NextFrame | 17,4 ms | 1,0 ms | 0,19 ms |
| D — Burst ON, NextFrame | 14,6 ms | 0,12 ms | 0,20 ms |

**Câu hỏi:**

1. Khi giữ SameFrame và chỉ bật Burst, Main p95 giảm bao nhiêu ms và khoảng bao nhiêu phần trăm?
2. Trong cùng điều kiện Burst ON, chuyển B → D giúp Complete p50 giảm bao nhiêu ms?
3. Nếu B có `Complete = 1,2 ms`, có được kết luận worker mất đúng 1,2 ms để làm Job không?
4. Với `elementCount = 16384`, `batchSize = 64`, có khoảng bao nhiêu batch logic?
5. Vì sao `handle.IsCompleted == true` vẫn chưa đủ để bỏ `Complete()` rồi đọc NativeArray?
6. Một system ECS trên main thread đọc kết quả ngay sau Schedule nên kiểm gì trước khi tăng số worker?

### Đáp án tự đối chiếu

| Câu hỏi | Kết quả và ý nghĩa |
| --- | --- |
| 1 | `21,2 - 15,9 = 5,3 ms`, tương đương **25%** của 21,2 ms. Đây là chênh **Main p95 giả định**, không phải kết luận Burst tăng tốc mọi Job 25%. |
| 2 | `1,2 - 0,12 = 1,08 ms` giảm ở **Complete p50**. Vì Burst giữ ON, thay đổi này phù hợp giả thuyết giảm sync stall nhờ dời thời điểm đọc output. |
| 3 | **Không.** Complete có thể chứa chờ, synchronization overhead hoặc tham gia thực thi Job; phải xem worker timeline và call stack. |
| 4 | `16384 / 64 = 256` batch logic. Worker scheduling thực tế có thể nhóm/phân phối batch theo nội bộ Job System. |
| 5 | `IsCompleted` chỉ báo trạng thái. `Complete` vẫn cần để hoàn tất đồng bộ và trả quyền sở hữu NativeContainer về main thread theo contract. |
| 6 | Kiểm **data dependency**, system order, structural changes, JobHandle/Dependency và nhu cầu kết quả có thể trễ đến phase sau không. Thêm worker không sửa được điểm chờ không cần thiết. |

### Kết luận mẫu cho báo cáo

Kết quả A → B hỗ trợ giả thuyết **Burst giảm chi phí đường Job** với cùng workload. Kết quả B → D hỗ trợ giả thuyết **di chuyển Complete giảm thời gian chờ** khi công việc đã hoàn tất trước lúc tiêu thụ. Tuy nhiên **D có độ trễ một frame**; chỉ chọn D nếu luật gameplay chấp nhận. Cần xác nhận ở Player AOT với các system/gameplay thực, chứ không coi microbenchmark là số liệu cuối cho toàn game.

## 11. Các lỗi thường gặp khi bật Burst và xem Profiler

| Dấu hiệu | Nguyên nhân có thể | Hành động kiểm tra |
| --- | --- | --- |
| Bật Burst nhưng thời gian không khác | Job không được Burst compile, workload quá nhỏ hoặc bottleneck ở main/GPU. | Burst Inspector, xem compilation state và CPU Timeline. |
| Frame đầu rất chậm khi Burst ON | Burst JIT compile/warmup trong Editor. | Bỏ khung biên dịch khỏi phép đo steady-state; test AOT Player riêng. |
| `WaitForJobGroupID` dài dù worker bận | Main thread Complete sớm hoặc Job dependency chưa hoàn thành. | Tìm caller `Complete`, mở worker timeline/Flow Events. |
| `Complete` có Job chạy trên Main Thread | Job System có thể **work-steal/execute** công việc tại điểm chờ. | Không diễn giải cả marker là idle wait; xem nested samples. |
| CPU Profiler không có marker tên dự kiến | Unity/package/version dùng tên khác hoặc profiling mode khác. | Tìm `JobHandle.Complete`/`WaitForJobGroup` và marker tùy biến. |
| Worker mất nhiều thời gian dù Burst ON | Thuật toán/memory access/batch size hoặc thiếu song song thực. | Profile Job thực thi, data layout và dependency/worker contention. |
| Jobs Debugger báo race khi đọc Output | Main thread truy cập NativeArray trước `Complete`. | Đọc sau Complete, không tắt safety để né lỗi. |
| Bị leak NativeArray khi thoát Scene | Chưa Complete/Dispose trong lifecycle. | `OnDisable/OnDestroy` phải xử lý handle và mảng. |
| `IsCompleted` true nhưng hệ safety chưa cho đọc | Chưa gọi `Complete` lấy lại quyền sở hữu. | Luôn gọi `Complete` trước khi đọc theo contract. |
| Vừa sửa batch size vừa bật Burst | Hai biến độc lập làm benchmark mất khả năng giải thích. | So 2×2 có kiểm soát rồi mới nghiên cứu batch. |
| NextFrame giảm wait nhưng cảm giác AI chậm | Chấp nhận độ trễ không phù hợp gameplay. | Quay về SameFrame hoặc thiết kế prediction/phase khác. |
| Bản Editor ON nhanh nhưng Player không thay đổi | Burst AOT setting/target/compiler khác hoặc bị GPU-bound. | So Player ON/OFF thực, xác nhận build config và GPU timing. |
| Entity system tạo sync point bất ngờ | Đọc component/structural change buộc dependency hoàn tất. | Xem Entities system order, ECB và điểm truy cập dữ liệu. |
| FPS ổn nhưng CPU vẫn tốn ở Jobs | VSync/frame cap/GPU khác tác động. | Đo milliseconds, không kết luận chỉ từ FPS. |
| Profiler capture làm kết quả chênh nhiều | Deep Profile/call stack capture/Editor overhead. | Tách lượt điều tra và lượt benchmark, giữ config nhất quán. |

## 12. Checklist trước khi áp tối ưu vào GAME_UNITY

- **Có baseline:** giữ cùng Scene, input, element count, iterations, batch size và workload.
- **Xác nhận Burst thực sự ON/OFF:** Editor JIT khác Player AOT; kiểm Burst Inspector và build settings.
- **Đo đúng vấn đề:** CPU Timeline, Main Thread, Worker Threads, `JobHandle.Complete` và `WaitForJobGroupID`.
- **Tách chi phí:** Schedule overhead, worker execution, main-thread sync và bước áp output có thể là bốn nơi khác nhau.
- **Đúng quyền sở hữu dữ liệu:** Schedule/Complete/Dispose an toàn; `IsCompleted` không thay thế `Complete`.
- **Không che race:** giữ Safety Checks phục vụ chẩn đoán, không bỏ dependency để làm marker đẹp hơn.
- **Đánh giá latency:** NextFrame hoặc phase sau chỉ hợp lệ nếu gameplay, physics, animation và UI chấp nhận.
- **Có kiểm thử tính đúng:** NUnit so kết quả, PlayMode kiểm Scene/lifecycle/độ trễ, Player build kiểm tính năng thật.
- **Có số đo đáng tin:** p50/p95, loại bỏ JIT compile/warmup, lặp phép đo và ghi Unity/Burst/target revision.
- **Không nhầm microbenchmark với kết luận sản phẩm:** theo dõi CPU/GPU/thermal và các điểm sync do ECS/Engine Job khác.

## Tài liệu chính thức nên đối chiếu khi đổi phiên bản Unity

- **Unity Job System — JobHandle.Complete:** [Unity Scripting API](https://docs.unity3d.com/kr/6000.0/ScriptReference/Unity.Jobs.JobHandle.Complete.html). Nhấn mạnh việc hoàn tất Job và đồng bộ dữ liệu.
- **Unity Job System — Schedule/Complete và thời điểm đợi:** [Unity Manual 2022.3](https://docs.unity3d.com/cn/2022.3/Manual/JobSystemCreatingJobs.html). Có ví dụ về Schedule sớm và Complete khi thực sự cần kết quả.
- **Unity Profiler markers:** [Common Profiler markers](https://docs.unity3d.com/es/2021.1/Manual/profiler-markers.html). Mô tả `JobHandle.Complete` và `WaitForJobGroupID`.
- **Burst compilation:** [Unity Manual](https://docs.unity3d.com/jp/current/Manual/script-compilation-burst.html). Phân biệt Editor JIT với Player AOT và điều kiện để Burst-compile.

Các đường dẫn trên là trang Unity chính thức theo những phiên bản/tài liệu có sẵn; nếu project đang dùng package khác, ưu tiên **documentation của đúng Unity/Burst/Entities version** và xác minh tên marker trong Profiler thực tế.

## Ghi nhớ

**Bật Burst giúp tối ưu phép tính tương thích, nhưng không tự xóa điểm chờ `JobHandle`.** Hãy đo **Burst OFF/ON với cùng Job**, tìm `JobHandle.Complete` và `WaitForJobGroupID` trên Main Thread, đối chiếu **Job Worker Threads, Flow Events và caller đang buộc đồng bộ**. Từ đó phân biệt việc **Job tính chậm** với việc **Complete quá sớm**, rồi chọn tối ưu code, data layout, dependency hoặc dời thời điểm tiêu thụ kết quả theo yêu cầu gameplay. Chỉ chấp nhận cải thiện khi **kết quả vẫn đúng, vòng đời NativeArray an toàn và số đo Player build có thể tái lập**.
