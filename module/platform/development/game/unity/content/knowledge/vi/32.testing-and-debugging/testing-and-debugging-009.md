# Tái hiện lỗi bằng bản dựng và điều kiện thiết bị thực tế trong Unity

## 1. Vì sao “trên máy tôi vẫn chạy” không đủ để đóng lỗi?

Trong Editor, MiniRunner Arena chạy ổn ở 60 FPS. Nhưng sau khi đóng gói lên điện thoại, người chơi báo: **“Từ màn hình Pause quay lại đấu trường, bắn loạt đạn đầu tiên thì game khựng, đôi khi súng hiện màu hồng.”** QA thử trên máy tính không thấy lỗi; một nhân viên khác thử điện thoại khác cũng không tái hiện được. Nếu chỉ sửa ngẫu nhiên các thiết lập shader và tiếp tục build, nhóm có thể mất nhiều ngày mà vẫn không biết **điều kiện nào thực sự gây lỗi**.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của module **GAME_UNITY**: liên kết scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý asset và hiệu năng trên thiết bị đích. Trọng tâm không phải viết thêm một loại unit test, mà là **tái hiện có kiểm soát một lỗi đã xảy ra trong bản dựng thực tế**, thu bằng chứng và kiểm chứng bản sửa.

Sau bài học, bạn có thể:

- Tách các lớp điều kiện ảnh hưởng lỗi: **bản build, phần cứng, hệ điều hành, cấu hình đồ họa, trạng thái ứng dụng, dữ liệu và chuỗi thao tác**.
- Tạo một **reproduction report** đủ chi tiết để đồng đội chạy lại mà không phải đoán.
- Phân biệt **Editor**, **Development Build**, **non-development Release Build**, **Simulator/Emulator** và **thiết bị thật**.
- Thu thập Player log, exception, screenshot/video, profiler capture và mốc thời gian mà **không ghi dữ liệu người dùng nhạy cảm**.
- Dùng C# ghi ngữ cảnh thiết bị và một kịch bản sinh đối tượng theo seed để hỗ trợ điều tra.
- Phân loại lỗi chỉ có trong build: **IL2CPP, managed stripping, Graphics API, shader variants, asset paths, input, lifecycle và memory/thermal**.
- Chạy ma trận regression với cùng điều kiện trước/sau bản sửa và biết khi nào **chưa đủ bằng chứng để đóng bug**.

**Phạm vi:** Ưu tiên **Unity 6**, Unity Test Framework, URP và các bản build Android/iOS/desktop. Tên tùy chọn trong **Build Profiles** có thể khác theo phiên bản Unity và nền tảng; hãy xác minh bằng Editor/build đang dùng. Không xem Unity Remote hoặc Play Mode trên máy tính là thay thế cho bản player chạy trên thiết bị mục tiêu.

## 2. “Tái hiện được” nghĩa là gì?

Một lỗi **tái hiện được** khi có chuỗi điều kiện và thao tác đủ cụ thể để đạt kết quả quan sát được, với tần suất có thể đo. Không bắt buộc lỗi xảy ra 100% lượt mới được điều tra, nhưng phải ghi **bao nhiêu lần thử / bao nhiêu lần xảy ra**.

Ví dụ báo cáo mơ hồ:

> “Game lag lúc đánh boss trên điện thoại, có lúc đạn bị mất.”

Báo cáo có thể dùng để xử lý:

| Trường | Giá trị minh họa của MiniRunner |
| --- | --- |
| **Build ID** | `android-arm64-qa-042`, commit `8f1c2ab` |
| **Editor + package** | Unity 6.x cụ thể; URP package, Addressables/Input System version đã khóa |
| **Build configuration** | Android ARM64, **IL2CPP**, Development Build **Off**, Graphics API **Vulkan**, quality `Medium` |
| **Thiết bị / hệ điều hành** | Điện thoại A, mẫu SoC/GPU, Android version, refresh rate và RAM cần ghi thực tế |
| **Trạng thái bắt đầu** | Khởi động sạch, vào scene `Arena`, chọn save slot QA, quality Medium |
| **Thao tác** | Vào đấu trường → mở Pause → chuyển app sang nền 10 giây → quay lại → Resume → bắn loạt đầu |
| **Mong đợi** | Mỗi phát đạn tạo đạn/feedback đúng luật, không đứng khung hình bất thường |
| **Thực tế** | Khựng rõ khi bắn loạt đầu; đôi khi vũ khí có material hồng trong vài frame |
| **Tần suất** | Ví dụ **7/10 lượt**, không phải “luôn luôn” |
| **Bằng chứng** | Video có hiển thị Build ID, log cùng UTC, capture CPU/GPU Profiler nếu có |

Các mã build, phiên bản và số lần trong bảng **chỉ là dữ liệu tình huống giả định**. Người kiểm thử phải ghi từ **thiết bị và bản build thực**, không sao chép dữ liệu mẫu vào báo cáo production.

### 2.1. Tách Expected, Actual và Impact

- **Expected:** kết quả dựa trên luật gameplay hoặc yêu cầu sản phẩm. Ví dụ: Sau Resume, input bắn tạo đúng một projectile hợp lệ mỗi chu kỳ cooldown.
- **Actual:** điều đã **quan sát hoặc đo**. Ví dụ: Khung hình có GPU time 28 ms, thay vì quanh 12 ms ở cùng kịch bản; video cho thấy material hồng.
- **Impact:** mức ảnh hưởng. Ví dụ: người chơi bỏ lỡ tín hiệu boss tấn công; chỉ glitch trang trí hay mất input gây thất bại.

Không gộp **nguyên nhân giả thuyết** vào **Actual**. “Địa chỉ shader variant không load” là giả thuyết cho tới khi có bằng chứng từ log/Frame Debugger/build configuration.

### 2.2. Dùng tần suất thay cho cảm giác

Nếu lỗi xuất hiện **7 lần trên 10 lượt** thì tỷ lệ quan sát là **70%**, nhưng mẫu nhỏ và điều kiện chưa độc lập có thể làm tỷ lệ thực khác. Sau sửa, chạy 10 lượt đều không gặp lại lỗi **chưa chứng minh** xác suất lỗi bằng 0. Khi lỗi hiếm, tăng lượt thử và thu log tự động giúp cải thiện độ tin cậy hơn việc tuyên bố “đã hết” sau một lần chạy.

