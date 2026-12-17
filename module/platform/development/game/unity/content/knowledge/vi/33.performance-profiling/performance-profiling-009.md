# Thiết kế cảnh benchmark và kịch bản tải đại diện trong Unity

## 1. Benchmark phải trả lời câu hỏi của trò chơi thật

Một prototype Unity chạy **120 FPS** trong scene trống chưa chứng minh được rằng trận đánh thật với **80 kẻ địch, vật lý, animation, HUD và VFX** đạt 60 FPS trên điện thoại. Ngược lại, cho 10.000 particle xuất hiện cùng một lúc có thể khiến GPU quá tải nhưng lại **không đại diện** cho khoảnh khắc nào người chơi thực sự gặp. Cả hai phép thử đều tạo ra con số, nhưng chưa chắc giúp nhóm ra quyết định đúng.

Trong chương **Đo hiệu năng** của module **GAME_UNITY**, chúng ta sẽ xây một **cảnh benchmark có thể tái chạy** và một **bộ kịch bản tải** dựa trên gameplay: scene, GameObject/prefab, C#/MonoBehaviour, vật lý, rendering, âm thanh, UI, quản lý tài nguyên và tốc độ trên thiết bị đích.

Mục tiêu là trả lời được bốn câu hỏi:

1. **Thử cái gì?** Tình huống gameplay nào chi phối trải nghiệm: di chuyển bình thường, chiến đấu đông, tải scene hay mở inventory?
2. **Giữ những gì cố định?** Build, camera, seed, số actor, quality, độ phân giải, thiết bị, trạng thái nóng/lạnh.
3. **Đo bằng gì?** Frame time, P50/P95/P99, CPU/GPU time, GC, memory, tải asset và các marker riêng.
4. **Quyết định thế nào?** So baseline và candidate trong cùng điều kiện, ghi cả cải thiện lẫn đánh đổi; không chỉ so FPS trung bình.

Sau bài học, bạn có thể thiết kế và chạy một scene benchmark `BenchmarkArena`, tự động đặt tải có seed cố định, thu phân phối frame time, dùng Profiler để xác định nút thắt, lập ma trận đo trên thiết bị thật và diễn giải số liệu.

**Phạm vi:** Unity 6, ví dụ render bằng **URP** và code C#. Các ngưỡng và số FPS trong bài là **mục tiêu giả định để thực hành**, không phải benchmark đã được đo hay thông số bảo đảm của Unity. Cần đo lại bằng đúng build, nền tảng và thiết bị của dự án.

## 2. Một cảnh benchmark đại diện có cấu trúc ra sao?

Benchmark không nên chỉ là một “stress scene”. Hãy chọn **một đường chơi hoặc khoảnh khắc tiêu biểu** từ game thật, sau đó tái dựng thành test dễ kiểm soát. Ví dụ game hành động MiniRunner có bản đồ đấu trường và những tải sau:

| Thành phần | Tải bình thường | Tải nặng hợp lý | Rủi ro hiệu năng |
| --- | ---: | ---: | --- |
| Environment static | 1 đấu trường, tường, sàn và props | Cùng scene, camera nhìn qua khu nhiều geometry | Draw calls, bóng, culling, GPU bandwidth |
| NPC có animation/AI | 20 actor | 80 actor | Scripts, Animator, SkinnedMeshRenderer |
| Physics | Vài Rigidbody/Collider hoạt động | 80 actor cùng di chuyển/va chạm | FixedUpdate, broadphase, contact, raycast |
| Particle/VFX | Hit spark và trail rải rác | 40 VFX đồng thời trong một thời đoạn | Transparent overdraw, CPU/GPU VFX |
| UI | HP, đạn, 1 mục nhiệm vụ | Inventory mở với 200 item, nhiều cập nhật | Canvas rebuild/UI Toolkit layout, text |
| Tải tài nguyên | Scene/asset đã sẵn | Chuyển khu vực, cold load Addressables | I/O, upload texture, shader variant, memory spike |
| Audio | Nhạc nền + vài SFX | Nhiều hit/voice cùng lúc | Voice count, decoding/mixer, CPU |

Đây là **bảng tình huống thiết kế**, không phải giới hạn Unity hay cấu hình tốt nhất. Muốn tải thực sự đại diện, hãy hỏi nhóm thiết kế:

- Có bao nhiêu actor **đồng thời trên màn hình**, không chỉ tổng spawn trong level?
- Camera thường nhìn xa đến đâu, có bao nhiêu đèn/đổ bóng, VFX trong lúc cao trào chiếm bao nhiêu màn hình?
- Game có bắn projectile, dùng raycast hay physics contact? Có bao nhiêu sự kiện mỗi giây?
- Giao diện có mở lúc đang đánh nhau không? Có thay text, cập nhật quest hoặc inventory theo sự kiện?
- Có tải scene/asset động giữa gameplay không; nếu có, tình huống đó xảy ra bao lâu và bao nhiêu lần?

**Benchmark đúng giúp giữ tải đại diện, không thay thế profiling gameplay thật.** Sau khi tìm bottleneck, cần kiểm tra lại trong màn chơi sản phẩm vì script, AI, culling và tài nguyên đã tạo trong benchmark có thể khác production.

### 2.1. Chia thành kịch bản, đừng trộn mọi chi phí

| Scenario ID | Kịch bản | Cần có | Không nên trộn |
| --- | --- | --- | --- |
| `idle-camera` | Camera đi qua cảnh tĩnh | Lighting, geometry, bóng, post-process | Burst spawn |
| `steady-crowd` | 80 Enemy tồn tại trước khi đo | Animation, AI, collision, rendering | Chi phí Instantiate ban đầu |
| `spawn-burst` | 80 Enemy được sinh trong cửa sổ đo | Instantiate, Awake/OnEnable, pooling, spike | Kết luận về steady-state FPS |
| `combat-vfx` | Cùng camera và số actor, 40 hit effects | VFX, projectile, audio, UI feedback | Lỗi do đổi luôn quality |
| `inventory-scroll` | Cuộn 200/2.000 dòng UI | UI binding, text, icons, layout | Kết luận về GPU trong combat |
| `cold-transition` | Tải scene/asset chưa ở cache | Load latency, memory peak, shader warm-up | Warm reload được coi là cold load |
| `soak-20m` | Chơi liên tục 20 phút | Memory drift, thermal, GC, frame pacing | Gộp số liệu lúc máy mát và lúc nóng |

Với **từng scenario**, ghi rõ điều kiện bắt đầu, hành động tạo tải, thời gian warm-up, cửa sổ đo, điều kiện kết thúc, tiêu chí pass và những dữ liệu cần xuất. Không cộng số frame của các tình huống độc lập rồi gọi đó là một “điểm hiệu năng tổng”.

## 3. Frame time, CPU/GPU và các phân vị phải được hiểu đúng

Với mục tiêu FPS, frame budget lý thuyết là:

\[
\text{frameBudgetMs}=\frac{1000}{\text{targetFPS}}.
\]

| Mục tiêu | Thời gian tối đa lý thuyết mỗi frame |
| --- | ---: |
| 30 FPS | 33,33 ms |
| 60 FPS | 16,67 ms |
| 90 FPS | 11,11 ms |
| 120 FPS | 8,33 ms |

