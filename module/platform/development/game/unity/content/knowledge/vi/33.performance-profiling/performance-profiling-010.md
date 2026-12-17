# Theo dõi frame spike, độ ổn định và hồi quy qua các bản dựng

Một game Unity chạy “trung bình 60 FPS” vẫn có thể **khựng đúng lúc người chơi né đòn**. Một frame mất 80 ms sau khi đổi scene, vài frame 35 ms khi đám đông xuất hiện, hoặc một nhịp dừng ngắn do GC có thể gây cảm giác giật rõ rệt dù FPS trung bình trông đẹp. Khi bản dựng mới thêm shader, prefab, UI hoặc cơ chế tải tài nguyên, nhiệm vụ của profiling không chỉ là tìm **frame chậm nhất**, mà còn chứng minh **độ ổn định đã tốt hơn hay tệ hơn bản trước**.

Bài thuộc chương **Đo hiệu năng** của module **GAME_UNITY**. Trong quy trình tổ chức scene, GameObject/prefab, lập trình C# và MonoBehaviour, tích hợp physics, render, audio, tải tài nguyên rồi phát hành trò chơi, chúng ta cần một phép đo có thể tái lập trên **Player và thiết bị đích**. Nội dung tập trung vào **frame spike, frame pacing, phân vị frame time, xác định nguyên nhân và phát hiện hồi quy qua nhiều bản dựng**.

Sau bài học, bạn có thể:

- Phân biệt **frame interval**, **CPU frame time**, **GPU frame time**, FPS và độ trễ cảm nhận.
- Dùng **p50, p95, p99, maximum, số frame vượt ngân sách và số hitch liên tiếp** để mô tả độ ổn định.
- Lập kịch bản benchmark có warm-up, cold-start, tuyến camera, mật độ enemy/VFX và điều kiện thiết bị được kiểm soát.
- Sử dụng **Unity Profiler, CPU Timeline/Hierarchy, Memory Profiler, Frame Debugger, GPU timing** và marker C# đúng mục đích.
- Thu mẫu frame interval bằng một component không cấp phát mảng mới mỗi frame; xuất CSV theo yêu cầu để so sánh.
- Phân loại spike do **GC, physics catch-up, rendering, shader compilation, scene loading, Addressables, UI rebuild hoặc I/O**.
- Đặt **ngưỡng chặn hồi quy** giữa baseline và candidate, tránh kết luận dựa vào một lượt đo.
- Viết báo cáo hiệu năng có thông tin build, thiết bị, cấu hình, giới hạn và bằng chứng.

## 1. Hiểu đúng thời gian một frame

Ở mức đơn giản, khung hình đi qua một chuỗi công việc: đọc input, xử lý gameplay, physics theo bước cố định, animation, tạo lệnh vẽ, GPU render và trình bày lên màn hình. Nhưng CPU và GPU có thể **làm việc chồng lấp**, đồng thời hệ hiển thị còn có VSync, hàng đợi và giới hạn tốc độ khung hình.

```text
CPU Main Thread: Input → Scripts → Physics work → UI → Submit
CPU Render Thread:              Prepare / issue render commands
GPU:                                  Render frame N
Display:                                       Present frame N

Frame interval: thời gian giữa những lần frame được cập nhật/quan sát
CPU frame time: phần thời gian xử lý liên quan CPU
GPU frame time: phần thời gian GPU xử lý khung render
```

**Không cộng máy móc CPU time + GPU time để ra frame time.** Hai bộ xử lý có thể hoạt động song song; CPU còn có thể đứng chờ GPU, VSync hoặc hàng đợi trình bày. Chỉ thấy một frame kéo dài 33 ms không chứng minh Main Thread đã mất 33 ms để thực thi code gameplay.

| Chỉ số | Diễn giải | Dễ bị hiểu sai |
| --- | --- | --- |
| **FPS** | Số frame trong một giây theo cách bộ đếm định nghĩa. | Trung bình cao không bảo đảm frame nào cũng đều. |
| **Frame interval (ms)** | Thời gian giữa các mốc frame của phép lấy mẫu. | Không phải CPU hoặc GPU execution time riêng lẻ. |
| **CPU Main Thread** | Công việc CPU chính và các khoảng chờ được profiler ghi nhận. | “Thời gian hiển thị trên Main Thread” không luôn là thời gian script thực thi. |
| **Render Thread** | Chuẩn bị/gửi công việc render phía CPU. | Nhiều draw call chưa chắc là nguyên nhân GPU-bound. |
| **GPU frame time** | Chi phí khung render trên GPU khi nền tảng đo hỗ trợ. | Không bao gồm mọi độ trễ input/đợi hiển thị. |
| **GC Alloc / GC spikes** | Cấp phát và thời gian quản lý bộ nhớ C#. | Không phải mọi spike đều do GC. |
| **Presented-frame pacing** | Nhịp frame thật khi tới màn hình. | Không luôn bằng chuỗi `Update` đo trong Editor. |

### Ngân sách thời gian

\[
\text{Ngân sách mỗi frame (ms)} = \frac{1000}{\text{FPS mục tiêu}}
\]

| Mục tiêu | Ngân sách lý thuyết | Ví dụ frame mất 40 ms |
| --- | ---: | --- |
| 30 FPS | 33,33 ms | Vượt ngân sách khoảng 6,67 ms. |
| 60 FPS | 16,67 ms | Vượt ngân sách khoảng 23,33 ms. |
| 90 FPS | 11,11 ms | Vượt ngân sách khoảng 28,89 ms. |
| 120 FPS | 8,33 ms | Vượt ngân sách khoảng 31,67 ms. |

**Ngân sách không phải lời hứa tuyệt đối.** Phải còn thời gian cho biến động scene, hệ điều hành và thiết bị. Ví dụ đặt mục tiêu 60 FPS với khoảng dự phòng 2 ms có thể chọn ngưỡng xử lý GPU p95 khoảng **14,67 ms** trong một bộ benchmark xác định. Đây là **chính sách dự án**, không phải tiêu chuẩn Unity áp dụng cho mọi trò chơi.

## 2. Frame spike, hitch và độ ổn định

**Frame spike** là frame có thời lượng tăng rõ so với mức thường thấy hoặc ngưỡng thiết kế. **Hitch** thường chỉ một nhịp khựng nổi bật, ví dụ thời gian frame tăng từ khoảng 16,7 ms lên hơn 33 ms, 50 ms hoặc 100 ms. Không có một ngưỡng “hitch” duy nhất đúng cho mọi game; nên định nghĩa rõ trong hệ báo cáo.

Ví dụ nếu ứng dụng có frame intervals:

```text
16,6   16,7   16,6   16,7   50,1   16,7   16,6   (ms)
                         ^
                       frame spike
```

Đo trung bình riêng có thể che spike: một frame 50 ms chỉ đóng góp một phần nhỏ vào trung bình của hàng nghìn frame. Người chơi vẫn cảm nhận khoảnh khắc khựng khi camera đang quay hoặc đang nhận input.

### Các thống kê cần lưu