## 3. Ma trận điều kiện: sáu lớp dễ bị bỏ sót

| Nhóm điều kiện | Cần ghi/khóa | Lỗi liên quan |
| --- | --- | --- |
| **Bản build** | Build ID, commit, Unity/package version, scenes/build profiles, Scripting Backend, stripping, Development on/off | Shader không có trong build, code bị stripping, sai scene |
| **Thiết bị** | Model/GPU/driver, RAM, CPU, dung lượng trống, màn hình, refresh rate | Crash do memory, GPU-specific artifact |
| **Hệ điều hành** | Android/iOS/Windows/macOS version, permission, chế độ nguồn, background/foreground | Resume mất state, quyền truy cập file |
| **Đồ họa** | URP/renderer asset, Graphics API, Quality level, render scale, MSAA, HDR, texture compression | Material hồng, GPU stutter, vỡ texture |
| **Game state** | Scene, checkpoint, seed, save slot QA, inventory, số Enemy/VFX, lần tải asset | Bug chỉ xảy ra khi load/reload, pooling, race condition |
| **Chuỗi hành động** | Thứ tự thao tác, nhịp chờ, offline/online, xoay màn hình, tắt/mở app | Timing bug, input lặp, callback tới muộn |

**Biến điều khiển** là điều kiện giữ nguyên giữa hai lượt test. Khi thử Graphics API, **không đổi luôn Unity version, URP asset, chất lượng ánh sáng và prefab** nếu muốn xác định API gây khác biệt.

### 3.1. Điều kiện thiết bị khó giả lập trong Editor

- **Thermal throttling:** sau một thời gian chạy, thiết bị tự giảm xung CPU/GPU, khung hình thay đổi. Một bản build vừa mở có thể không biểu hiện vấn đề như sau 20 phút.
- **Battery saver / power mode:** có thể ảnh hưởng tốc độ CPU/GPU và refresh rate.
- **Memory pressure:** hệ điều hành có thể thu hồi tài nguyên, tạm dừng/kết thúc ứng dụng; hành vi khác với đóng cửa sổ Editor.
- **Touch, notch, orientation, focus:** input và `Screen.safeArea` có thể đổi khi app bị gián đoạn.
- **Network:** độ trễ, mất gói, offline và kết nối khôi phục có thể tác động state; đừng thử nhiều thay đổi mạng cùng lúc.
- **Texture/GPU driver:** một shader đúng trên desktop Direct3D không bảo đảm giống trên Vulkan/OpenGL ES/Metal.

**Không dùng Unity Remote làm bằng chứng “đã chạy trên thiết bị”.** Unity Remote chủ yếu giúp thử input và hình ảnh chuyển từ Editor; scene và code gameplay vẫn chạy trên Editor. Muốn đo GPU mobile, lifecycle, IL2CPP và build-only bug, cần **player build cài thực trên thiết bị**.

## 4. Chọn loại bản dựng đúng với câu hỏi điều tra

Trong **Unity 6**, dùng **File → Build Profiles** để chọn nền tảng/profile và cấu hình build. Các tên/menu có thể khác với các dự án Unity cũ dùng **Build Settings**.

| Cấu hình | Phù hợp để kiểm tra | Không nên suy ra |
| --- | --- | --- |
| **Play Mode trong Editor** | Logic nhanh, Debug.Log, breakpoint Editor, tạo test scene | Hiệu năng, shader và lifecycle của thiết bị thật |
| **Development Build** | Log/instrumentation, kết nối Profiler, gỡ lỗi managed nếu bật Script Debugging | Frame time **giống hệt Release** |
| **Development + Script Debugging** | Breakpoint trên player nếu backend/platform hỗ trợ | Không làm thay đổi timing hay memory |
| **Non-development Release Build** | Kết quả gần sản phẩm thực: IL2CPP, stripping, optimization, render | Không phải lúc nào cũng truy cập đầy đủ Profiler/debug symbols |
| **Simulator/Emulator** | Một phần UI/resolution, API/platform behavior | Tốc độ GPU, thermal, driver và mọi camera/sensor như máy thật |
| **Player build trên thiết bị đích** | Hành vi thực của GPU, input, storage, lifecycle, OS | Kết quả trên **mọi** thiết bị khác cùng nền tảng |

### 4.1. Phương pháp hai bản dựng

Với một lỗi **chỉ có trong Release**:

1. Chạy lại trên **Release build đúng bản lỗi**: xác nhận lỗi đang tồn tại và đo tần suất.
2. Tạo **Development Build từ cùng commit và profile tương đương**, chỉ bật khả năng logging/profiling cần thiết.
3. Nếu lỗi biến mất ở Development, **không kết luận đã sửa**: đây có thể là lỗi phụ thuộc compiler optimization, scripting backend, stripping, tốc độ timing hoặc sự thay đổi do instrumentation.
4. Ưu tiên thu crash/native logs, có symbol file và dấu hiệu trạng thái từ Release; nếu có thể, tạo **cấu hình điều tra tối thiểu** ít thay đổi so với Release.
5. Bản sửa cuối phải được xác minh lại bằng **Release mới** cùng điều kiện.

**Development Build và Autoconnect Profiler** có thể làm tăng CPU, RAM, network traffic và thay đổi timing. Không dùng GPU/CPU ms đo trong Development Build để cam kết chính xác ms của Release.

### 4.2. Backend, stripping, platform defines

- **Mono vs IL2CPP:** quá trình compile/AOT/link và chi phí runtime khác nhau; code reflection, serialization, plugin native và generic có thể phát sinh vấn đề riêng.
- **Managed Stripping Level:** có thể loại bỏ kiểu/thành viên chỉ được truy cập qua reflection nếu không được bảo tồn đúng. Kiểm tra `link.xml`/`[Preserve]` theo khuyến nghị chính thức, **không hạ stripping vĩnh viễn chỉ để che nguyên nhân**.
- **Platform defines:** `UNITY_ANDROID`, `UNITY_IOS`, `UNITY_STANDALONE` và `DEVELOPMENT_BUILD` làm các nhánh code khác nhau được biên dịch. Test một platform không thay cho platform khác.
- **Graphics API:** Vulkan/OpenGL ES trên Android hoặc Metal trên iOS có thể biên dịch shader khác nhau; so graphics API chỉ khi pipeline và thiết bị hỗ trợ.
- **Texture compression:** ASTC/ETC2 hoặc format khác tùy thiết bị; kiểm tra import overrides, build target và texture fallback.