**FPS trung bình có thể che các khung bị giật.** Một scene chạy phần lớn ở 12 ms nhưng thỉnh thoảng mất 45 ms khi tải texture vẫn có thể cho FPS trung bình cao, trong khi người chơi cảm nhận rõ tiếng bắn/trúng đòn bị trễ.

### 3.1. Thống kê nên ghi

| Chỉ số | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| **Mean frame time** | Trung bình số ms/frame trong cửa sổ đo | Dễ bị kéo bởi spike |
| **P50 (median)** | 50% frame có thời gian nhỏ hơn hoặc bằng ngưỡng này | “Khung hình điển hình” |
| **P95** | 95% frame có thời gian nhỏ hơn hoặc bằng ngưỡng này | Độ ổn định khi tải cao |
| **P99** | 99% frame có thời gian nhỏ hơn hoặc bằng ngưỡng này | Các đuôi xấu, giật thỉnh thoảng |
| **Max / spike count** | Khung chậm nhất; số frame vượt ngưỡng 16,67/33,33 ms | Phát hiện hitch nặng |
| **CPU main/render thread time** | Thời gian phần việc CPU theo Profiler | Cần xem waiting, Job/worker và sync |
| **GPU frame time** | Thời gian thực thi frame trên GPU nếu nền tảng hỗ trợ đo | So với CPU để tìm bottleneck |
| **Memory / GC / asset load** | Bộ nhớ, allocation, thời gian và peak khi load | Không suy từ FPS |

**Định nghĩa phân vị trong bài:** sort `N` frame time theo thứ tự tăng dần; phân vị `p` lấy phần tử tại vị trí `ceil(p × N)` (đếm từ 1). Các công cụ có thể dùng phép nội suy khác; khi so hai báo cáo, giữ **cùng định nghĩa và cùng cách lấy mẫu**.

Ví dụ tập thời gian `[10, 11, 12, 12, 13, 14, 14, 16, 22, 45] ms` đã được sắp tăng:

- `P50` ở thứ tự `ceil(0,50 × 10)=5` → **13 ms**.
- `P95` ở thứ tự `ceil(0,95 × 10)=10` → **45 ms**.
- `max` → **45 ms**.

Tập chỉ có 10 frame khiến P95 phụ thuộc mạnh vào một spike; trong benchmark thực tế, đo **hàng trăm hoặc hàng nghìn frame** và lặp nhiều lượt. Không dùng một đoạn 10 frame để công bố chỉ tiêu P95 sản phẩm.

### 3.2. `Time.unscaledDeltaTime` **không phải** GPU time

`Time.unscaledDeltaTime × 1000` phản ánh **thời gian khung hình từ góc nhìn vòng lặp game**, không tách riêng được phần CPU đang làm việc, GPU xử lý, chờ VSync, frame cap hoặc lịch hệ điều hành. Đây là một **chỉ số frame pacing gần đúng, rất hữu ích cho thống kê thực hành**, nhưng không thay Unity Profiler và công cụ GPU.

Ngoài ra:

- **CPU main thread và render thread có thể chạy chồng lên GPU**; không cộng CPU ms + GPU ms thành frame time.
- Khi VSync hoặc `Application.targetFrameRate` chặn tốc độ, main thread có thể chờ; “CPU frame = 16,67 ms” **không đồng nghĩa** 16,67 ms toàn là scripting.
- Unity Profiler dùng **Development Build** để kết nối và có overhead; cần xác minh trải nghiệm bằng một bản **Release/non-development** tương ứng.
- Thời gian GPU không phải lúc nào được driver/platform báo. Nếu trường GPU là 0 hoặc không có, ghi **Unavailable**, không coi nó là “GPU = 0 ms”.

## 4. Khóa biến trước khi đo: manifest của một lượt benchmark

Để hai con số so được với nhau, cần tái hiện **đúng build và đúng điều kiện thiết bị**.

| Nhóm | Phải ghi và giữ nguyên giữa A/B |
| --- | --- |
| **Source/build** | Build ID, commit, Unity + URP/Input System/Addressables versions, Build Profile, backend Mono/IL2CPP, stripping |
| **Graphics** | Graphics API, URP Asset/Renderer, Quality, render scale, resolution, MSAA, shadows, HDR, dynamic resolution |
| **Thiết bị** | Model, GPU/driver, OS, RAM, orientation, refresh rate, dung lượng trống, battery/power mode |
| **Game content** | Scene/checkpoint, prefab versions, actor count, animation/AI, VFX density, asset catalogue, audio |
| **Scenario** | Seed, đường camera, tốc độ, thời điểm spawn, warm-up, capture duration, phép thử cold/warm |
| **Môi trường** | Nhiệt độ/tình trạng máy mát hay nóng, app nền, Wi-Fi/cáp profiling, các app nền khác |
| **Measurement** | Profiler modules, sample rate, time window, thống kê percentile, đơn vị, cách loại invalid frames |

### 4.1. VSync, giới hạn FPS và Dynamic Resolution

**Không âm thầm tắt mọi giới hạn** rồi so với gameplay vốn khóa 60 FPS. Chọn một trong hai chính sách và ghi rõ:

1. **Đo trải nghiệm trong cấu hình thực:** giữ VSync/targetFrameRate/dynamic resolution như sản phẩm, đo frame pacing, hitch và chất lượng thực.
2. **Đo headroom/bottleneck:** tạm thay một thiết lập có kiểm soát để xem tải CPU/GPU, nhưng kết quả thuộc một **scenario chẩn đoán khác**, không trộn vào baseline.

Trên desktop, `QualitySettings.vSyncCount` có thể ưu tiên hơn `Application.targetFrameRate` khi VSync đang bật; trên mobile chính sách pacing phụ thuộc nền tảng. Với dynamic resolution, frame time giảm có thể đi kèm **render scale giảm** — đó là đánh đổi chất lượng, không phải tối ưu miễn phí.

### 4.2. Vì sao phải có cả Development lẫn Release?

| Bản | Tác dụng | Hạn chế |
| --- | --- | --- |
| **Editor Play Mode** | Lặp nhanh, debug script/scene | EditorLoop, domain reload và GPU khác player |
| **Development Build + Profiler** | CPU/GPU Timeline, marker, memory, frame debugger tùy platform | Instrumentation và kết nối làm thay đổi tải |
| **Release Build trên thiết bị** | Gần người dùng, kiểm tra frame pacing/hitch thật | Ít thông tin chi tiết; cần overlay/telemetry an toàn nếu cho phép |

Không lấy FPS trong Editor để chứng minh cấu hình Android/iOS đạt chỉ tiêu. Không dùng **Deep Profiling** khi muốn đo baseline tuyệt đối: nó có thêm chi phí và thường phù hợp điều tra sâu một đoạn mã cụ thể hơn.

## 5. Dựng scene `BenchmarkArena` đủ giống gameplay nhưng dễ kiểm soát

Trong Unity, tạo scene `BenchmarkArena` có cấu trúc:

```text
BenchmarkArena
├── EnvironmentRoot              (tường, sàn, props tĩnh)
├── LightingRoot                 (Main Light, baked GI/probes nếu game có)
├── SpawnRoot                    (parent của actor được benchmark tạo)
├── EffectsRoot                  (VFX/particle pools)
├── PhysicsRoot                  (collider, Rigidbody, raycast targets)
├── UIOverlay                    (HUD / inventory panel)
├── CameraPath
│   ├── StartPoint
│   └── EndPoint
└── BenchmarkController
    ├── BenchmarkScenarioDriver
    └── BenchmarkFrameSampler
```

**Bố cục vật thể phải tương đồng với đường chơi**, không chỉ giống số lượng:

- Nơi đông actor cần có **occlusion, cùng loại mesh/skinning, cùng đèn và shadow** như màn thật.
- Collider và script AI phải dùng **quy tắc/khối lượng công việc đại diện**. Tắt AI để đạt FPS cao chỉ hợp lệ cho một phép đo rendering cô lập có nhãn rõ.
- Hiệu ứng VFX dùng shader, flipbook và số lớp trong suốt như gameplay; không thay bằng một Cube đặc rồi kết luận GPU ổn.
- UI dùng đúng Canvas/UI Toolkit, font, sprite và cập nhật trạng thái; nếu test UI, hãy chạy kịch bản scroll/binding cụ thể.
- Asset được tham chiếu hoặc tải qua đúng hệ thống (scene references/Addressables) như sản phẩm, thay vì gán một texture đã preload mà không ghi sự khác biệt.

**Tách điều kiện đo:** đừng dùng một scene duy nhất với toàn bộ VFX, physics, UI và asset loading chạy cực đại cùng lúc, rồi suy ra bottleneck nào. Dùng cùng **bối cảnh scene** và các scenario có bật/tắt tải riêng; khi tìm thấy nguyên nhân, kiểm thử lại tổ hợp tải thực tế.

### 5.1. Tiêu chí “đại diện” nên dựa trên quan sát

Lấy một đường gameplay hoặc video thực tế làm mẫu. Ví dụ 80 Enemy đồng thời là **worst plausible encounter** nếu trận cuối có tối đa 80 Enemy; với game không bao giờ có hơn 15 Enemy, con số 80 chỉ là **stress test mở rộng** và phải được ghi riêng.

Nên chọn ít nhất:

- **Typical path:** người chơi gặp thường xuyên.
- **Heavy path:** tải cao nhưng có thể xuất hiện theo thiết kế.
- **Transition/spike:** spawn, loading, UI open, boss phase hoặc shader warm-up.
- **Long soak:** kiểm tra tích lũy memory, thermal và chất lượng frame pacing sau thời gian dài.

## 6. Vòng đời một kịch bản benchmark

Một lượt đo steady-state nên có:

```text
Khởi tạo/Load scene
       │
       ▼
Thiết lập seed + asset/prefab + số actor
       │
       ▼
Warm-up (ví dụ 5 giây, không tính vào P95)
       │
       ▼
Capture (ví dụ 30 giây, cùng đường camera)
       │
       ▼
Tính Mean / P50 / P95 / P99 / slow frames
       │
       ▼
Lưu manifest và kết quả, kiểm tra số actor
       │
       ▼
Cleanup / Reload scene trước lượt mới
```

Khi phân biệt **cold load** và **warm load**, **không warm-up trước phép đo cold load**; chi phí cold start chính là điều cần quan sát. Đặt cửa sổ đo bao trùm tải scene/asset theo sự kiện tương ứng, chứ không bỏ mất spike rồi chỉ báo frame time khi mọi thứ đã ấm cache.

### 6.1. Ba loại đo không nên cộng làm một

| Loại | Bắt đầu đo khi nào? | Kết thúc khi nào? |
| --- | --- | --- |
| **Steady-state** | Sau khi actor, shader và asset sẵn sàng | Hết đường camera 30–60 giây |
| **Burst/spike** | Ngay **trước** spawn/khởi tạo hiệu ứng | Sau khi tải và các frame ảnh hưởng ổn định |
| **Cold transition** | Trước yêu cầu load scene/Addressables | Scene tương tác được và hình ảnh đạt trạng thái sẵn sàng |

Nếu benchmark có phép thử spawn 80 Enemy, hãy đo **số instance thực sự spawn** cùng mã prefab và chi phí ở khung có hoạt động đó. Nếu workload không hoàn tất trong cửa sổ đo, kết quả **không tương đương** lượt khác dù percentile có vẻ tốt hơn.

## 7. C# ví dụ 1: lấy phân phối frame time theo từng cửa sổ