| Thống kê | Câu hỏi cần trả lời | Hạn chế |
| --- | --- | --- |
| **p50 (median)** | Frame điển hình mất bao lâu? | Không mô tả các frame hiếm rất chậm. |
| **p95** | 95% mẫu có thời gian không vượt khoảng nào? | Không phản ánh rõ 5% đuôi chậm nhất. |
| **p99** | 99% mẫu có thời gian không vượt khoảng nào? | Có thể bỏ lỡ spike cực hiếm dưới 1% số frame. |
| **Maximum** | Frame chậm nhất trong lượt đo là bao nhiêu? | Rất nhạy với sự kiện đơn lẻ hoặc nhiễu môi trường. |
| **Số frame vượt budget** | Có bao nhiêu frame không đạt mốc FPS đã chọn? | Cần thống nhất margin và điều kiện VSync. |
| **Hitch count** | Bao nhiêu frame vượt ngưỡng nghiêm trọng, ví dụ 2 lần budget? | Phụ thuộc ngưỡng do dự án định nghĩa. |
| **Streak dài nhất** | Có bao nhiêu frame chậm liên tiếp? | Không tự giải thích nguyên nhân. |

**Cách tính phân vị:** sắp xếp các frame time tăng dần. Có nhiều phương pháp nội suy phân vị; hãy ghi rõ thuật toán và dùng **cùng cách tính** giữa hai bản dựng. Một p99 của 3.600 frame quan sát nhóm khoảng 1% cuối (khoảng 36 frame); **một spike duy nhất** có thể không khiến p99 thay đổi nhiều, nên vẫn cần **maximum và sự kiện spike cụ thể**.

### Frame time so với FPS

FPS tức thời được tính gần đúng từ thời gian frame: `FPS ≈ 1000 / frameMs`. Vì phép nghịch đảo không tuyến tính, **trung bình FPS không tương đương với 1000 chia trung bình frame time**. Khi phân tích độ ổn định, ưu tiên frame time và phân vị theo **ms**, sau đó có thể bổ sung FPS để giao tiếp với người chơi hoặc nhóm sản phẩm.

### Cẩn thận với VSync và giới hạn FPS

Ở màn hình 60 Hz với VSync, frame interval có thể tập trung quanh các bội của 16,67 ms. Bản A dùng GPU 8 ms và bản B dùng GPU 14 ms đều có thể hiển thị ở **60 FPS** nhưng mức dự phòng khác nhau rất lớn. Nếu một frame lỡ thời điểm trình bày, khoảng giữa các frame hiển thị có thể nhảy sang gần 33,33 ms.

Để tìm **headroom**, một lượt thử chẩn đoán có thể đo CPU/GPU time với giới hạn FPS/VSync được điều chỉnh có kiểm soát, **chứ không đổi cấu hình phát hành mà không ghi lại**. Với mobile, nền tảng và cơ chế target frame rate có quy tắc riêng; không giả định tắt VSync desktop có tác dụng giống hệt trên điện thoại.

## 3. Chọn công cụ đo đúng lớp

| Công cụ Unity / nền tảng | Nó giúp thấy gì? | Không thể kết luận chỉ từ nó |
| --- | --- | --- |
| **Unity Profiler – CPU Usage** | Main Thread, Rendering/Physics/Scripts, Timeline, các job, GC. | Thời gian GPU của từng shader nếu không có GPU timing. |
| **CPU Timeline** | Một frame bị nghẽn ở đoạn nào, thread nào và chờ gì. | Marker dài luôn là thuật toán C# chậm; có thể chứa wait. |
| **CPU Hierarchy** | Nhóm chi phí theo marker/method trong phạm vi đo. | Tổng thời gian từ nhiều frame độc lập là một frame thật. |
| **GPU Usage / GPU Profiler** | Thời gian GPU khi platform và API hỗ trợ. | Mọi thiết bị đều cung cấp đầy đủ counter. |
| **Frame Timing Manager** | CPU/GPU frame timings theo khả năng hệ thống. | Một câu lệnh luôn trả được số GPU > 0 trên mọi máy. |
| **Memory Profiler** | Heap, object lifetime, texture/mesh/audio và đường giữ tham chiếu. | RAM cao trực tiếp bằng một spike CPU cụ thể. |
| **Frame Debugger** | Trình tự draw/pass, material, texture/render target. | Đồng hồ đo thời gian GPU chính xác. |
| **ProfilerMarker** | Khoanh vùng code gameplay do dự án định nghĩa. | Marker C# đo đúng toàn bộ GPU work được khởi phát từ đó. |
| **GPU capture/vendor tools** | Render passes và hardware counters trên thiết bị/API tương thích. | Kết quả từ một GPU chắc chắn đúng trên mọi GPU khác. |
| **Player log / telemetry** | Dấu mốc scene/load/error/build và spike ngoài phòng thử. | Log “frame chậm” tự chỉ ra call stack chính xác. |

**Bước đầu luôn là phân biệt CPU-bound, GPU-bound và pacing/wait.** Nếu GPU frame time tăng cùng overdraw khi nhìn một màn khói, hãy điều tra shader, độ phân giải và transparent blending. Nếu Main Thread tăng khi xuất hiện prefab mới, hãy điều tra instantiate, animation, Awake/OnEnable và GC. Nếu profiler hiển thị các đoạn chờ như `WaitForTargetFPS` hoặc chờ GPU, không tối ưu chúng như thể đó là C# gameplay tự tính toán.

**Không bật Deep Profile như mặc định của mọi benchmark.** Deep Profile có overhead lớn, có thể làm thay đổi tỷ lệ hotspot và tạo thêm allocation; nên dùng để **điều tra chuyên sâu một nghi vấn cụ thể**, sau đó trở lại cấu hình profiling thông thường để so sánh các bản dựng.

## 4. Quy trình benchmark có thể lặp lại

Muốn nói “bản B kém bản A”, phải kiểm soát các yếu tố khiến kết quả biến đổi:

| Yếu tố | Cần cố định hoặc ghi lại |
| --- | --- |
| **Thiết bị** | Model, GPU, CPU, RAM, hệ điều hành, chế độ nguồn. |
| **Build** | Commit/build ID, Unity version, scripting backend, Development/Release flags. |
| **Render** | URP/HDRP/Built-in, graphics API, chất lượng, resolution, render scale, HDR, MSAA, shadows. |
| **Nhịp hình** | VSync, `Application.targetFrameRate`, màn hình 60/90/120 Hz, dynamic resolution. |
| **Nội dung** | Scene, tuyến camera, số NPC, VFX, UI, các tài nguyên đã load và state game. |
| **Dữ liệu** | Random seed, vị trí spawn, độ khó, hành động input/replay. |
| **Thời điểm** | Cold-start hay warm-run, số frame warm-up, thời lượng capture. |
| **Môi trường** | Nhiệt độ/thermal state, sạc/pin, ứng dụng nền, trình profiler đang attach. |

### Tách hai loại phép đo

**1. Warm steady-state:** để scene và tài nguyên cần thiết ổn định, không nhập tải mới ngoài kịch bản, chạy một camera/input replay cố định, rồi thu ít nhất vài nghìn frame (ví dụ **3.600 frame**) để đo p50/p95/p99 và hitch count. 3.600 frame gần **60 giây ở 60 FPS**, nhưng nếu FPS thay đổi, thời gian thực sẽ khác.