Những biến này phải được ghi vào **manifest của bản test**, không chỉ nằm trong trí nhớ của người tạo build.

## 5. Tạo một gói bằng chứng đủ để đồng đội chạy lại

Một bug report phục vụ điều tra nên có **ba lớp bằng chứng**:

1. **Reproduction steps**: bước đủ chính xác để người khác làm theo.
2. **Artifact**: chính bản build (`.apk`/`.aab` qua workflow phù hợp, iOS app/TestFlight, desktop executable), config và save dữ liệu QA cần thiết.
3. **Observability**: log, ảnh/video, crash symbol/capture và mốc thời gian để khoanh vùng code.

Ví dụ cấu trúc minh họa cho một phiên QA:

```text
Repro-2026-12-15-android-arm64-qa-042/
├── report.md                (bước thực hiện, Expected, Actual)
├── build-manifest.txt       (commit, Unity/package, profile và options)
├── reproduction-video.mp4  (video thao tác và lỗi)
├── player-log.txt          (log đã loại bỏ token/dữ liệu cá nhân)
├── frame-capture/          (Frame Debugger/RenderDoc nếu có)
├── profiler-capture.data   (nếu thu được)
└── test-save.json          (save QA không chứa tài khoản thật)
```

**Tên cấu trúc này là ví dụ**, không phải yêu cầu phải ghi các file đó trong quá trình đọc bài. Không đính kèm file chứa tài khoản, khóa API, địa chỉ email, vị trí chính xác, unique device identifier hoặc thông tin người dùng thật. Với bản Release gửi ra ngoài nhóm, áp quy trình quyền truy cập và retention của tổ chức.

### 5.1. Log phải có mốc sự kiện, không chỉ stack trace

Một exception ghi **đã lỗi ở đâu**; marker có thể ghi **chuyện gì xảy ra trước lỗi**. Với tình huống Pause → background → resume → fire, nên log có cấu trúc:

```text
[REPRO] build=qa-042 event=arena_ready scene=Arena
[REPRO] event=pause_opened t=12.4
[REPRO] event=application_pause isPaused=true
[REPRO] event=application_pause isPaused=false
[REPRO] event=pause_closed t=24.1
[REPRO] event=first_fire_after_resume weapon=Blaster
[REPRO] event=projectile_spawned count=1
```

Các dòng trên chỉ là **format minh họa**; không phải log đã thu được từ điện thoại. Timestamp nên đủ để so với video và profiler capture. Khi cần so across devices, ghi cả **UTC** và một thời điểm đơn điệu trong session (ví dụ `Time.realtimeSinceStartup`); không giả định đồng hồ hệ thống giữa các thiết bị khớp tuyệt đối.

## 6. C# ví dụ 1: ghi ngữ cảnh bản build và trạng thái thiết bị

Tạo `BuildReproProbe.cs` trong project Unity. Script có thể gắn lên một GameObject debug trong scene `Repro_Arena`; nó chỉ phát log **khi chạy trong Editor hoặc Development Build**. Các field cho biết thiết bị và cấu hình tại thời điểm xuất hiện vấn đề, không chứa thông tin định danh cá nhân.

```csharp
using System;
using System.Text;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MiniRunner.Debugging
{
    public sealed class BuildReproProbe : MonoBehaviour
    {
        [SerializeField] private bool _snapshotAtStart = true;

        private int _lastWidth;
        private int _lastHeight;
        private ScreenOrientation _lastOrientation;

        private void OnEnable()
        {
            Application.lowMemory += HandleLowMemory;
        }

        private void Start()
        {
            _lastWidth = Screen.width;
            _lastHeight = Screen.height;
            _lastOrientation = Screen.orientation;
            if (_snapshotAtStart)
                Dump("startup");
        }

        [ContextMenu("Log Repro Snapshot")]
        public void DumpNow()
        {
            Dump("manual");
        }

        // Game UI debug cũng có thể gọi phương thức này qua Button.
        public void MarkFirstFireAfterResume()
        {
            Dump("first_fire_after_resume");
        }

        private void Update()
        {
            if (Screen.width != _lastWidth ||
                Screen.height != _lastHeight ||
                Screen.orientation != _lastOrientation)
            {
                _lastWidth = Screen.width;
                _lastHeight = Screen.height;
                _lastOrientation = Screen.orientation;
                Dump("display_changed");
            }
        }

        private void OnApplicationPause(bool paused)
        {
            Dump(paused ? "application_pause" :
                          "application_resume");
        }

        private void OnApplicationFocus(bool focused)
        {
            Dump(focused ? "application_focus" :
                           "application_focus_lost");
        }

        private void HandleLowMemory()
        {
            Dump("low_memory_signal");
        }

        private void Dump(string eventName)
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            var sb = new StringBuilder(600);
            sb.AppendLine("[REPRO] event=" + eventName);
            sb.AppendLine("utc=" + DateTime.UtcNow.ToString("O"));
            sb.AppendLine(
                "elapsed=" + Time.realtimeSinceStartup.ToString("F2"));
            sb.AppendLine("appVersion=" + Application.version);
            sb.AppendLine("unityVersion=" + Application.unityVersion);
            sb.AppendLine("platform=" + Application.platform);
            sb.AppendLine(
                "scene=" + SceneManager.GetActiveScene().name);
            sb.AppendLine("os=" + SystemInfo.operatingSystem);
            sb.AppendLine("deviceModel=" + SystemInfo.deviceModel);
            sb.AppendLine("gpu=" + SystemInfo.graphicsDeviceName);
            sb.AppendLine(
                "graphicsAPI=" + SystemInfo.graphicsDeviceType);
            sb.AppendLine(
                "reportedGraphicsMemoryMiB=" +
                SystemInfo.graphicsMemorySize);
            sb.AppendLine(
                "screen=" + Screen.width + "x" + Screen.height);
            sb.AppendLine("orientation=" + Screen.orientation);
            sb.AppendLine("safeArea=" + Screen.safeArea);
            sb.AppendLine(
                "qualityIndex=" + QualitySettings.GetQualityLevel());
            sb.AppendLine(
                "targetFrameRate=" + Application.targetFrameRate);
            sb.AppendLine("timeScale=" + Time.timeScale);
            Debug.Log(sb.ToString(), this);
#endif
        }

        private void OnDisable()
        {
            Application.lowMemory -= HandleLowMemory;
        }
    }
}
```