Tạo file `BenchmarkFrameSampler.cs` dưới thư mục runtime. Script thu `Time.unscaledDeltaTime` khi capture đang bật, **không ghi Debug.Log mỗi frame**, sau đó sort một bản sao để tính percentile. Đây là bộ đo **frame pacing**, không phải CPU hoặc GPU profiler.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Performance
{
    public sealed class BenchmarkFrameSampler : MonoBehaviour
    {
        [SerializeField, Min(100)] private int _maxSamples = 10000;
        [SerializeField, Min(1f)] private float _slowFrameMs = 16.67f;

        private readonly List<float> _samples = new List<float>(4096);
        private bool _capturing;
        private bool _truncated;
        private string _scenarioId;

        public bool IsCapturing => _capturing;

        public void Begin(string scenarioId)
        {
            _scenarioId = string.IsNullOrWhiteSpace(scenarioId)
                ? "unnamed" : scenarioId;
            _samples.Clear();
            _truncated = false;
            _capturing = true;
            Debug.Log("[BENCH] begin scenario=" + _scenarioId, this);
        }

        private void Update()
        {
            if (!_capturing)
                return;

            if (_samples.Count >= _maxSamples)
            {
                _truncated = true;
                return;
            }

            float ms = Time.unscaledDeltaTime * 1000f;
            if (ms > 0f && !float.IsNaN(ms) &&
                !float.IsInfinity(ms))
                _samples.Add(ms);
        }

        public void End()
        {
            if (!_capturing) return;
            _capturing = false;

            if (_samples.Count == 0)
            {
                Debug.LogWarning("[BENCH] Không có frame hợp lệ.", this);
                return;
            }

            float[] sorted = _samples.ToArray();
            Array.Sort(sorted);

            double sum = 0d;
            int slow = 0;
            foreach (float ms in sorted)
            {
                sum += ms;
                if (ms > _slowFrameMs) slow++;
            }

            Debug.Log(
                $"[BENCH] scenario={_scenarioId} " +
                $"frames={sorted.Length} " +
                $"meanMs={sum / sorted.Length:F2} " +
                $"P50={Percentile(sorted, 0.50f):F2} " +
                $"P95={Percentile(sorted, 0.95f):F2} " +
                $"P99={Percentile(sorted, 0.99f):F2} " +
                $"maxMs={sorted[sorted.Length - 1]:F2} " +
                $"over{_slowFrameMs:F2}ms={slow} " +
                $"truncated={_truncated}",
                this);

            if (_truncated)
                Debug.LogWarning(
                    "[BENCH] Hết sample capacity; " +
                    "không dùng kết quả để so toàn bộ cửa sổ đo.",
                    this);
        }

        public void Cancel()
        {
            _capturing = false;
            _truncated = false;
            _samples.Clear();
        }

        private static float Percentile(float[] sorted, float p)
        {
            int index = Mathf.Clamp(
                Mathf.CeilToInt(p * sorted.Length) - 1,
                0, sorted.Length - 1);
            return sorted[index];
        }

        private void OnDisable() => Cancel();
    }
}
```

**Cách dùng:** Một controller gọi `Begin("steady-crowd")` sau warm-up, chờ hết thời gian đo rồi gọi `End()`. Console in đúng **một** báo cáo cuối lượt; lưu báo cáo cùng Build ID và manifest. Với 30 giây ở khoảng 60 FPS, thường sẽ có gần **1.800 mẫu**, nhưng số mẫu thật phụ thuộc tốc độ chạy và khi app bị pause.

**Giới hạn cần ghi trong báo cáo:**

- `Time.unscaledDeltaTime` không bao gồm phân tách CPU/GPU time, không phát hiện riêng upload texture hoặc GPU idle.
- Dữ liệu bắt đầu vào `Update` sau `Begin` có thể lệch đến một frame so với marker điều khiển trong Coroutine; dùng mốc Profiler Timeline nếu cần phân tích frame chính xác.
- `_maxSamples` giới hạn dữ liệu; nếu capture chạm giới hạn trước khi kịch bản kết thúc, báo cáo phải ghi **truncated** và không so tương đương lượt đầy đủ. Trong lab đặt đủ lớn cho 30 giây.
- Các frame tạm dừng app có thể tạo một delta lớn sau Resume; với phép thử **soak/foreground** phải xác định trước sẽ tính hay loại trường hợp ấy. Không xóa outlier chỉ vì kết quả xấu.
- Khi cần lưu CSV/JSON, thực hiện **sau cửa sổ đo** và đặt file vào `Application.persistentDataPath` theo cơ chế platform phù hợp; đừng ghi từng frame làm nhiễu phép đo.

## 8. C# ví dụ 2: tạo tải có seed, warm-up và camera path

Tạo `BenchmarkScenarioDriver.cs`. Script có hai chế độ khác nhau:

- `SteadyCrowd`: tạo actor **trước warm-up**, rồi đo cảnh các actor đã tồn tại.
- `SpawnBurst`: warm-up khi chưa có actor, sau đó spawn **trong cửa sổ đo** để thấy chi phí khởi tạo.

Mỗi lượt dùng cùng `System.Random(seed)` để đặt actor vào các tọa độ tương ứng. Camera đi theo hai mốc Transform trong khoảng thời gian thực, giúp cùng góc nhìn xuất hiện ở các mốc `elapsedSeconds` giống nhau.

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;

namespace MiniRunner.Performance
{
    public enum BenchmarkLoadMode
    {
        SteadyCrowd,
        SpawnBurst
    }

    public sealed class BenchmarkScenarioDriver : MonoBehaviour
    {
        private static readonly ProfilerMarker SpawnMarker =
            new ProfilerMarker("MiniRunner.Benchmark.Spawn");

        [SerializeField] private BenchmarkLoadMode _mode;
        [SerializeField] private GameObject _actorPrefab;
        [SerializeField] private Transform _spawnRoot;
        [SerializeField] private Camera _camera;
        [SerializeField] private Transform _pathStart;
        [SerializeField] private Transform _pathEnd;
        [SerializeField] private BenchmarkFrameSampler _sampler;

        [SerializeField] private int _seed = 41023;
        [SerializeField, Min(1)] private int _actorCount = 80;
        [SerializeField, Min(1)] private int _perFrame = 10;
        [SerializeField, Min(0.1f)] private float _radius = 12f;
        [SerializeField, Min(0f)] private float _warmupSeconds = 5f;
        [SerializeField, Min(1f)] private float _measureSeconds = 30f;
        [SerializeField, Min(0.1f)] private float _oneWaySeconds = 8f;

        private readonly List<GameObject> _spawned =
            new List<GameObject>();
        private Coroutine _run;
        private Coroutine _burst;

        [ContextMenu("Run Benchmark Case")]
        public void RunCase()
        {
            if (!isActiveAndEnabled || _run != null ||
                _actorPrefab == null || _spawnRoot == null ||
                _sampler == null || _camera == null ||
                _pathStart == null || _pathEnd == null)
            {
                Debug.LogWarning(
                    "Scenario đang chạy hoặc thiếu reference.", this);
                return;
            }
            _run = StartCoroutine(ExecuteCase());
        }

        private IEnumerator ExecuteCase()
        {
            ClearSpawned();
            // Destroy của Unity không lập tức xóa object.
            yield return null;

            var rng = new System.Random(_seed);
            string id = _mode.ToString() + "-seed-" + _seed;
            Debug.Log(
                $"[BENCH] setup mode={_mode} seed={_seed} " +
                $"actors={_actorCount} perFrame={_perFrame}", this);

            if (_mode == BenchmarkLoadMode.SteadyCrowd)
                yield return SpawnInBatches(rng);

            if (_warmupSeconds > 0f)
                yield return new WaitForSecondsRealtime(
                    _warmupSeconds);

            float start = Time.realtimeSinceStartup;
            _sampler.Begin(id);

            if (_mode == BenchmarkLoadMode.SpawnBurst)
                _burst = StartCoroutine(SpawnBurstRoutine(rng));

            while (Time.realtimeSinceStartup - start <
                   _measureSeconds)
            {
                float elapsed = Time.realtimeSinceStartup - start;
                MoveCamera(elapsed);
                yield return null;
            }

            if (_burst != null)
            {
                Debug.LogWarning(
                    "[BENCH] Burst chưa hoàn thành khi hết đo.", this);
                StopCoroutine(_burst);
                _burst = null;
            }

            _sampler.End();
            Debug.Log(
                "[BENCH] completed spawned=" + _spawned.Count,
                this);
            _run = null;
        }

        private IEnumerator SpawnBurstRoutine(System.Random rng)
        {
            yield return SpawnInBatches(rng);
            _burst = null;
        }

        private IEnumerator SpawnInBatches(System.Random rng)
        {
            for (int i = 0; i < _actorCount; i++)
            {
                float angle = (float)rng.NextDouble() *
                    Mathf.PI * 2f;
                float distance = _radius *
                    Mathf.Sqrt((float)rng.NextDouble());
                Vector3 offset = new Vector3(
                    Mathf.Cos(angle) * distance,
                    0f,
                    Mathf.Sin(angle) * distance);

                GameObject actor;
                using (SpawnMarker.Auto())
                {
                    actor = Instantiate(
                        _actorPrefab,
                        _spawnRoot.position + offset,
                        Quaternion.identity, _spawnRoot);
                }
                _spawned.Add(actor);

                if ((i + 1) % _perFrame == 0)
                    yield return null;
            }
        }

        private void MoveCamera(float elapsed)
        {
            float t = Mathf.PingPong(
                elapsed / _oneWaySeconds, 1f);
            _camera.transform.SetPositionAndRotation(
                Vector3.Lerp(_pathStart.position, _pathEnd.position, t),
                Quaternion.Slerp(
                    _pathStart.rotation, _pathEnd.rotation, t));
        }

        private void ClearSpawned()
        {
            foreach (GameObject actor in _spawned)
                if (actor != null) Destroy(actor);
            _spawned.Clear();
        }

        private void OnDisable()
        {
            if (_run != null) StopCoroutine(_run);
            if (_burst != null) StopCoroutine(_burst);
            _run = null;
            _burst = null;
            _sampler?.Cancel();
            ClearSpawned();
        }
    }
}
```