**2. Cold/transition:** bắt đầu từ mở Player hoặc lần đầu vào scene/tải asset, đo **thời gian chuyển trạng thái và spike lần đầu** riêng. Không loại spike import shader, khởi tạo Addressables, Awake hoặc atlas/glyph chỉ vì chúng không xuất hiện ở lượt steady-state; người chơi thật vẫn trải qua chúng.

Đừng trộn dữ liệu hai phép đo rồi so một con số p95 không giải thích được. Đặc biệt, nếu bản B chuyển một chi phí từ lúc chơi sang lúc load, hãy báo **cả loading time và frame stability**, không chỉ tuyên bố GPU đã nhanh hơn.

### Trình tự tối thiểu A → B → A

1. Build A với cùng target, chạy test case và ghi metadata.
2. Build B, chạy **chính test case đó** dưới điều kiện tương tự.
3. Chạy lại A nếu có thể để phát hiện **thermal drift**, cập nhật hệ điều hành, pin hoặc tải nền.
4. Lặp ít nhất vài lượt khi quyết định quan trọng, dùng cùng phân vị và giới hạn spike.
5. Nếu A lần hai cũng chậm hơn nhiều, **không đổ toàn bộ chênh lệch cho B**; ghi nhiễu môi trường rồi làm lại trong điều kiện ổn định.

**Mục tiêu:** mỗi kết quả có thể gắn với **một build + một scenario + một thiết bị + một tập cấu hình đo**. Không so PC Editor bản A với Android Release bản B rồi kết luận là regression code.

## 5. Mẫu C#: thu frame interval không cấp phát mỗi frame

Unity cung cấp `Time.unscaledDeltaTime` để nhìn **khoảng thời gian frame phía gameplay không bị scale**, hữu ích như một cảnh báo sớm về frame pacing. Nó **không phải đồng hồ GPU hoặc CPU chính xác**. Ví dụ sau dùng **mảng vòng cấp phát một lần**, ghi mẫu trong `Update`, chỉ sắp xếp và xuất báo cáo khi người kiểm thử yêu cầu.

Tạo file **`FrameIntervalSampler.cs`**, gắn lên GameObject `ProfilingLab` trong scene thử:

```csharp
using System;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class FrameIntervalSampler : MonoBehaviour
{
    [SerializeField, Range(120, 12000)]
    private int capacity = 3600;
    [SerializeField, Range(15, 240)]
    private int targetFps = 60;
    [SerializeField, Min(0f)]
    private float thresholdMarginMs = 0.5f;

    private float[] intervalsMs;
    private int[] frameIds;
    private int next;
    private int count;
    private bool recording;

    private void Awake()
    {
        EnsureBuffers();
    }

    private void EnsureBuffers()
    {
        int size = Mathf.Clamp(capacity, 120, 12000);
        if (intervalsMs != null && intervalsMs.Length == size)
            return;

        intervalsMs = new float[size];
        frameIds = new int[size];
        next = 0;
        count = 0;
    }

    [ContextMenu("Begin Frame Capture")]
    public void BeginCapture()
    {
        if (!Application.isPlaying)
            return;

        EnsureBuffers();
        next = 0;
        count = 0;
        recording = true;
        Debug.Log("[FRAME_CAPTURE] Started.", this);
    }

    private void Update()
    {
        if (!recording || intervalsMs == null)
            return;

        float value = Time.unscaledDeltaTime * 1000f;
        if (!(value > 0f) || float.IsNaN(value) ||
            float.IsInfinity(value))
            return;

        // Không tạo mảng/string, không log trong từng frame.
        intervalsMs[next] = value;
        frameIds[next] = Time.frameCount;
        next = (next + 1) % intervalsMs.Length;
        if (count < intervalsMs.Length)
            count++;
    }

    [ContextMenu("End Capture and Report")]
    public void EndCaptureAndReport()
    {
        recording = false;
        if (count == 0)
        {
            Debug.LogWarning("[FRAME_CAPTURE] No samples.", this);
            return;
        }

        float[] sorted = new float[count];
        Array.Copy(intervalsMs, sorted, count);
        Array.Sort(sorted); // Chỉ cấp phát và sort khi kết thúc.

        float budget = 1000f / Mathf.Max(1, targetFps);
        float overLimit = budget + thresholdMarginMs;
        float hitchLimit = budget * 2f + thresholdMarginMs;

        int overBudget = 0;
        int hitches = 0;
        int run = 0;
        int longestRun = 0;

        // Đọc vòng dữ liệu theo thứ tự thời gian thật.
        int first = count == intervalsMs.Length ? next : 0;
        for (int i = 0; i < count; i++)
        {
            float ms = intervalsMs[(first + i) % intervalsMs.Length];
            if (ms > overLimit)
            {
                overBudget++;
                run++;
                longestRun = Mathf.Max(longestRun, run);
            }
            else
            {
                run = 0;
            }

            if (ms > hitchLimit)
                hitches++;
        }

        Debug.Log(
            $"[FRAME_SUMMARY] n={count}, budget={budget:F2} ms, " +
            $"p50={Percentile(sorted, 0.50f):F2}, " +
            $"p95={Percentile(sorted, 0.95f):F2}, " +
            $"p99={Percentile(sorted, 0.99f):F2}, " +
            $"max={sorted[count - 1]:F2} ms, " +
            $"overBudget={overBudget}, hitches={hitches}, " +
            $"longestOverBudgetRun={longestRun}. " +
            "Source=Time.unscaledDeltaTime (not CPU/GPU timing).",
            this);
    }

    private static float Percentile(float[] sorted, float q)
    {
        float index = (sorted.Length - 1) * q;
        int left = Mathf.FloorToInt(index);
        int right = Mathf.CeilToInt(index);
        return Mathf.Lerp(
            sorted[left], sorted[right], index - left);
    }

    [ContextMenu("Export Capture CSV")]
    public void ExportCsv()
    {
        if (count == 0 || intervalsMs == null)
            return;

        // Chỉ tạo chuỗi và ghi đĩa khi người dùng yêu cầu.
        var csv = new StringBuilder("order,frameId,intervalMs\n");
        int first = count == intervalsMs.Length ? next : 0;
        for (int i = 0; i < count; i++)
        {
            int index = (first + i) % intervalsMs.Length;
            csv.Append(i).Append(',')
               .Append(frameIds[index]).Append(',')
               .Append(intervalsMs[index].ToString(
                   "F3", CultureInfo.InvariantCulture))
               .Append('\n');
        }

        try
        {
            string path = Path.Combine(
                Application.persistentDataPath,
                "frame-interval-capture.csv");
            File.WriteAllText(path, csv.ToString(), Encoding.UTF8);
            Debug.Log("[FRAME_CAPTURE] Exported: " + path, this);
        }
        catch (Exception error)
        {
            Debug.LogWarning(
                "[FRAME_EXPORT_FAILED] " + error.GetType().Name,
                this);
        }
    }
}
```

### Cách sử dụng và giới hạn