**Cách dùng:**

1. Tạo scene chuyên thử lỗi, gắn script vào GameObject `ReproDiagnostics`.
2. Build một **Development Build** Android/desktop; có thể bật kết nối Profiler theo nhu cầu.
3. Vào scene, kiểm tra log `event=startup` với Unity version, GPU, screen và Graphics API.
4. Thực hiện Pause → chuyển app nền → quay lại; đối chiếu `application_pause`, `application_resume` và `application_focus`. Sự kiện focus và pause **không phải lúc nào cùng xuất hiện theo một thứ tự trên mọi OS**, nên phải quan sát thay vì giả định.
5. Gắn một UI Button debug để gọi `MarkFirstFireAfterResume` hoặc gọi từ combat controller ở đúng điểm đầu tiên sau Resume.
6. Khi thay orientation, kiểm tra `display_changed` và `safeArea` để biết UI có dùng dữ liệu mới hay không.

**Giới hạn đo:** `SystemInfo.graphicsMemorySize` là giá trị **do thiết bị/driver báo cáo**, không đo VRAM đang sử dụng; `Application.targetFrameRate` là mục tiêu cấu hình, không phải FPS thực. Để đo bộ nhớ và frametime, dùng Profiler/Memory Profiler.

**Giới hạn build:** mã trong `Dump` nằm sau `#if UNITY_EDITOR || DEVELOPMENT_BUILD` nên bản Release không phát các log này. Muốn theo dõi lỗi hiếm chỉ có trong Release, dùng hệ thống **telemetry/crash reporting được cho phép**, gửi trường dữ liệu tối thiểu, có kiểm soát quyền riêng tư và đảm bảo không thay đổi timing bất hợp lý. Không để `Debug.Log` gọi liên tục mỗi frame trong bản cuối.

## 7. C# ví dụ 2: tái chạy một kịch bản spawn có seed cố định

**Động cơ thử nghiệm:** Sau Resume và lần bắn đầu, một trận chiến có nhiều Enemy sinh ra, tạo VFX và tải asset. Để so bản trước/sau sửa, ta cần một kịch bản **cùng số lượng object và cùng vị trí sinh**. Script này tạo **60 bản sao prefab thử nghiệm**, với 5 bản mỗi frame, dùng `System.Random(seed)` cho tọa độ quanh vị trí gốc.

Tạo `SpawnBurstRepro.cs`:

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;

namespace MiniRunner.Debugging
{
    public sealed class SpawnBurstRepro : MonoBehaviour
    {
        private static readonly ProfilerMarker SpawnMarker =
            new ProfilerMarker("MiniRunner.Repro.SpawnBurst");

        [SerializeField] private GameObject _testPrefab;
        [SerializeField] private Transform _origin;
        [SerializeField] private bool _runOnStart;
        [SerializeField] private int _seed = 20261215;
        [SerializeField, Min(1)] private int _count = 60;
        [SerializeField, Min(1)] private int _perFrame = 5;
        [SerializeField, Min(0.1f)] private float _radius = 6f;

        private readonly List<GameObject> _created =
            new List<GameObject>();
        private Coroutine _routine;

        private void Start()
        {
            if (_runOnStart)
                RunCase();
        }

        [ContextMenu("Run Spawn Repro")]
        public void RunCase()
        {
            if (!isActiveAndEnabled ||
                _testPrefab == null || _origin == null)
            {
                Debug.LogWarning(
                    "Cần prefab, origin và component active.", this);
                return;
            }

            ClearPrevious();
            _routine = StartCoroutine(SpawnCase());
        }

        private IEnumerator SpawnCase()
        {
            var random = new System.Random(_seed);
            float startTime = Time.realtimeSinceStartup;

            Debug.Log(
                $"[REPRO] spawn_start seed={_seed} " +
                $"count={_count} perFrame={_perFrame}", this);

            for (int i = 0; i < _count; i++)
            {
                float angle = (float)random.NextDouble() *
                              Mathf.PI * 2f;
                float distance = _radius *
                                 Mathf.Sqrt((float)random.NextDouble());

                Vector3 offset = new Vector3(
                    Mathf.Cos(angle) * distance,
                    0f,
                    Mathf.Sin(angle) * distance);

                GameObject instance;
                using (SpawnMarker.Auto())
                {
                    instance = Instantiate(
                        _testPrefab,
                        _origin.position + offset,
                        Quaternion.identity,
                        transform);
                }
                _created.Add(instance);

                if ((i + 1) % _perFrame == 0)
                    yield return null;
            }

            Debug.Log(
                "[REPRO] spawn_finished objects=" +
                _created.Count + " elapsed=" +
                (Time.realtimeSinceStartup - startTime).ToString("F3"),
                this);
            _routine = null;
        }

        private void ClearPrevious()
        {
            if (_routine != null)
            {
                StopCoroutine(_routine);
                _routine = null;
            }

            foreach (GameObject instance in _created)
            {
                if (instance != null)
                    Destroy(instance);
            }
            _created.Clear();
        }