### 8.1. Lắp scene và chạy lần đầu

1. Tạo **hai empty Transform** `CameraPath/StartPoint` và `EndPoint` với cùng cách nhìn tương ứng đường người chơi thực.
2. Chuẩn bị prefab actor có **cùng Renderer/Animator/Collider/AI cần benchmark**. Gán `_actorPrefab` từ Project và gán `SpawnRoot` trong scene.
3. Gắn `BenchmarkFrameSampler` và `BenchmarkScenarioDriver`, kéo đúng các reference.
4. Chọn `SteadyCrowd`, `seed = 41023`, `actorCount = 80`, `perFrame = 10`, `warmupSeconds = 5`, `measureSeconds = 30`. Nhấn **Run Benchmark Case** trong Context Menu của component khi đang Play.
5. Chạy lại với **cùng build/cấu hình**, lưu Mean/P50/P95/P99 và số actor; thử `SpawnBurst` như **một scenario khác**, không cộng dữ liệu hai lượt.
6. Đặt marker `MiniRunner.Benchmark.Spawn` vào Profiler Timeline để xem khung frame có Instantiate. Thử đổi actor prefab có nhiều component/Animator và so trên target device.

**Với 80 actor và 10 actor/frame**, workload spawn gồm **8 lô**. Lượt `SteadyCrowd` tạo trước đo; lượt `SpawnBurst` tạo trong thời gian đo. Nếu script AI kích hoạt và tự di chuyển ngẫu nhiên, việc khóa tọa độ spawn **chưa chắc khóa toàn bộ hành vi**. Để tái chạy chặt hơn, cho AI dùng cùng lịch input/seed riêng hoặc chạy chế độ animation/physics được kiểm soát. Không tắt AI mà vẫn báo kịch bản đang đo “80 AI hoạt động”.

### 8.2. Điều cần cải tiến khi dùng production

Mẫu cố ý minh họa `Instantiate/Destroy` để đo **chi phí sinh object**. Với gameplay dùng **Object Pool**, hãy tạo scenario khác gọi **cùng pool của sản phẩm**, đo cold pool và warmed pool riêng. Nếu benchmark chạy đi chạy lại liên tục mà không reload scene/asset, bộ nhớ/cache và shader có thể đã ấm; phải ghi rõ lượt đó là warm.

Sau khi `_sampler.End()`, actor được giữ trong scene cho tới lượt tiếp theo hoặc khi component bị disable; điều này giúp QA kiểm tra trạng thái sau đo nhưng cũng **không tự trở về mức memory ban đầu**. Muốn đối chiếu memory leak, hãy kiểm tra cả sau khi cleanup/scene reload.

## 9. Đo CPU/GPU chuyên sâu: mở đúng công cụ sau khi có baseline

### 9.1. Unity Profiler trên player của thiết bị đích

1. Mở **File → Build Profiles** trong Unity 6, chọn target platform.
2. Bật **Development Build**, bật **Autoconnect Profiler** nếu cần kết nối, build và chạy trên thiết bị thật.
3. Mở **Window → Analysis → Profiler**, attach vào **Player trên thiết bị**, không chọn nhầm Editor.
4. Chạy đúng scenario seed/camera và thu **CPU Usage**, **GPU Usage** (nếu supported), **Rendering**, **Memory**, **Physics** và **UI** theo mục tiêu.
5. Chọn frame P95/spike trong Timeline, xem phần việc nào chiếm thời gian. Dùng marker `MiniRunner.Benchmark.Spawn` giúp định vị workload của ví dụ.
6. Sau khi xác định nghi vấn, đo lại bằng **Release build** không gắn Profiler để kiểm tra kết quả player thực.

**CPU main-thread time, GPU time, Profiler-overhead và frame pacing không phải một số.** Một frame có `WaitForTargetFPS` cao có thể chỉ là chờ do giới hạn FPS. Một scene GPU-bound có thể cho CPU main thread hoạt động ít hơn GPU; ngược lại, nhiều Animator, Physics hoặc GC có thể chặn CPU.

### 9.2. ProfilerRecorder khi cần một bộ đếm riêng