1. Gắn component vào scene benchmark. Chạy **Player Development Build** khi cần kết nối Profiler; có thể gọi các public method từ một panel debug trong Player. Menu `ContextMenu` trên component hữu ích khi thao tác trong Editor.
2. Đợi load scene, tạo VFX/prefab và warm-up hoàn tất. Bắt đầu bằng `BeginCapture()`.
3. Chạy cùng camera/input replay, giữ số frame đủ lớn; khi xong gọi `EndCaptureAndReport()`, sau đó `ExportCsv()` nếu cần phân tích lịch sử spike.
4. Lưu CSV theo **tên build/scenario/device** bên ngoài script, bởi ví dụ luôn xuất tới một đường dẫn và có thể ghi đè lần capture trước. Tự quản lý metadata, đừng lấy tên CSV là bằng chứng build identity.
5. Ghi budget, threshold margin và định nghĩa hitch vào báo cáo. Trong script, **overBudget** là frame có interval `> (1000/FPS + margin)` và **hitch** là interval `> (2×1000/FPS + margin)`.

**Đặc biệt quan trọng:** `Time.unscaledDeltaTime` phản ánh khoảng thời gian frame trong vòng chạy Unity; kết quả có thể chịu VSync/FPS cap, scheduler, Editor và cách engine cập nhật time. Nó **không cho biết đoạn code nào chậm** và **không thay được CPU/GPU counters hoặc presented-frame telemetry**. Bộ đệm là **rolling window**: nếu capture hơn `capacity` frame, dữ liệu cũ bị ghi đè; tăng capacity hoặc chia lượt đo để bao phủ bài test dài.

Mã chỉ cấp phát khi `Awake/BeginCapture` cần mảng hoặc khi người kiểm thử **kết thúc/xuất**; trong đường `Update` không tạo mảng, chuỗi hay gọi `Debug.Log`. Khi xuất file trong Player trên console/WebGL/mobile, quyền file và cơ chế tải file có thể khác; nếu không hỗ trợ file output, dùng telemetry/harness phù hợp nền tảng.

## 6. Lấy CPU/GPU timings và marker chuyên biệt

Khi sampler phát hiện một khoảng 45 ms, cần **dữ liệu khác để quy nguyên nhân**. Với Unity Profiler, xác định frame tương ứng và mở **CPU Timeline**; sau đó so GPU timings, Rendering, Physics hoặc GC markers trong chính scenario đó.

### FrameTimingManager: chỉ dùng khi nền tảng hỗ trợ

Unity có API **`FrameTimingManager`** để thu thông tin frame timing trên các nền tảng và cấu hình hỗ trợ. Một mẫu thăm dò:

```csharp
using UnityEngine;

public sealed class GpuTimingProbe : MonoBehaviour
{
    private readonly FrameTiming[] latest = new FrameTiming[1];

    private void Update()
    {
        FrameTimingManager.CaptureFrameTimings();
    }

    [ContextMenu("Report Latest Frame Timings")]
    public void Report()
    {
        uint available =
            FrameTimingManager.GetLatestTimings(1, latest);
        if (available == 0)
        {
            Debug.LogWarning(
                "[FRAME_TIMING] No timing data available.", this);
            return;
        }

        Debug.Log(
            $"[FRAME_TIMING] CPU={latest[0].cpuFrameTime:F2} ms, " +
            $"GPU={latest[0].gpuFrameTime:F2} ms " +
            "(may be unavailable/lagged by several frames).",
            this);
    }
}
```

Đối với nền tảng không hỗ trợ GPU timestamps/counters hoặc chưa bật cấu hình cần thiết (chẳng hạn **Frame Timing Stats** khi Unity version yêu cầu), trường GPU có thể không có dữ liệu hữu ích. Thời điểm số liệu trả về cũng có thể **trễ** so với frame hiện tại. Không lấy mẫu CPU/GPU `0 ms` rồi tuyên bố tối ưu thành công; ghi rõ “**không có dữ liệu GPU hợp lệ**” và dùng Profiler/GPU capture của nền tảng tương ứng.

### ProfilerMarker cho đoạn code dự án

Nếu CPU Timeline hiển thị một nhóm script lớn nhưng khó biết phần nào chiếm thời gian, hãy gắn marker có tên cố định:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class TargetDistanceProbe : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float range = 5f;

    private bool isInRange;
    private static readonly ProfilerMarker DistanceMarker =
        new ProfilerMarker("Gameplay.TargetDistanceCheck");

    private void Update()
    {
        if (target == null)
            return;

        using (DistanceMarker.Auto())
        {
            float distanceSq =
                (target.position - transform.position).sqrMagnitude;
            isInRange = distanceSq <= range * range;
        }
    }
}
```

Marker giúp tìm **vùng CPU thực hiện kiểm tra mục tiêu** trong Profiler khi instrumentation được bật. Nó không phải đồng hồ GPU; một marker kéo dài vì wait hoặc vì nhiều object cùng thực thi cũng cần được phân tích theo thread và call stack.

**Không spam marker với tên biến thiên theo mỗi enemy/ID** trong mỗi frame. Tên cố định, số lượng hợp lý giúp Timeline đọc được; chỉ bật log chi tiết cho một phiên profiling khi cần.

## 7. Phân tích một spike từ Timeline tới nguyên nhân

Khi thấy frame trên ngưỡng, bắt đầu bằng **phân loại trước khi sửa**:

```mermaid
flowchart TD
    A["Frame interval spike"] --> B{"CPU hay GPU đang bận/chờ?"}
    B -->|CPU Main cao| C["CPU Timeline: Scripts / Physics / GC / UI / Load"]
    B -->|GPU cao| D["GPU Profiler + Frame Debugger / capture"]
    B -->|CPU chủ yếu Wait| E["VSync, GPU sync, present, frame cap"]
    B -->|Không đủ data| F["Thêm marker/counter trên Player"]
    C --> G["Xác định call stack + event đúng lúc spike"]
    D --> G
    E --> G
    F --> G
    G --> H["Một thay đổi có giả thuyết"]
    H --> I["Benchmark A/B/A, đo lại tail latency"]