        private void OnDisable()
        {
            ClearPrevious();
        }
    }
}
```

**Cách vận hành:**

1. Dùng prefab **Enemy Dummy/Projectile Dummy của scene QA**, không dùng trực tiếp hệ spawn production chưa kiểm soát.
2. Gán `_origin`, `_testPrefab`, chọn `seed=20261215`, `count=60`, `perFrame=5`.
3. Kích hoạt bằng nút debug ngay sau Resume hoặc bật `_runOnStart` để so kịch bản lúc mở scene.
4. Mở Profiler, tìm marker `MiniRunner.Repro.SpawnBurst` trong CPU Timeline/Hierarchy khi profiling được hỗ trợ.
5. Chạy cùng seed, count, prefab và kịch bản trên **bản trước và sau sửa**; so thời gian cấp phát object, GPU frame time và material/asset load.

**Lưu ý:** 60 object sinh theo lô **5 mỗi frame** cần khoảng **12 frame tạo theo coroutine**, không đồng nghĩa tổng thời gian đúng 12/60 giây nếu máy chậm hoặc có frame kéo dài. `Destroy` ở Play Mode có hiệu lực theo vòng đời Unity (không nhất thiết biến mất tức thì trong cùng câu lệnh), nên **không bắt đầu một phép đo mới ngay lúc vừa gọi cleanup** nếu yêu cầu trạng thái tuyệt đối sạch; có thể chờ một frame hoặc reload scene QA.

### 7.1. Seed chỉ khóa phần có thể kiểm soát

`System.Random(_seed)` cho một chuỗi tọa độ tái lập khi **đường code, thứ tự gọi và thuật toán giống nhau**. Nó **không** làm Physics/Animator/GPU/mạng hoàn toàn deterministic:

- Các collision phụ thuộc **FixedUpdate**, timestep, trạng thái ban đầu và cơ chế physics.
- Callback load asset bất đồng bộ có thể hoàn tất theo thứ tự khác khi CPU/IO khác nhau.
- Floating-point, backend và GPU có thể cho khác biệt nhỏ giữa máy.
- Code khác dùng `UnityEngine.Random` hoặc tạo vị trí theo `Time.time` sẽ không được khóa bằng seed của script.

Khi bug phụ thuộc nhiều yếu tố, ghi thêm **thời điểm bấm nút**, save/checkpoint, thứ tự load scene, trạng thái network và danh sách asset đã load. **Deterministic input** chỉ là một mảnh của kịch bản tái hiện.

## 8. Thu log và Profiler từ player thật

### 8.1. Android

Trên Android, một cách quan sát log là **Android Logcat** (package Unity Android Logcat hoặc `adb logcat`). Với thiết bị đã bật USB debugging và được cho phép kết nối:

```bash
adb devices
adb logcat -v threadtime -s Unity
```

`adb logcat` có thể lọc khác tùy tag và kiểu lỗi; **native crash** thường xuất hiện với tag khác `Unity`, nên khi điều tra crash phải thu log rộng hơn quanh timestamp. Trước khi chia sẻ log, loại bỏ ID tài khoản, auth token và dữ liệu nhạy cảm.

**Nguyên tắc:** Nếu lỗi chỉ xuất hiện khi dùng dữ liệu mobile thực, đừng mặc định một thiết bị nối USB và Autoconnect Profiler sẽ có timing giống người chơi. Sau khi chẩn đoán, kiểm tra lại bằng Release **không nối USB Profiler**.

### 8.2. iOS và desktop

- **iOS:** dùng **Xcode → Devices and Simulators** và hệ thống console/crash logs của thiết bị, theo phiên bản Xcode. Cần build/sign đúng profile và giữ **dSYM/symbol files** phù hợp cho native stack trace.
- **Windows/macOS/Linux:** lấy **Player.log** tại vị trí do Unity quy định cho nền tảng và phiên bản; không dựa vào Console của Editor để kết luận log player.
- **Android IL2CPP:** nếu có native crash, giữ **symbol files** khớp **đúng build** để symbolicate. Một symbol file từ commit khác có thể cho stack sai.

**Stack trace có ích khi có context.** Một `NullReferenceException` ở frame thứ 2 sau Resume không đủ giải thích nếu thiếu log scene load, object lifetime, build options và game state.

### 8.3. Khi nào dùng công cụ nào?

| Công cụ | Câu hỏi trả lời | Cạm bẫy |
| --- | --- | --- |
| **Player.log / Logcat / Xcode device logs** | Exception, thứ tự sự kiện, plugin error/crash | Log quá nhiều làm nhiễu timing và có thể lộ dữ liệu |
| **Unity Profiler (CPU/GPU)** | Spike nằm ở scripting, rendering, physics, asset loading hay GC? | Development/profiler connection tự thêm overhead |
| **Frame Debugger / Rendering Debugger** | Shader/material/pass nào được render, có bị loại hoặc dùng shader fallback? | Editor capture không phải luôn phản ánh driver thực trên máy |
| **Memory Profiler** | Tài nguyên nào còn giữ, allocation và native/managed memory | Snapshot có chi phí lớn; không coi nó là bộ nhớ GPU tức thời |
| **RenderDoc / platform GPU debugger** | Lệnh GPU, texture/shader và pipeline trên nền tảng hỗ trợ | Hỗ trợ khác nhau theo GPU/API; capture có thể làm lệch timing |
| **Unity Test Framework** | Regression EditMode/PlayMode tự động | Một test chạy trong Editor chưa chứng minh bug device-only đã hết |

Trong Unity Profiler, với một lỗi “khựng một frame”, kiểm tra **frame time thay vì chỉ FPS trung bình**. Marker từ `ProfilerMarker` cho biết đoạn code thực hiện spawn, nhưng spike có thể đến từ shader compilation, upload texture, GC hoặc driver ở frame khác. Đối chiếu Timeline với frame marker, log và video.

## 9. Phân loại lỗi chỉ có trong build

### 9.1. Material hồng hoặc khác hình khi chạy trên GPU đích

Chuỗi kiểm tra:

1. Ghi **Render Pipeline Asset**, URP Renderer, quality level và **Graphics API** của bản lỗi.
2. Xác định material/shader/variant thật đang dùng trong scene hoặc prefab; kiểm tra asset có được đóng vào build không.
3. Với **shader variant stripping**, một variant chỉ được kích hoạt bằng keyword hoặc code runtime có thể không nằm trong build theo workflow dự án; cần cấu hình collection/preload, shader stripping hoặc asset references theo tài liệu pipeline.
4. Kiểm tra shader compilation/error trong player log, không chỉ điều chỉnh `Material.color.a`.
5. Thử **một thay đổi duy nhất**: ví dụ Vulkan ↔ OpenGL ES 3 trên Android nếu thiết bị hỗ trợ, giữ nguyên asset/quality, để xác định nhóm API.

**Không kết luận “do Vulkan” chỉ vì chuyển API thì hết lỗi** nếu bản build mới đồng thời thay package, shader settings hoặc scene asset. Ghi manifest và build hash giúp biết khác biệt thật.

### 9.2. Lỗi chỉ có với IL2CPP hoặc managed stripping

Các biểu hiện gồm code reflection/serialization không tìm thấy type, callback native plugin khác, exception stack thiếu symbol và AOT/generic issues. Cần:

- Kiểm tra **Scripting Backend** và Managed Stripping Level trong Player Settings/Build Profile.
- Đọc stack có **managed/native symbols** phù hợp; test liên quan bằng cách giữ backend/stripping cố định khi sửa.
- Nếu nguyên nhân là stripped members được dùng qua reflection, khai báo `[Preserve]` hoặc `link.xml` có phạm vi chính xác; không tắt mọi stripping vĩnh viễn nếu không cần.
- Xác minh trên bản **Release IL2CPP** vì Development Build có thể ảnh hưởng tối ưu, symbol và timing.

### 9.3. Asset mất hoặc đường dẫn sai

- Đường dẫn `Assets/...` dùng trong Editor không phải lúc nào tồn tại như file thường trong player; cần dùng **Resources/Addressables/AssetBundles/StreamingAssets** đúng mục đích.
- Tên scene trong **Build Profiles scene list**, Addressables catalog và GUID/asset references phải phù hợp bản build.
- Kiểm tra case sensitivity trên một số nền tảng: file path khác chữ hoa/thường có thể “chạy ở máy này, lỗi ở máy kia”.
- Với Addressables, xác minh catalog/build content, lifetime của handle, kết nối mạng và **release đúng owner**; một scene reload có thể dùng lại reference đã release.
- Khi chạy sau Resume, request tải asset trước đó có thể hoàn tất muộn; dùng generation token/đối chiếu scope trước khi cập nhật GameObject mới.

### 9.4. Input và ứng dụng nền

- `OnApplicationPause` và `OnApplicationFocus` chịu ảnh hưởng OS và loại input; ghi log cả hai.
- `Time.timeScale = 0` không tự chặn UI action/input callbacks hoặc hoạt động network.
- Khi đưa app xuống nền, audio, camera hoặc network connection có thể cần refresh tùy platform.
- Không gọi `Awake/Start` là “chắc chắn chạy lại khi Resume”: đó là callback vòng đời GameObject, không phải callback Resume.
- Khi quay lại, đối chiếu event subscription: một controller đăng ký input mỗi lần OnEnable nhưng quên unsubscribe có thể tạo **hai lần bắn cho một lần bấm**.

### 9.5. Lỗi phụ thuộc tải và nhiệt

Nếu lỗi xuất hiện sau **15 phút** nhưng không xuất hiện khi mới mở game:

- Ghi CPU/GPU time **cả trước và sau** khi máy nóng; không chỉ đo 1 phút đầu.
- Kiểm tra battery saver, refresh rate, targetFrameRate, vSync, dynamic resolution và thermal throttling.
- Kiểm tra bộ nhớ sau nhiều vòng chuyển scene, spawn/despawn và Addressables load/release: số reference còn sống, texture memory, GC spikes.
- Để phân biệt leak với normal cache warm-up, quan sát trạng thái memory sau nhiều chu kỳ **tương đương** và thời gian đủ dài.

## 10. Điều tra có kiểm soát: thay một biến mỗi lượt

### 10.1. Cây quyết định ngắn

```text
Lỗi xảy ra trong Editor?
├── Có → dựng case nhỏ + EditMode/PlayMode test, rồi xác minh build.
└── Không
    └── Có trong Development Build?
        ├── Có → thu log/profiler trên thiết bị đích.
        └── Không → có trong Release?
            ├── Có → giữ Release làm baseline,
            │       so stripping/backend/graphics/asset path,
            │       thu crash symbols/telemetry tối thiểu.
            └── Không → kiểm tra cách tái hiện, data,
                       thời điểm và thiết bị có thật sự giống?