Unity 6 hỗ trợ `ProfilerRecorder` để đọc counter/marker đã được profiler cung cấp. Ví dụ **đọc thời gian marker Main Thread của frame gần nhất**, không ghi log mỗi frame:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class MainThreadSampleProbe : MonoBehaviour
{
    private ProfilerRecorder _mainThread;

    private void OnEnable()
    {
        _mainThread = ProfilerRecorder.StartNew(
            ProfilerCategory.Internal, "Main Thread", 1);
    }

    [ContextMenu("Print Last Main Thread Time")]
    private void PrintLast()
    {
        if (!_mainThread.Valid || _mainThread.Count == 0)
        {
            Debug.LogWarning(
                "Main Thread counter chưa có mẫu trên platform này.");
            return;
        }

        // Profiler marker timing thông thường có đơn vị nanosecond.
        double ms = _mainThread.LastValue / 1000000.0;
        Debug.Log("Last Main Thread marker: " + ms.ToString("F3")
                  + " ms");
    }

    private void OnDisable()
    {
        _mainThread.Dispose();
    }
}
```

Đây là **chỉ số profiler của marker Main Thread**, không phải GPU time hoặc FPS. Các counter có thể không có mẫu trên một số build/nền tảng; **kiểm tra `Valid` và `Count`**. `ProfilerRecorder` là native resource cần `Dispose` khi không dùng. Nếu thu cả GC và memory, cần dùng đúng counter name, category và unit theo tài liệu phiên bản Unity đang dùng; không gán tên marker tùy ý rồi mặc định số 0 là kết quả hợp lệ.

### 9.3. GPU Frame Timing và giới hạn của thống kê

`FrameTimingManager.CaptureFrameTimings()` / `GetLatestTimings` có thể cung cấp `FrameTiming.cpuFrameTime`, `cpuMainThreadFrameTime` và `gpuFrameTime` trên nền tảng **có hỗ trợ**. Tài liệu Unity 6 lưu ý Frame Timing Stats mặc định có trong Development Player; các build khác cần cấu hình tương ứng, và khả năng hỗ trợ phụ thuộc nền tảng/tính năng dynamic resolution. Khi API trả **0 mẫu hoặc 0 GPU time**, phải ghi “không khả dụng”, không gán nó thành GPU chạy tức thời bằng 0 ms.

**Không coi FrameTimingManager là phép đo miễn phí:** việc thu thập timing có thể gây overhead. Dùng cho điều tra có mục đích và đối chiếu Profiler/GPU tools. Với bản Release, ưu tiên capture/telemetry tối thiểu theo quyền riêng tư; không đưa công cụ debug quá nặng vào bản phân phối.

### 9.4. GPU render, overdraw và bộ nhớ

| Công cụ | Khi cần | Điều nên quan sát |
| --- | --- | --- |
| **Frame Debugger** | Số draw calls, pass, shader variant | Shadow passes, transparent passes, Render Objects, material |
| **Rendering Debugger của URP** | Phân tích overdraw hoặc shader/debug mode khi hỗ trợ | Nhiều lớp VFX trong suốt, lighting và culling |
| **GPU profiler/RenderDoc/PIX/Xcode GPU Tools** | GPU bound, texture upload, pipeline stall | Hỗ trợ theo nền tảng/Graphics API |
| **Memory Profiler** | Dung lượng texture/mesh/managed objects và vòng đời asset | Peak sau load, retained objects, cache vs leak |
| **Profiler Timeline** | Spike Instantiate/Physics/Animation/GC | Marker, Wait, Job/Render Thread, Script |

Memory Profiler snapshot tự có chi phí; chụp ở **mốc trước/sau đã thống nhất**, không chụp mỗi frame rồi dùng số liệu đó làm FPS baseline.

## 10. Cold, warm, spawn spike và soak: bốn cách gây tải khác nhau

### 10.1. Cold load và warm load

**Cold load** có thể gồm mở app lần đầu, nạp scene, đọc AssetBundle/Addressables, tạo texture GPU, shader variant compilation và xây object graph. **Warm load** có thể nhanh hơn nhờ OS cache, Unity cache và tài nguyên còn trong RAM/VRAM.

Để test cold load thật:

- Định nghĩa rõ “cold”: khởi động app mới, cache ứng dụng đã xóa hay chỉ scene lần đầu trong session? **Các mức cold không giống nhau**.
- Không gọi tải asset từ warm-up ngay trước khi đo rồi báo kết quả là cold.
- Ghi thời điểm **request load** và **scene sẵn sàng tương tác**; tổng thời gian load gồm nhiều frame, không chỉ một frame dài nhất.
- Nếu có shader variant warm-up theo thiết kế sản phẩm, đo riêng chi phí warm-up và lợi ích sau đó.
- Không tự xóa dữ liệu người chơi thật chỉ để giả lập cold cache; dùng profile/test account riêng.

### 10.2. Burst/spike

Khi đo SpawnBurst, tập trung vào:

- **Bộ nhớ và cấp phát:** prefab có bao nhiêu component, tạo bao nhiêu collider/mesh/material/texture reference?
- **Awake/OnEnable/Start:** script nào đăng ký sự kiện, gọi GetComponent tốn kém hoặc tự Instantiate phụ?
- **CPU/Physics:** spawn nhiều Rigidbody có làm broadphase/contact rebuild?
- **GPU:** tạo nhiều SkinnedMeshRenderer/VFX/light/shadow có tăng render cost ở các frame sau?
- **GC:** script có cấp phát per-frame hoặc rò listener làm số lượng object tăng dần?

**Không đổi `Instantiate` sang `SetActive` và kết luận mọi thứ tối ưu**: pool cần prewarm, cleanup, giới hạn capacity và reset state. So lộ trình đúng của sản phẩm, gồm cả memory overhead của pool.

### 10.3. Soak và nhiệt thiết bị

Một scene giữ 60 FPS ở phút đầu chưa chắc giữ được ở phút thứ 20. Khi đo `soak-20m`:

- Ghi **thời điểm**, pin/power mode và nhiệt/trạng thái throttling nếu OS/profiling tool cung cấp.
- So frame-time phân theo cửa sổ **0–5 phút, 5–10 phút, 10–20 phút**; không chỉ lấy một mean duy nhất.
- Lặp scene transition, inventory open, spawn/despawn và Addressables load/release theo gameplay thật.
- Theo dõi **allocated/reserved memory**, số texture/instance/handle và GC; phân biệt cache hợp lệ với lượng dữ liệu tăng không giới hạn.
- Chạy cùng đường camera và cùng tải trong mỗi cửa sổ nếu muốn so sánh theo thời gian. Một cửa sổ sau tải nặng hơn tự nhiên không chứng minh thermal issue.

**Thiết bị thật là bắt buộc** nếu mục tiêu là chất lượng trên GPU/OS/driver/mobile battery. Simulator có thể hỗ trợ layout và hành vi cơ bản, không thay được phép đo thermal và GPU thực.

## 11. So A/B thế nào để không “tối ưu” nhầm?

### 11.1. Chọn một thay đổi

Thí nghiệm: giả thuyết “giảm **realtime shadow của đèn phụ** sẽ hạ P95 GPU và frame-time tại `steady-crowd` mà không làm giảm độ rõ combat”. Chạy:

1. **Baseline A:** build có đèn phụ tạo shadow.
2. **Candidate B:** cùng commit hoặc commit chỉ sửa chính sách shadow, không đổi số enemy, URP Asset khác hay độ phân giải.
3. Giữ cùng thiết bị, Graphics API, camera path, seed, quality, trạng thái nóng/lạnh và cửa sổ đo.
4. Chạy **3–5 lượt mỗi cấu hình**, xem cả độ dao động giữa lượt chứ không chọn một lượt đẹp nhất.
5. So ảnh/video ở góc camera tương đương. Nếu bóng mất khiến khó phân biệt đòn boss thì cần đánh giá lại, dù GPU có nhanh hơn.

### 11.2. Bảng số liệu ví dụ **giả định**

| Chỉ số | A: baseline | B: candidate | Cách diễn giải |
| --- | ---: | ---: | --- |
| Frame P50 | 13,2 ms | 12,8 ms | Thời gian frame điển hình giảm nhẹ |
| Frame P95 | 18,9 ms | 15,6 ms | Giảm 3,3 ms, ~17,5% |
| Frame P99 | 31,0 ms | 23,4 ms | Đuôi xấu giảm nhưng vẫn trên ngân sách 60 FPS |
| GPU P95 (nếu hỗ trợ) | 17,8 ms | 14,4 ms | Gợi ý giảm GPU pressure |
| Peak memory trong scenario | 780 MiB | 840 MiB | **Tăng 60 MiB**: cần điều tra đánh đổi |
| Cảnh báo nhìn thấy | Bóng rõ | Bóng mờ hơn | Review về gameplay/art |

**Không được kết luận B đạt 60 FPS ổn định ở mọi frame**, vì P99 `23,4 ms > 16,67 ms`. Cũng không thể kết luận tăng memory là do bỏ shadow: có thể baseline/candidate khác asset cache, memory snapshot hoặc điều kiện đo. Cần đo lại những giả thuyết có thể kiểm chứng.

### 11.3. Ghi cả ảnh chụp và build identity

Một bảng kết quả thiếu `buildId` và `deviceId anonymized/group` rất khó kiểm chứng. Có thể lưu bảng kết quả trên hệ thống QA với các trường **Scenario ID, build commit, Unity version, platform/device model, resolution, quality, seed, start/end timestamp, sample count, P50/P95/P99, CPU/GPU if available, peak memory, notes, links to captures**. Không thêm tài khoản thật, vị trí riêng tư, số định danh thiết bị hoặc token.

Nếu B cải thiện trên điện thoại A nhưng tệ trên điện thoại B, cần đánh giá **ma trận thiết bị**; không gộp frame time của hai GPU thành một percentile rồi tuyên bố toàn sản phẩm cải thiện.

## 12. Thực hành: MiniRunner Arena — bộ benchmark tái chạy

**Tình huống:** Game hành động dùng Unity 6 + URP, mục tiêu **60 FPS** trên một điện thoại thử nghiệm. Team thiết kế có 80 enemy ở đợt cuối, 40 hit effects trong một khoảnh khắc, một inventory 200 item và chuyển khu vực bằng Addressables. Hãy xây **một scene chuẩn** và **năm kịch bản**:

| ID | Đầu vào | Cửa sổ đo | Kỳ vọng kiểm tra |
| --- | --- | --- | --- |
| `idle-camera` | Environment only, không NPC | Sau warm-up 5 s, đo 30 s | Chi phí scene/lighting/camera |
| `steady-crowd` | 80 NPC xuất hiện trước warm-up | Đo 30 s | Rendering, AI/Animator/Physics |
| `spawn-burst` | 80 NPC, 10 lần Instantiate mỗi frame | Đo 30 s, bao gồm burst | Chi phí cấp phát và spike |
| `combat-vfx` | 80 NPC + 40 VFX theo mốc thời gian cố định | Đo 30 s | Overdraw, particles, GPU/CPU |
| `cold-transition` | Tải scene/Addressables từ trạng thái cold được định nghĩa | Từ yêu cầu load đến ready | Load latency + peak memory |

**Lưu ý phạm vi code:** Hai script `BenchmarkFrameSampler` và `BenchmarkScenarioDriver` cung cấp **bộ đo frame-time, camera path, steady-crowd và spawn-burst**. `combat-vfx` và `cold-transition` là **kịch bản mở rộng cần nối đúng hệ VFX/Addressables trong project**, không được coi là đã được các script trên tự động triển khai.

### 12.1. Thực hiện

1. Tạo `BenchmarkArena` và hierarchy mục 5, ánh sáng/probe/shadow giống màn chơi thực.
2. Chuẩn bị prefab Enemy thật hoặc dummy có cấu trúc tương đương phần muốn đo. **Đừng dùng prefab chỉ có một Cube** rồi suy chi phí cho NPC có Animator, SkinnedMeshRenderer và AI.
3. Gắn `BenchmarkFrameSampler` và `BenchmarkScenarioDriver`, chọn seed `41023`, số actor `80`, mỗi lô `10`.
4. Chọn `SteadyCrowd` và kiểm tra **đúng 80 actor**, sau đó lưu bảng P50/P95/P99. Chạy `SpawnBurst` riêng, kiểm tra marker ở thời điểm spawn.
5. Dựng một VFX driver riêng sử dụng đúng prefab/particle pool, lập lịch **40 hit effects** với seed và thời điểm cố định; log số lệnh phát thực và giới hạn instance pool.
6. Dựng một adapter ghi timestamp **request load/ready** cho scene/Addressables, thu memory peak và lần load cold/warm tách biệt.
7. Build profile **Development** để kết nối Profiler trên điện thoại và **Release** để xác nhận trải nghiệm không gắn Profiler. Ghi manifest trước khi chạy.
8. Lặp mỗi scenario tối thiểu **3 lượt**, tách mát/nóng hoặc cold/warm. Không gộp các trạng thái khác nhau vào một dòng.
9. Thử một thay đổi tối ưu duy nhất (ví dụ giới hạn additional-light shadows) rồi đo lại cùng đường camera và seed.
10. Ghi cả frame-time percentile, CPU/GPU, memory, lỗi hình ảnh và build identity; quyết định giữ/hoàn tác thay đổi.

### 12.2. Ma trận kiểm thử tối thiểu

| Ca | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| A | Chạy `SteadyCrowd` với 80 actor | Actor đã được tạo trước cửa sổ đo |
| B | Chạy `SpawnBurst` với 80/10 | Có 8 lô spawn trong cửa sổ đo, marker tương ứng |
| C | Chạy lại cùng seed/prefab | Vị trí spawn từ System.Random cùng trình tự trong cùng runtime |
| D | Đổi seed nhưng giữ mọi điều kiện khác | Vị trí spawn có thể đổi, số actor vẫn 80 |
| E | Đổi quality đồng thời đổi số actor | **Không coi** là A/B một biến; tách thành hai thử nghiệm |
| F | Chỉ benchmark trong Editor | Báo số liệu tham khảo, không xác nhận hiệu năng điện thoại |
| G | Player Development + Profiler | Có CPU/marker và GPU nếu platform hỗ trợ |
| H | Player Release cùng nội dung | Xác minh frame pacing và lỗi gameplay khi không gắn Profiler |
| I | Camera path bị đổi khi đo B | Kết quả không tương đương baseline; chạy lại |
| J | Cold load rồi warm reload | Ghi hai phép thử riêng, không gộp thời gian |
| K | SpawnBurst chưa hoàn thành trong 30 s | Cảnh báo workload incomplete, không coi kết quả PASS |
| L | Giới hạn sample nhỏ hơn số frame thực | Báo thiếu dữ liệu/truncated trước khi tính quyết định |
| M | Lặp 20 phút | Kiểm tra memory drift, nhiệt và frame pacing theo từng cửa sổ |
| N | 40 VFX đồng thời trên mobile | Quan sát overdraw và GPU; không chỉ đếm GameObject |
| O | Inventory 200 item | Đo thao tác mở/cuộn/cập nhật UI bằng scenario riêng |
| P | Target platform không cung cấp GPU timing | Báo “Unavailable”; vẫn đo CPU/frame pacing/memory |

### 12.3. Điều kiện bàn giao một bộ benchmark

Một bộ benchmark hữu ích cần có **scene đã đưa vào Build Profile**, các prefab và asset dependencies, scenario IDs và seed, bảng cấu hình build, **đường thao tác thực thi**, log đếm actor/VFX, manifest kết quả và hướng dẫn reset scene/cache. Không chỉ gửi một ảnh chụp Profiler mà không có code/build hoặc điều kiện chạy lại.

## 13. Bài tập số và phân tích kết quả

### Đề bài

1. Game nhắm **60 FPS**. Tính frame budget, đồng thời tính budget cho 30 và 120 FPS. Một frame **25 ms** vượt ngân sách 60 FPS bao nhiêu ms?
2. Với `actorCount=80` và `perFrame=10`, cần bao nhiêu lô spawn? Nếu chạy `SteadyCrowd`, phần Instantiate có được đưa vào P95 đo steady-state không?
3. Một lượt đo khoảng **30 giây ở 60 FPS** có gần bao nhiêu frame? Nếu sampler giới hạn 1.000 mẫu, báo cáo có đại diện cả 30 giây không?
4. Một tập frame time đã sort là `[10, 11, 12, 12, 13, 14, 14, 16, 22, 45] ms`. Tính P50/P95 bằng cách lấy **nearest rank** `ceil(pN)`. Vì sao không dùng 10 frame để công bố P95?
5. Baseline A có `P95=18,9 ms`; candidate B `P95=15,6 ms`. Mức cải thiện theo phần trăm của P95 là bao nhiêu? Nếu B có `P99=23,4 ms`, có được tuyên bố mọi frame đều đạt 60 FPS không?
6. Một lần đo ghi `main thread=11 ms`, `GPU frame time=14 ms`; có đúng là tổng frame time luôn bằng **25 ms** không? Tại sao?
7. `Time.unscaledDeltaTime` cho thấy các frame gần **16,67 ms** trên máy khóa 60 FPS, nhưng CPU Profiler hiển thị nhiều thời gian chờ. Vì sao không được kết luận scripting sử dụng hết 16,67 ms?
8. Một bản tối ưu có P95 giảm nhưng peak memory tăng **60 MiB**. Bạn cần thêm những phép kiểm tra gì trước khi chấp nhận nó cho điện thoại RAM thấp?

### Tự đối chiếu

- **Budget:** 30 FPS ≈ **33,33 ms**, 60 FPS ≈ **16,67 ms**, 120 FPS ≈ **8,33 ms**. Frame 25 ms vượt budget 60 FPS khoảng **8,33 ms**.
- **Spawn:** `80/10 = 8` lô. Ở `SteadyCrowd`, Instantiate nằm **trước** warm-up/capture; kịch bản `SpawnBurst` mới đưa chi phí tạo object vào cửa sổ đo.
- **Số mẫu:** `30 × 60 ≈ 1.800` frame. Giới hạn 1.000 sẽ **truncated**, không được gọi đó là thống kê của toàn bộ cửa sổ 30 giây.
- **Phân vị:** P50 là phần tử thứ 5 → **13 ms**, P95 thứ 10 → **45 ms**. Với 10 frame, một spike có ảnh hưởng rất lớn; cần nhiều frame và lượt lặp.
- **A/B:** `(18,9 - 15,6)/18,9 × 100 ≈ 17,46%` cải thiện P95. **Không**: P99 23,4 ms vẫn cao hơn budget 16,67 ms; ngay cả P99 thấp hơn budget cũng không bảo đảm **mọi** frame đều đạt.
- **Không cộng CPU + GPU:** các công việc có thể chồng lên nhau/pipeline và có giai đoạn chờ; frame budget không phải tổng giản đơn của hai số.
- **VSync/cap:** delta time phản ánh pacing/đợi frame, trong khi CPU scripting chỉ là một phần; phải xem Profiler Timeline và marker wait.
- **Memory trade-off:** kiểm tra peak/resident memory bằng Memory Profiler trên thiết bị, texture/mesh cache, có leak qua scene transition không, mức RAM của nhóm máy mục tiêu và mức đổi chất lượng/độ ổn định FPS.

## 14. Lỗi thường gặp khi dựng benchmark

| Biểu hiện | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Kết quả FPS cao hơn hẳn game thật | Scene thiếu AI/Animator/physics/VFX/shadows/UI | Dùng tải đại diện, xác minh actor và material |
| Kết quả biến động dù cùng scene | Camera/seed/quality/vsync/nhiệt khác nhau | Manifest, camera path và điều kiện thiết bị cố định |
| A tốt hơn B nhưng đổi nhiều thứ | Không kiểm soát biến | Chia nhỏ A/B, mỗi lượt thay một điều kiện |
| Không thấy spike đầu tiên | Warm-up đã tải trước prefab/shader cần đo | Đưa tải vào `SpawnBurst`/`ColdTransition` riêng |
| P95 đẹp nhưng vẫn thỉnh thoảng khựng | P99/max hoặc load hitch còn cao | Xem frame-time timeline, worst spike và frame pacing |
| CPU + GPU ms bị cộng thành tổng | Quên CPU/GPU pipeline chồng nhau | Đọc bottleneck theo Timeline và các marker wait |
| Mọi frame quanh 16,67 ms | VSync/target FPS đang cap, hoặc đúng budget | Đo CPU/GPU riêng, ghi policy frame cap |
| GPU time = 0 ms trên thiết bị | GPU timing unavailable/feature tắt | Ghi unavailable, dùng GPU tool hỗ trợ |
| Test trên Editor rồi suy mobile | Khác GPU/driver/CPU/build code | Player profiling trên thiết bị đích |
| Cold load trông rất nhanh | Asset đã warm cache trong session | Định nghĩa/reset điều kiện cold và đo riêng |
| Scene chạy càng lâu càng chậm | Thermal, memory drift, event leak | So các cửa sổ soak tương đương, kiểm tra profiler |
| Pool có FPS tốt nhưng RAM tăng mạnh | Prewarm/capacity quá lớn hoặc không release | Đo peak/resident memory và vòng đời pool |
| Ghi Debug.Log mỗi frame làm kết quả chậm | Instrumentation thay đổi timing/GC | Lưu samples trong RAM, xuất log sau cửa sổ |
| Không ai chạy lại được benchmark | Thiếu build ID, seed, prefab, camera path | Gửi scene, manifest, bước chạy và số lượng thật |
| Dynamic resolution làm GPU nhanh lên | Render scale giảm khi máy quá tải | Ghi render scale/chất lượng hình và trade-off |

**Checklist trước khi nhận một kết quả:** workload là typical/heavy/spike/soak nào; scene và asset đã đúng; build và thiết bị được ghi; seed và camera path cố định; warm-up/cold được định nghĩa; số mẫu hợp lệ; GPU timing có hỗ trợ; CPU/GPU/memory đều được xem; đã so ít nhất vài lượt; và quyết định tối ưu có xét chất lượng hình ảnh/gameplay.

## 15. Tổng kết và tài liệu Unity chính thức

Thiết kế benchmark có giá trị khi **tình huống đo tái hiện được một phần quan trọng của gameplay** và **số liệu có thể so sánh qua các bản build**:

1. **Từ game thật ra scenario:** typical, heavy, burst, cold transition và long soak có mục đích riêng.
2. **Khóa đầu vào:** camera, số actor, seed, prefab, scene, Build Profile, Quality, Graphics API và điều kiện thiết bị.
3. **Đo đúng chỉ số:** frame time Mean/P50/P95/P99 cho trải nghiệm; CPU/GPU profiler, memory và load latency cho nguyên nhân.
4. **Tách warm-up và capture:** đừng vô tình loại mất chi phí mà kịch bản cần đo.
5. **A/B một biến:** so đủ lượt trên thiết bị đích, kiểm tra cả performance và tính rõ ràng của gameplay.
6. **Bàn giao để tái chạy:** build identity, scenario inputs, báo cáo, marker và bước kiểm thử quan trọng hơn một ảnh FPS chụp đơn lẻ.

### Tài liệu Unity chính thức

- [Unity 6 — Profile on target device](https://docs.unity3d.com/6000.0/Documentation/Manual/profiling-target-device.html)
- [Unity 6 — Build Profiles](https://docs.unity3d.com/6000.0/Documentation/Manual/build-profiles.html)
- [Unity 6 — Profiler overview](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html)
- [Unity 6 — ProfilerRecorder.StartNew](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Unity.Profiling.ProfilerRecorder.StartNew.html)
- [Unity 6 — ProfilerRecorder.Valid](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Unity.Profiling.ProfilerRecorder.Valid.html)
- [Unity 6 — ProfilerRecorder.Dispose](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Unity.Profiling.ProfilerRecorder.Dispose.html)
- [Unity 6 — FrameTimingManager](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/FrameTimingManager.html)
- [Unity 6 — FrameTimingManager.GetLatestTimings](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/FrameTimingManager.GetLatestTimings.html)
- [Unity 6 — FrameTiming fields and units](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/FrameTiming.html)
- [Unity 6 — ProfilerMarker](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Unity.Profiling.ProfilerMarker.html)