```

| Quan sát | Giả thuyết nên thử | Bằng chứng thêm |
| --- | --- | --- |
| `GC.Collect` xuất hiện cùng hitch | Nhiều allocation tạm, thu gom heap. | GC Alloc/frame, call stack phân bổ, memory snapshot. |
| `Physics.Simulate` hoặc chuỗi FixedUpdate tăng mạnh | Đám đông Rigidbody, collision pairs, fixed-step catch-up. | Số rigidbody/collider đang active, fixed steps/frame, physics counters. |
| Scripts/Awake/OnEnable tăng khi spawn | Instantiate quá nhiều prefab; khởi tạo animation/AI/lookup. | ProfilerMarker quanh spawn/service, so pool vs tạo mới. |
| Canvas rebuild/layout spike | Text đổi mỗi frame, nhiều UI elements/Content Size Fitter. | UI/Canvas profiler markers, số object dirty. |
| GPU tăng khi nhìn VFX | Overdraw, texture sampling, render target/bandwidth. | GPU timing, Frame Debugger, GPU capture. |
| Hitch khi effect xuất hiện lần đầu | Shader variant compilation/warm-up, resource upload, lazy init. | Cold-vs-warm đo riêng, frame marker, build logs. |
| Hitch khi vào vùng mới | Scene/Addressables/AssetBundle load, deserialize, upload textures/mesh. | Timeline, async events, I/O và memory spikes. |
| Nhiều đoạn chờ render/VSync | Khung hình có thể đang bị cap hoặc nghẽn GPU/present. | So CPU work, GPU time và frame cap trước khi tối ưu script. |

**“Marker trùng thời điểm spike” chưa đủ chứng minh nhân quả.** Cần thay đổi một yếu tố ở bản thử nghiệm, xác minh thời gian vùng đó giảm **và** p95/p99/hitch count của toàn cảnh được cải thiện mà không làm mất chất lượng gameplay.

## 8. GC, allocation và frame spike trong C#

Nhiều phép cấp phát nhỏ mỗi frame có thể làm heap tăng và dẫn tới những đợt GC ở thời điểm không mong muốn. Những nguồn thường gặp:

- Tạo `new List<T>()`, mảng, closure hoặc delegate mới trong vòng lặp `Update`.
- Ghép string cho HUD và `Debug.Log` liên tục mỗi frame.
- Dùng LINQ hoặc API trả về collection mới ở đường nóng mà không đánh giá allocation.
- Tạo/hủy prefab, audio emitter, Particle System hoặc UI popup dày đặc.
- Deserialize JSON, tạo nhiều đối tượng hoặc tải tài nguyên đúng lúc combat.

### Đường điều tra

1. Thu một lượt **Player Profiler** có GC Alloc/frame, CPU Timeline và thời điểm spike.
2. Xác định frame nào **cấp phát**, không chỉ frame nào **thu gom**. GC có thể chạy sau khi việc tạo rác đã xảy ra ở nhiều frame trước đó.
3. Nếu cần, dùng allocation call stacks/Deep Profile **trong một lượt riêng** để tìm code path gây rác, vì các chế độ này có overhead.
4. Thay bằng reuse/pool, bộ đệm cấp phát sẵn, API `NonAlloc` phù hợp hoặc cập nhật UI theo sự kiện; tránh tối ưu nhầm chỗ.
5. Đo lại cùng cảnh và kiểm tra **GC Alloc giảm có dẫn tới p95/p99 ổn định hơn không**.

**Không đặt mục tiêu “0 B Alloc” cho toàn game bất kể chi phí.** Một thao tác hiếm ở màn loading có thể chấp nhận cấp phát, còn 100 B mỗi frame trong combat 60 FPS có thể đáng chú ý nếu lặp trên hàng trăm NPC. Cần so lợi ích runtime với mức phức tạp của code.

**GC không phải nguồn spike duy nhất:** OS scheduling, driver, upload texture, shader compilation, physics và các sync wait có thể làm hitch ngay cả khi GC Alloc gần 0.

## 9. Physics catch-up, scene loading và shader warm-up

### Physics catch-up

Unity chạy physics theo **fixed timestep**, không theo mỗi frame render. Nếu một frame render bị chậm, engine có thể cần thực hiện **nhiều fixed steps** để bắt kịp thời gian mô phỏng, làm CPU workload tăng trong frame đó. `Time.maximumDeltaTime` và các giới hạn scheduler liên quan có thể ảnh hưởng hành vi khi frame quá chậm.

**Thí nghiệm:** spawn một nhóm Rigidbody/collider trong scene benchmark, quan sát CPU Timeline cùng số lần `FixedUpdate`/`Physics.Simulate` trong các frame chậm. Thử giảm số đối tượng vật lý hoạt động, giảm collision layers không cần thiết hoặc sử dụng phân vùng kích hoạt. **Không tùy tiện tăng fixedDeltaTime** chỉ để che spike: nó đổi độ chính xác và hành vi vật lý, ảnh hưởng va chạm/đạn nhanh.

### Scene/Addressables và tài nguyên mới

Một lệnh tải được gọi “async” không đồng nghĩa **mọi công việc của nó đều diễn ra ngoài Main Thread**. Deserialize, tạo GameObject, Awake/OnEnable, upload GPU và activation vẫn có thể tạo spike. Khi đo:

1. Ghi mốc **bắt đầu tải**, **tài nguyên sẵn sàng**, **scene activation** và **frame spike**.
2. Đo riêng thời gian chuyển scene và trải nghiệm đang chơi.
3. Chia bớt công việc activate/spawn qua nhiều frame nếu gameplay cho phép.
4. Pool những prefab xuất hiện thường xuyên, nhưng kiểm tra memory giữ lại tăng bao nhiêu.
5. Release Addressables/AssetBundle handles đúng vòng đời; không giữ mọi texture để tránh một spike duy nhất.

### Shader compilation, variants và lần đầu render

Một effect mới xuất hiện có thể yêu cầu variant chưa được dùng, upload buffer/texture hoặc tạo render resource. Cách giảm hitch có thể là **chuẩn bị trước các variant/resource cần thiết**, hạn chế tập tính năng/keywords và tải theo màn chuyển thích hợp. Tuy nhiên warm-up mọi variant có thể tăng startup time và memory; cần **đo cả cold-start và warm steady-state**.

**Không “xóa” các frame chuyển cảnh khỏi báo cáo sản phẩm** chỉ vì chúng bất tiện cho benchmark. Hãy phân loại chúng thành test case **Transition/Cold** riêng với tiêu chí UX riêng; người chơi vẫn trải nghiệm mọi frame bị khựng.

## 10. Xây baseline và nhận diện hồi quy qua bản dựng

Muốn phát hiện regression, cần một **baseline đáng tin**, không phải nhớ rằng bản tuần trước “có vẻ mượt hơn”. Mỗi dòng kết quả nên gắn với build ID, nền tảng, device, scenario, FPS target, resolution, quality, trạng thái profiler, ngày đo và số mẫu.

Ví dụ bảng **giả định để luyện phân tích**, không phải kết quả đo Unity thực:

**Điều kiện giả định:** cùng thiết bị, scene, camera path và graphics API; lượt chẩn đoán không bị khóa ở đúng 60 FPS, cùng phương pháp lấy frame interval; mỗi lượt **3.600 frame** sau warm-up. Mục tiêu đánh giá 60 FPS với **budget 16,67 ms** và ngưỡng hitch **33,33 ms** (bảng làm tròn ngưỡng, script có thể thêm margin).

| Chỉ số | Build A – baseline | Build B – candidate | Nhận xét |
| --- | ---: | ---: | --- |
| p50 | 12,3 ms | 12,6 ms | Chênh +0,3 ms, có vẻ nhỏ. |
| p95 | 15,2 ms | 18,4 ms | **+3,2 ms**, vượt budget 60 FPS. |
| p99 | 21,1 ms | 41,5 ms | **+20,4 ms**, tail latency xấu hơn. |
| Maximum | 74 ms | 102 ms | Spike tệ nhất tăng, cần tìm thời điểm. |
| Số frame vượt 16,67 ms | 126 / 3.600 (3,5%) | 414 / 3.600 (11,5%) | Tỷ lệ miss budget tăng mạnh. |
| Hitch > 33,33 ms | 3 / 3.600 | 65 / 3.600 | Số frame giật nghiêm trọng tăng. |

Số liệu được chọn để **phù hợp về phân vị**: baseline p95 dưới 16,67 ms dù có khoảng 3,5% frame vượt budget; candidate p99 trên 33,33 ms và có hơn 1% frame là hitch. Đây là thống kê minh họa, **không phải kết quả cần tái tạo y hệt** trên thiết bị của người học.

### Tính chênh lệch

```text
Delta p95 = 18,4 - 15,2 = +3,2 ms
Delta p99 = 41,5 - 21,1 = +20,4 ms
Tăng hitch count = 65 - 3 = 62 frame
Tăng tỷ lệ frame vượt budget = 11,5% - 3,5% = 8 điểm %
```

Điểm quan trọng: **p50 chỉ tăng 0,3 ms nhưng p99 tăng 20,4 ms**. Nếu nhóm chỉ theo dõi FPS trung bình, rất dễ bỏ sót hồi quy khiến người chơi khó chịu. Trên dữ liệu thật còn phải tìm **vị trí và nguyên nhân** của 65 hitch, không chỉ đánh dấu một cột màu đỏ.

### Ví dụ tiêu chí chặn regression

Một nhóm đặt quy tắc **dành riêng cho scenario này**:

- **p95** không được cao hơn baseline **1,0 ms** *và* phải đáp ứng budget mục tiêu.
- **p99** không được cao hơn baseline **5,0 ms**.
- **Hitch count** không tăng quá **5 frame** trên cùng số frame đo và ngưỡng hitch.
- Không có spike vượt ngưỡng UX quan trọng trong thời điểm né đòn/chuyển điều khiển.

Với số liệu giả định: p95 của B là 18,4 ms > `min(15,2+1,0; 16,67) = 16,2 ms`; p99 B là 41,5 > `21,1+5,0 = 26,1 ms`; hitches B là 65 > `3+5 = 8`. **Build B không đạt** bộ tiêu chí này.

Đây là ví dụ **regression gate**, không phải quy chuẩn chung. Nếu số đo có nhiễu lớn, nhóm cần nhiều lượt đo, khoảng tin cậy hoặc threshold thực tế hơn; không đặt ngưỡng 0,05 ms khi thiết bị dao động vài ms tự nhiên.

## 11. Không nhầm cải thiện trung bình với trải nghiệm tổng thể

Một thay đổi như **giảm chất lượng shader** có thể giúp GPU p50 giảm nhưng gây thêm CPU cost để chuẩn bị resource; **bật cache lớn** có thể giảm hitch khi vào scene nhưng tăng bộ nhớ và khởi động; **defer instantiate** có thể làm một frame nhẹ hơn nhưng kéo dài thời gian tải nội dung tới người chơi.

Mỗi tối ưu cần ghi **một giả thuyết rõ và ít nhất hai chỉ số phù hợp**:

| Thay đổi | Kỳ vọng tích cực | Rủi ro cần đo đồng thời |
| --- | --- | --- |
| Pool 40 impact prefabs | Ít Instantiate/Destroy trong combat, p99 CPU thấp hơn. | RAM tăng và startup spawn lâu hơn. |
| Giảm kích thước particle transparent | GPU time/overdraw giảm. | VFX quá nhỏ, người chơi không đọc được hit. |
| Giảm texture resolution | VRAM và bandwidth giảm. | Texture mờ, mip/normal artefacts. |
| Chuẩn bị shader variants trước màn | Giảm spike lần đầu xuất hiện. | Loading time/startup memory tăng. |
| Chia instantiate qua nhiều frame | Giảm một spike lớn. | Nội dung có thể xuất hiện muộn, thay gameplay timing. |
| Tăng fixed timestep | Giảm số physics steps trong tải nặng. | Độ chính xác collision và cảm giác điều khiển đổi. |

**Quy tắc A/B:** thay đổi một nhóm nguyên nhân có chủ đích, giữ các điều kiện khác tương đương, đo lại **cả CPU/GPU, p95/p99, maximum và hitch count**. Không tự coi “giảm GC Alloc” là thắng nếu frame pacing và độ phản hồi không tốt hơn.

## 12. Lưu kết quả và thiết kế regression gate trên CI

Một hệ thống CI hoặc pipeline nội bộ có thể **build ứng dụng**, chạy một benchmark scenario cố định trên thiết bị/lab phù hợp, thu kết quả rồi so baseline. Unity Test Framework thích hợp cho kiểm thử logic; **benchmark GPU/CPU thực trên thiết bị** là một bài đo riêng và có thể cần phần mềm automation/device farm chuyên dụng.

### Mẫu bản ghi kết quả

```json
{
  "buildId": "game-unity-203",
  "commit": "example-commit",
  "platform": "Android",
  "device": "reference-device-A",
  "scenario": "combat-arena-60-enemies",
  "profile": "quality-medium-1080p",
  "targetFps": 60,
  "samples": 3600,
  "source": "frame-interval-unscaled-delta",
  "statisticsMs": {
    "p50": 12.6,
    "p95": 18.4,
    "p99": 41.5,
    "max": 102.0
  },
  "overBudgetCount": 414,
  "hitchCount": 65,
  "coldStartSeparate": true
}
```

**Đây là schema minh họa cho báo cáo, không phải output mặc định của script.** Khi xuất dữ liệu thật, cần thêm Unity version, graphics API, render scale, VSync/frame cap, build flags, thời lượng thực, nhiệt/điều kiện test và liên kết trace/screenshot. Nếu nguồn là `Time.unscaledDeltaTime`, ghi đúng tên nguồn; **không đổi nhãn thành GPU p99**.

### Chính sách CI đáng tin

1. **Kiểm tra đủ điều kiện:** cùng device class, graphics API, scene fixture, số mẫu tối thiểu, profiler mode và asset catalog.
2. **Thu nhiều lượt:** dùng median theo lượt cho p95/p99 hoặc phân tích phân bố giữa các lượt; ghi cả spread, không chỉ một giá trị.
3. **So với baseline tương thích:** không so trực tiếp hai platform hay hai mức quality khác nhau như một hồi quy.
4. **Đánh dấu kết quả inconclusive:** nếu thermal throttling mạnh, thiếu GPU timing hoặc camera replay lỗi, không chấm “PASS” do có số thấp bất thường.
5. **Gắn bằng chứng:** frame capture/Profiler trace, log scenario, build ID và giới hạn dữ liệu.
6. **Tách cảnh báo với chặn phát hành:** ngưỡng nhẹ cảnh báo, ngưỡng vi phạm rõ chặn merge/release theo chính sách dự án.
7. **Xem lại baseline khi sản phẩm thay đổi:** nếu scene cố ý thêm 30 NPC và đổi gameplay, cần xác nhận **budget mới** thay vì âm thầm cho phép hồi quy.

CI có thể kiểm thử tính đúng của script thu dữ liệu bằng unit test, nhưng việc bật thiết bị thật và thu GPU timings cần môi trường triển khai được quản lý. **Không coi test tự động trong Editor là bằng chứng đã kiểm chứng hiệu năng Player.**

## 13. Nguồn nhiễu và những thống kê dễ gây hiểu sai

| Tình huống | Ảnh hưởng lên số đo | Cách xử lý |
| --- | --- | --- |
| VSync / targetFrameRate khóa 60 | Frame intervals tập trung 16,67/33,33 ms, che headroom. | Kèm CPU/GPU time và có lượt chẩn đoán riêng nếu phù hợp. |
| Thermal throttling mobile | Các lượt về sau có thể chậm dù code không đổi. | Ghi nhiệt, lặp A/B/A, cho thiết bị trở về trạng thái ổn định. |
| Profiler attach / Deep Profile | Overhead instrumentation tạo spike hoặc đổi chi phí CPU. | So cùng profiling flags; kiểm tra lại trên build gần phát hành. |
| Shader hoặc asset chưa warm-up | Spike đầu tiên rất lớn, kéo p99/max. | Đo cold-start riêng, không xóa khỏi đánh giá trải nghiệm. |
| Random seed không cố định | VFX/enemy spawn khác nhau. | Dùng camera/input replay và seed, đồng thời có suite stress khác. |
| Độ phân giải / render scale thay đổi | GPU workload đổi theo số pixel. | Khóa scale cho benchmark hoặc ghi dynamic resolution theo frame. |
| Tải OS/background task | Max spike bất thường, có thể làm sai so sánh. | Chạy nhiều lượt, ghi điều kiện, không tự loại sample “xấu” vô cớ. |
| Mẫu quá ngắn | p99 không ổn định; hiếm khi bắt được hitch. | Tăng sample count và kiểm tra scenario dài hơn. |
| Rolling buffer tràn | Chỉ còn phần cuối của lượt đo. | Tăng capacity hoặc xuất theo từng giai đoạn, ghi số frame bị bỏ. |
| Dùng chỉ p99 | Spike cực hiếm 1/10.000 frame có thể bị che. | Theo dõi maximum, hitch count, streak và time-series. |

**Làm sạch số liệu phải có quy tắc trước khi đo.** Có thể tách warm-up hoặc scene transition theo kịch bản, nhưng không loại thủ công mọi frame trên 50 ms để “sửa” kết quả. Nếu một spike chỉ xảy ra ở đúng thời điểm người chơi tương tác, nó có thể là **dữ liệu quan trọng nhất**.

### Chú ý với so sánh độ trễ cảm nhận

Frame interval, CPU frame time và GPU frame time **không đo trực tiếp input-to-photon latency**. Nếu mục tiêu là giảm độ trễ nút bấm, cần xem thêm input sampling, frame queue, VSync/present và phương pháp đo phù hợp. Một bản B có p95 frame time tốt hơn nhưng tăng buffering vẫn có thể cho cảm giác điều khiển chậm hơn.

## 14. Bài thực hành: theo dõi hồi quy tại CombatArena

**Bối cảnh:** game hành động 3D Unity có scene `CombatArena` với 60 enemy, 20 nguồn Particle System, một HUD cập nhật máu/điểm, âm thanh hit và camera quay theo tuyến cố định. Nhóm vừa thêm hiệu ứng trúng đòn và cơ chế tải prefab. Người học cần biết liệu bản dựng B có tạo hồi quy **frame pacing** so với bản A không.

### Dữ kiện và giả định

| Yếu tố | Giá trị bài tập |
| --- | --- |
| FPS mục tiêu | **60 FPS**, ngân sách lý thuyết **16,67 ms**. |
| Phạm vi test | Một device đích xác định, cùng graphics API và chất lượng hình ảnh. |
| Scene | `CombatArena`, 60 enemy, 20 particle emitters, cùng camera path. |
| Sample | Thu **3.600 frame** sau warm-up cho mỗi lượt steady-state. |
| Nhịp | Có lượt chẩn đoán không bị khóa 60 FPS; ghi rõ VSync/cap thực tế. |
| Ngưỡng hitch | Theo bài tập: > **33,33 ms** (đo riêng với margin nếu dùng script). |
| Hai build | **A = baseline**, **B = candidate** với hệ VFX mới. |

### Phần A — chuẩn bị và thu dữ liệu

1. Tạo scene/fixture ổn định; chuẩn bị camera path hoặc replay input không phụ thuộc sự ngẫu nhiên không kiểm soát.
2. Gắn `FrameIntervalSampler` trên `ProfilingLab`. Gán `capacity = 3600`, `targetFps = 60` và ghi `thresholdMarginMs` đang sử dụng. Nếu muốn đếm hitch chính xác >33,33 ms theo bảng, cần dùng **cùng một chính sách ngưỡng** giữa code/báo cáo; đừng so số có margin khác nhau như cùng định nghĩa.
3. Chạy Build A, warm-up, bắt đầu capture, chạy camera và kết thúc sau đủ mẫu; xuất CSV, ghi metadata.
4. Lặp lại với Build B **cùng điều kiện**; chạy A lần nữa khi cần kiểm tra thermal drift.
5. Mở Unity Profiler từ Player của B, tìm vài frame spike và xác định CPU/GPU/GC/Rendering/Physics/Load cùng marker gameplay phù hợp.

### Phần B — đọc số liệu giả định

Giả sử thu được **bảng ở mục 10**. Trả lời:

- Build B tăng p95 và p99 bao nhiêu mili giây?
- Tỷ lệ frame vượt budget tăng bao nhiêu **điểm phần trăm**?
- Dù p50 chỉ tăng 0,3 ms, tại sao B vẫn có thể khiến người chơi khó chịu?
- Theo ngưỡng gate minh họa, B đạt hay không? Chỉ số nào đủ để kết luận thất bại?
- Có thể kết luận ngay shader VFX là thủ phạm không? Nếu chưa, cần trace/capture nào?

**Đối chiếu:** p95 tăng **3,2 ms**, p99 tăng **20,4 ms**, tỷ lệ vượt budget tăng **8 điểm %**; hitches tăng **62 frame**. B **không đạt** cả ba ngưỡng p95/p99/hitches minh họa. Không thể kết luận VFX GPU là nguyên nhân khi chưa đối chiếu Profiler: hệ VFX mới còn có thể gây CPU Instantiate, ParticleSystem simulation, shader compilation hoặc tải asset lần đầu.

### Phần C — thử một giả thuyết

6. Nếu Timeline chỉ ra `Instantiate` và `Awake` tăng ở lúc spawn impact, thử chuẩn bị **pool VFX** với số lượng phù hợp; đo memory và thời gian khởi tạo cùng p99.
7. Nếu GPU capture cho thấy transparent overdraw cao, thử giảm **diện tích hạt**/số lớp thay vì chỉ giảm số hệ Particle System.
8. Nếu hitch chỉ xảy ra lần đầu, tách cold-start; kiểm tra shader variant/resource loading và chiến lược warm-up phù hợp.
9. Chạy lại cùng scenario sau **một thay đổi**, so với A và B; ghi cả vấn đề hình ảnh/logic gameplay nếu tối ưu làm mất phản hồi hit.
10. Lưu báo cáo: build ID, device, sample count, bảng frame time, số hitch, dữ liệu Profiler/GPU (nếu có), kết luận và việc chưa đo được.

### Phiếu kết quả

| Mục | Nội dung người học điền |
| --- | --- |
| Thiết bị và graphics API | Model, hệ điều hành, API. |
| Build A / B | ID, commit, backend, development flags. |
| Test scenario | Enemy/VFX count, camera path, seed. |
| Điều kiện đo | Độ phân giải, render scale, VSync, targetFrameRate. |
| Warm-up và sample | Thời lượng/số frame, cold hay warm. |
| Frame interval stats | p50, p95, p99, max, over-budget, hitch count. |
| CPU/GPU profiling | Marker gây nghi vấn và ảnh/trace, hoặc nêu không có dữ liệu. |
| Phép thử tối ưu | Thay đổi duy nhất và số liệu A/B/A. |
| Quyết định release | PASS/FAIL/INCONCLUSIVE với lý do. |

**Tiêu chí đạt:** có baseline và candidate được đo với **cùng cấu hình**, phân tích tail latency thay vì chỉ FPS trung bình, chỉ ra ít nhất một frame spike với bằng chứng Profiler, kiểm tra một giả thuyết và ghi đúng hạn chế công cụ. Số liệu giả định không được ghi thành kết quả benchmark Player thật.

## 15. Những lỗi theo dõi hồi quy hay gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| FPS luôn 60 ở cả hai build nhưng B giật hơn | VSync/limit che GPU headroom, B có miss budget. | So frame interval histogram/p95/p99 và CPU/GPU time. |
| p50 tương đương, p99 tệ hơn nhiều | Spike hiếm do GC, tải asset, physics hoặc VFX. | Thu time series, tìm frame tương ứng trong Timeline. |
| Chạy Editor nhanh, Android Player chậm | Graphics API, shader/bandwidth/CPU, texture nén khác. | Profile đúng build target và thiết bị đích. |
| Benchmark thỉnh thoảng thất bại | Thermal, seed, ứng dụng nền hoặc input khác nhau. | Khóa kịch bản, nhiều lượt đo, A/B/A và báo nhiễu. |
| Không có GPU time | Platform/API chưa hỗ trợ counter hoặc chưa bật setting. | Ghi unavailable, dùng GPU capture/vendor tool phù hợp. |
| Chỉ spike ở lần đầu mở menu | Tạo font atlas/dynamic glyph, khởi tạo UI hoặc shader. | Test cold-start riêng, preload có kiểm soát. |
| Spike theo chu kỳ mỗi vài giây | Autosave, GC, analytics, timer hoặc background work. | Gắn marker và log mốc sự kiện, đối chiếu Timeline. |
| Thấy `WaitForTargetFPS` lớn, sửa gameplay script | Nhầm thời gian chờ với CPU script work. | So CPU work, GPU time, VSync/present và targetFPS. |
| Profiler quá nặng khiến game giật | Deep Profile/stack capture overhead. | Chỉ bật chuyên sâu lúc truy nguyên, baseline đo bằng cấu hình nhẹ nhất quán. |
| B có hitch ít hơn nhưng load lâu hơn | Chi phí được dời sang preload. | Báo đồng thời loading time, RAM, steady-state pacing. |
| CSV chỉ ghi phần cuối replay | Buffer vòng bị ghi đè sau khi đủ capacity. | Tăng capacity/chia test, kiểm tra sample và thời lượng. |
| CI báo “cải thiện” từ một lần đo duy nhất | Sai số/baseline cũ hoặc phần cứng khác. | Thêm lượt đo, kiểm tra tương thích và tiêu chí inconclusive. |

## 16. Tự kiểm tra kiến thức

1. Vì sao “trung bình 60 FPS” không đủ kết luận người chơi sẽ thấy mượt?
2. Sự khác biệt giữa **frame interval**, **CPU frame time** và **GPU frame time** là gì?
3. Tại sao không được cộng máy móc CPU + GPU timings để tính thời gian một frame?
4. p50, p95, p99 và hitch count phản ánh những mặt nào khác nhau của độ ổn định?
5. Nếu một spike chỉ xuất hiện 1 lần trong 10.000 frame, chỉ số p99 có luôn bắt được không?
6. Vì sao phải tách **cold-start/transition** khỏi **warm steady-state**?
7. Khi bật VSync, vì sao hai GPU times 8 ms và 14 ms vẫn có thể cùng hiển thị 60 FPS?
8. `Time.unscaledDeltaTime` có phải CPU Profiler hoặc GPU timer chính xác không?
9. Một marker dài trong CPU Timeline có luôn nghĩa C# script đang tự tính toán lâu không?
10. Khi thấy GC spike, vì sao cần kiểm tra các **frame đã cấp phát trước đó**?
11. Physics catch-up có thể làm Main Thread tăng khi một frame đã chậm như thế nào?
12. Vì sao lượt A → B → A giúp nhận ra nhiệt độ hoặc tải nền ảnh hưởng số đo?
13. Với ví dụ, p95 của B tăng bao nhiêu và ngưỡng chặn p95 là bao nhiêu?
14. Nếu GPU timings trên thiết bị trả về 0 hoặc không hỗ trợ, báo cáo cần ghi gì?
15. Khi chuyển công việc khởi tạo VFX từ combat sang loading screen, cần đo thêm chỉ số nào?

**Gợi ý tự đối chiếu:**

1. Vài frame rất chậm vẫn gây khựng dù trung bình đẹp; cần phân vị, maximum và hitch count.
2. Frame interval là nhịp lấy mẫu/cập nhật, CPU/GPU timings đo các phần xử lý tương ứng khi công cụ hỗ trợ.
3. CPU/GPU có thể chồng lấp, kèm chờ VSync/present/driver.
4. p50 là điển hình, p95/p99 là đuôi chậm, hitch count đếm frame vượt ngưỡng nghiêm trọng.
5. **Không.** Một spike rất hiếm có thể không đủ để đẩy p99; xem max và time series.
6. Để không che hitch lần đầu và cũng không làm sai kết luận steady-state bởi chi phí chuẩn bị.
7. Cả hai có thể xong trước deadline trình bày 16,67 ms, nhưng headroom khác.
8. **Không.** Nó chỉ là khoảng thời gian frame theo đồng hồ unscaled của Unity.
9. **Không.** Timeline marker có thể chứa chờ render, lock, scheduling hoặc I/O.
10. GC có thể thu dọn rác từ allocation tích lũy, không chỉ của frame GC chạy.
11. Engine có thể thực hiện nhiều fixed steps để bắt kịp, làm việc physics dồn vào một frame.
12. Nếu A chạy lại cũng chậm, sự khác biệt có thể do nhiệt hoặc môi trường, không riêng B.
13. p95 B tăng **3,2 ms**, ngưỡng gate ví dụ là **16,2 ms** (min của baseline+1 và budget 16,67).
14. Ghi **GPU timing unavailable**, nêu công cụ/cấu hình và chuyển sang GPU capture/vendor tool khi cần.
15. Thời gian load/khởi động, memory peak và cả frame pacing sau khi preload.

**Kết luận:** theo dõi hiệu năng qua các bản dựng là **đo độ ổn định trong cùng một điều kiện**, không chỉ săn FPS trung bình cao. Hãy ghi frame interval cùng CPU/GPU timings phù hợp, ưu tiên p95/p99, hitch count và các frame cụ thể; dùng Profiler/marker để tìm nguyên nhân thật, so baseline với candidate bằng kịch bản lặp lại và kiểm tra cold-start riêng. Một tối ưu chỉ đáng chấp nhận khi **frame pacing, thời gian tải, tài nguyên và khả năng đọc gameplay** đáp ứng ngân sách trên Player của thiết bị đích.