```

Đây là sơ đồ định hướng chứ không phải chẩn đoán tuyệt đối. Một lỗi race condition có thể xuất hiện thất thường ở **mọi cấu hình**, nhưng instrumentation làm thời gian chạy khác đủ để tạm “biến mất”.

### 10.2. Ma trận A/B minh họa

Giả sử cùng `qa-042` trên điện thoại A, màn hình 1080×2400, scene Arena, quality Medium, 60 Enemy, thao tác Resume rồi Fire:

| Lượt | Development | Graphics API | Trạng thái ban đầu | Kết quả / 10 lần |
| --- | --- | --- | --- | ---: |
| A | Off | Vulkan | Khởi động sạch | 7 lần lỗi |
| B | On | Vulkan | Khởi động sạch | 2 lần lỗi |
| C | Off | OpenGL ES 3 | Khởi động sạch | 0 lần lỗi |
| D | Off | Vulkan | Không đưa app nền, bắn luôn | 0 lần lỗi |

**Số liệu giả định**. B khác A bởi instrumentation, C khác A bởi Graphics API, D khác A bởi bước background/resume. Bảng gợi ý **hai nhánh nghi vấn** (API và lifecycle), **không chứng minh** nguyên nhân là Vulkan hoặc Resume. Cần thêm log/material state, perf capture, thử lặp qua nhiều lần và đổi từng biến độc lập.

### 10.3. Nếu lỗi biến mất khi bật log

Không “fix” bằng việc giữ `Debug.Log` trong vòng loop. Đây có thể là **Heisenbug**: thao tác quan sát thay đổi timing, memory hoặc thread scheduling. Thay bằng:

- Marker nhẹ ở vài mốc quan trọng thay vì in mỗi frame.
- Ring buffer hoặc bộ đếm trong bộ nhớ có giới hạn; xuất dữ liệu khi phát hiện tình huống đáng chú ý.
- Kịch bản có seed, kiểm soát thứ tự hành động và trạng thái ban đầu.
- Test Release với chỉ thay đổi nhỏ nhất có thể và A/B đối chiếu đủ lần.

Đối với lỗi liên quan thread, không tự truy cập `Transform`, `Renderer` hoặc API Unity từ background thread chỉ để ghi log. Nếu dùng callback log nhận từ nhiều thread, lưu dữ liệu thread-safe rồi xử lý Unity Object trên main thread theo đúng contract.

## 11. Bài thực hành: tái hiện bug Resume → Fire trên thiết bị đích

**Tình huống MiniRunner:** Một đấu trường 3D dùng URP, màn hình HUD và player có vũ khí. Sau khi game đưa xuống nền rồi mở lại, khi bắn lần đầu có thể xuất hiện spike GPU, đồng thời đôi lúc material hiệu ứng hiển thị hồng. Mục tiêu **60 FPS**; GPU frame budget lý thuyết `1000/60 ≈ 16,67 ms`. Chưa biết nguyên nhân. Đây là **đề bài giả định**, không tuyên bố đã đo lỗi thực tế.

### 11.1. Chuẩn bị điều kiện

1. **Đóng băng mã nguồn** tại một commit, ghi Unity/URP/Input System/Addressables versions và scene list trong Build Profile.
2. Tạo một **Android Release baseline** và một **Android Development Build** từ cùng mã nguồn, cùng IL2CPP/ARM64, cùng URP Quality và Graphics API. Chỉ bật tùy chọn debugging thiết yếu ở bản Development.
3. Trên thiết bị thật, ghi model GPU, OS version, màn hình, orientation, nguồn điện/battery saver và thời lượng chơi trước khi thử.
4. Dùng một **save slot QA** và một scene cố định; tắt network nếu bug không cần network hoặc dùng server test có trạng thái xác định.
5. Gắn `BuildReproProbe` trong Development Build; gắn `SpawnBurstRepro` với prefab dummy, seed cố định và nút RunCase.
6. Chuẩn bị nơi thu log Android Logcat, video thao tác và Profiler khi cần. Ghi **Build ID** trong giao diện debug của bản QA để tránh nhầm phiên bản.

### 11.2. Trình tự tái hiện từng lượt

1. Cài build cần thử và **xóa hoặc giữ app data theo đúng kịch bản** (ghi rõ đã làm thao tác nào).
2. Khởi động lạnh, vào `Arena`, đứng vị trí checkpoint cố định và chờ asset tải xong.
3. Mở Pause, chuyển ứng dụng xuống nền **10 giây**, quay lại và Resume.
4. Bấm nút debug chạy `SpawnBurstRepro` (nếu muốn stress), sau đó bắn loạt đạn đầu tiên.
5. Ghi marker `first_fire_after_resume`, quan sát material và đo frame spike.
6. Chụp video/log/capture; ghi **PASS/FAIL và điều kiện xảy ra**. Không chỉ ghi “không lỗi” khi chưa thực hiện đầy đủ steps.
7. Đóng/mở lại đúng quy trình cho **10 lượt** và ghi tần suất.
8. Thử biến thể **không đưa app nền** và biến thể **không chạy spawn burst**, mỗi biến thể là **một nhóm test riêng**.

### 11.3. Ma trận kiểm thử và regression

| Ca | Điều kiện | Mục tiêu kiểm tra |
| --- | --- | --- |
| A | Editor Play Mode, scene Arena | Có lỗi logic cơ bản ngay tại Editor không? |
| B | Development Build trên điện thoại A | Thu context, exception và CPU/GPU profiler |
| C | Release Build cùng commit, thiết bị A | Lỗi sản phẩm có còn xuất hiện không? |
| D | Release, không background/resume | Bước lifecycle có liên quan không? |
| E | Release, có resume nhưng không burst | Spawn/load ảnh hưởng đến lỗi không? |
| F | Release, Vulkan (nếu hỗ trợ) | Baseline graphics API |
| G | Release, OpenGL ES 3 (nếu hỗ trợ) | Thử khác biệt API **một biến** |
| H | Release, quality Low vs Medium | Ảnh hưởng URP/shader variant/asset config |
| I | Phát liên tục 15–20 phút | Thermal, memory và progressive slowdown |
| J | Thiết bị B cùng OS nhưng GPU khác | Lỗi phụ thuộc GPU/driver không? |
| K | Xoay orientation / thay safe area | Vấn đề UI/input hay render target? |
| L | Mất mạng/tắt Wi-Fi đúng lúc resume | Xử lý async/Addressables/network nếu game cần |
| M | Load/unload Arena lặp 10 lần | Leak material, Addressables handle hoặc input listeners |
| N | Cài **Release đã sửa** trên điện thoại A | So cùng steps và đo tần suất sau fix |
| O | **Release đã sửa** trên thiết bị B | Regression không làm hỏng platform khác |

### 11.4. Bảng ghi kết quả cho từng lượt

| Run ID | Build ID | Device | Scene/save | Resume? | Burst seed/count | GPU P95 hoặc spike | Kết quả |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | qa-042 | A | Arena/qa1 | Có | 20261215/60 | 28 ms spike | FAIL: flash hồng |
| R02 | qa-042 | A | Arena/qa1 | Có | 20261215/60 | 22 ms spike | FAIL: khựng |
| R03 | qa-042 | A | Arena/qa1 | Không | 20261215/60 | 13 ms | PASS |

Các con số chỉ để **minh họa cách ghi báo cáo**. Không gọi một frame spike 28 ms là GPU P95: **spike lớn nhất** và **phân vị P95 của nhiều frame** là hai chỉ số khác nhau. Khi làm thật, ghi rõ công cụ đo, cửa sổ thời gian và thống kê đã dùng.

## 12. Bài tập tính toán và tự đối chiếu

### Đề bài

1. Nhóm QA chạy case Release 10 lần, xảy ra lỗi **7 lần**. Tính tỷ lệ quan sát. Một bản sửa chạy 10 lần không lỗi có bảo đảm chắc chắn đã hết lỗi không?
2. Mục tiêu 60 FPS. Baseline GPU frame time **12,5 ms**, sau Resume có frame GPU **28 ms**. Mỗi frame vượt ngân sách 16,67 ms bao nhiêu ms? Vì sao FPS trung bình của cả phút có thể không phản ánh điều người chơi cảm nhận?
3. Script `SpawnBurstRepro` có `count=60`, `perFrame=5`. Có bao nhiêu nhóm spawn, mỗi nhóm bao nhiêu object? Nếu chạy cùng seed trên hai máy thì có bảo đảm collision xảy ra y hệt không?
4. Trong A/B, một bản là **Release + Vulkan + IL2CPP**, bản khác là **Development + OpenGL ES 3 + Mono**. Nếu lỗi biến mất ở bản thứ hai, có thể kết luận nguyên nhân do Vulkan không? Hãy nêu cách tách biến.
5. Bug được báo chỉ sau khi thoát khỏi app 10 giây. Bạn sẽ thêm những marker nào, và vì sao không dùng `Start()` làm marker Resume?
6. Nếu không có máy thật, giả lập trên Android Emulator được những gì và **không được tuyên bố điều gì** về hiệu năng/shader mobile?
7. Sau fix có 0/20 lượt lỗi trên điện thoại A nhưng 4/20 lượt lỗi trên điện thoại B. Có nên đóng bug toàn bộ không? Cần làm gì tiếp?

### Tự đối chiếu

- **7/10 = 70%** tỷ lệ quan sát. **0/10** chưa chứng minh xác suất lỗi bằng 0, đặc biệt với race condition hoặc nhiệt.
- Ngân sách `1000/60 ≈ 16,67 ms`; frame `28 ms` vượt khoảng **11,33 ms**. Baseline `12,5 ms` còn headroom khoảng **4,17 ms**. Spike một frame có thể gây cảm nhận “khựng” dù FPS trung bình còn cao.
- Có `60/5 = 12` nhóm, mỗi nhóm 5 instance; số frame thực phụ thuộc coroutine/frame pacing. **Seed chỉ tái tạo các tọa độ chọn bằng System.Random**, không khóa toàn bộ physics/callback bất đồng bộ.
- **Không kết luận do Vulkan** vì đồng thời đổi Development, backend và Graphics API. Cần so các bản **Release + IL2CPP** chỉ khác API, hoặc các nhóm A/B cô lập từng biến với đủ lượt thử.
- Nên ghi **pause_opened, application_pause true/false, focus lost/gain, pause_closed, first_fire_after_resume, spawn_start/finish**. `Start` chạy khi component bắt đầu, không tự chạy lại sau Resume trên một object còn sống.
- Emulator có thể thử bố cục/luồng UI và một số API; **không đại diện** GPU driver, thermal, frame time và mọi cảm biến của điện thoại thật.
- **Chưa đóng bug toàn bộ**. Ghi rõ kết quả A/B và tiếp tục điều tra GPU/OS/driver trên B hoặc tách thành lỗi platform-specific có owner và tiêu chí xác nhận riêng.

## 13. Lỗi thường gặp khi tái hiện và cách phòng tránh

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| QA không tái hiện được lỗi của người chơi | Khác build, save, thiết bị, thứ tự thao tác | Khóa Build ID/manifest và kịch bản tái hiện |
| Editor luôn ổn, Release lỗi | Backend, stripping, shader, asset path, timing | Dựng Release baseline, so Development một biến mỗi lần |
| Development hết lỗi | Profiler/logging thay đổi timing | Tiếp tục điều tra Release, instrumentation tối thiểu |
| Material hồng trên một GPU | Shader variant/API/driver/pipeline | Kiểm tra log, shader asset/build variants, graphics API |
| Crash không giải được tên hàm | Thiếu symbol file phù hợp | Giữ symbol/dSYM khớp build và version |
| UI xoay màn hình bị lệch | Safe area/orientation thay đổi, layout không cập nhật | Log kích thước/safeArea và test on-device |
| Bấm một lần bắn hai đạn sau Resume | Listener Input Action đăng ký lặp | Đối xứng subscribe/unsubscribe, log thời điểm |
| Ảnh asset bị cũ sau scene reload | Async callback về muộn/handle ownership | Scope token, generation check và release đúng |
| Spike chỉ xuất hiện lần đầu | Shader warm-up, asset load/IO, instantiation | So cold/warm start, capture asset and GPU timings |
| Test vài phút đầu tốt nhưng chơi lâu lag | Thermal hoặc leak sau chu kỳ | Test kéo dài, giám sát memory/thermal/frame time |
| Profiler cho fps khác Release | Development/Autoconnect/USB tăng chi phí | Đo riêng profiling vs Release, không trộn kết quả |
| “Lỗi 0/5 lần” bị coi là đã hết | Mẫu quá ít, điều kiện không giống baseline | Regression đúng device/build/steps và đủ số lượt |
| Log vô tình chứa dữ liệu người dùng | In toàn bộ request/save/token | Redact và chỉ thu fields tối thiểu |
| Test PlayMode pass nhưng device crash | Test chạy trên Editor, khác platform/driver | Thêm player build/on-device regression |
| Chỉ đo FPS trung bình | Spike/frame pacing bị che | Đo frame time timeline và phân vị kèm worst spike |

**Checklist trước khi đóng bug:** xác nhận bản lỗi vẫn tái hiện; có bằng chứng của nguyên nhân hoặc thay đổi giải quyết được; bản sửa kiểm tra trên **cùng build profile, cùng thiết bị/điều kiện**, đủ lượt thử; có kiểm thử thêm thiết bị/profile liên quan; không làm hỏng save/input/performance khác; toàn bộ tài liệu và captures được lưu đúng quyền truy cập.

## 14. Tổng kết và tài liệu Unity chính thức

Tái hiện lỗi đáng tin cậy không bắt đầu bằng việc đoán đoạn code hỏng, mà bằng **bản dựng cụ thể, điều kiện cụ thể và bằng chứng có thể kiểm chứng**:

1. **Đóng băng build:** ghi commit, Unity/package versions, Build Profile, backend, stripping, Graphics API, Quality và Build ID.
2. **Chạy trên thiết bị đích:** đừng lấy Editor hoặc Emulator thay cho môi trường GPU/OS/input/lifecycle thật.
3. **Ghi kịch bản và tần suất:** Expected/Actual, số lượt tái hiện, scene/save, nhịp thao tác và mốc thời gian.
4. **Thu bằng chứng có chọn lọc:** log, Profiler, Frame Debugger, crash symbols, screenshot/video; bảo vệ dữ liệu cá nhân.
5. **Thay một biến mỗi lần:** Development/Release, Graphics API, stripping, resume, asset load; seed chỉ khóa phần ngẫu nhiên có kiểm soát.
6. **Xác minh bản sửa trong Release:** cùng điều kiện với bản lỗi, đo cả đúng gameplay lẫn CPU/GPU/memory, rồi chạy regression các cấu hình liên quan.

### Tài liệu Unity chính thức

- [Unity 6 — Build Profiles](https://docs.unity3d.com/6000.0/Documentation/Manual/build-profiles.html)
- [Unity 6 — Unity Profiler overview](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html)
- [Unity 6 — Log files](https://docs.unity3d.com/6000.0/Documentation/Manual/log-files.html)
- [Unity 6 — ProfilerMarker API](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Unity.Profiling.ProfilerMarker.html)
- [Unity 6 — Application.lowMemory](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-lowMemory.html)
- [Unity 6 — OnApplicationPause](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnApplicationPause.html)
- [Unity 6 — SystemInfo](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/SystemInfo.html)
- [Unity 6 — Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/index.html)
- [Unity — Android Logcat package](https://docs.unity3d.com/Packages/com.unity.mobile.android-logcat@1.4/manual/index.html)
- [Unity 6 — Managed code stripping](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping.html)
