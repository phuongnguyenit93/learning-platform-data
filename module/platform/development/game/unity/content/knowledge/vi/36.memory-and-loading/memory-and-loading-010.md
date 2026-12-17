# Xử lý tình huống thiếu bộ nhớ và khác biệt giữa Editor với thiết bị trong Unity

Một game Unity chạy nhiều giờ trong **Editor trên PC** nhưng bị thoát đột ngột khi người chơi **chuyển từ Scene A sang Scene B trên điện thoại**. Không có exception C# rõ ràng; đôi khi chỉ có thông báo hệ điều hành đã kết thúc ứng dụng vì bộ nhớ. Điều này không nhất thiết là “rò managed heap”. Trong lúc tải Scene mới, **texture, mesh, audio, render target, bộ đệm giải nén, asset handles và Scene cũ** có thể đồng thời tồn tại; mức dùng bộ nhớ tại **đỉnh chuyển cảnh** cao hơn nhiều so với khi game đã ổn định.

Bài thuộc chương **Bộ nhớ và tải** của **GAME_UNITY**: phát triển và phát hành trò chơi với Scene, GameObject/prefab, C#/MonoBehaviour, hình ảnh, âm thanh, quản lý tài nguyên và kiểm thử hiệu năng trên thiết bị đích. Ta tập trung vào **phân loại bộ nhớ, khác biệt Editor–Player, chẩn đoán thiếu bộ nhớ, xử lý cảnh báo memory pressure và tổ chức tải/giải phóng**. Các ví dụ dành cho Unity C# thông dụng, với lưu ý riêng cho Android, iOS, Addressables và Unity Render Pipelines.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **managed heap**, **native Unity memory**, **GPU/graphics resources** và **bộ nhớ của tiến trình do OS thống kê**.
2. Giải thích vì sao **Editor có thể chạy ổn** nhưng Android/iOS bị thiếu bộ nhớ dù cùng nội dung.
3. Đọc **Unity Profiler**, **Memory Profiler snapshots** và công cụ Android/iOS đúng phạm vi, tránh coi một chỉ số là toàn bộ RAM.
4. Phân tích **peak memory lúc tải Scene/additive Scene/Addressables** và quyền sở hữu reference/handle.
5. Thiết kế phản ứng an toàn với `Application.lowMemory`: ngừng tải nội dung không thiết yếu, trim cache và giải phóng những asset thật sự không còn được dùng.
6. Phân biệt `Resources.UnloadUnusedAssets`, `Addressables.Release`, `ObjectPool.Clear`, `GC.Collect` và **scene unload**.
7. Tính dung lượng texture thô và mipmaps bằng C#, kiểm thử EditMode.
8. Lập **ma trận nghiệm thu Player build** cho cold start, chuyển Scene, chơi dài, background/foreground và memory pressure.

## 2. Bốn khái niệm bộ nhớ thường bị đánh đồng

| Loại | Chứa gì | Dấu hiệu cần quan sát |
| --- | --- | --- |
| **Managed memory / C# heap** | Object C#, mảng, string, list, dữ liệu do Mono/IL2CPP managed runtime cấp phát. | GC Used/Reserved, GC Alloc, managed object retention. |
| **Native/Unity allocations** | GameObject/Component engine-side, mesh/native buffers, texture objects, hệ quản lý nội bộ. | Unity Memory Profiler: Native Objects/Allocations và native allocator stats. |
| **GPU / graphics memory** | Texture GPU, render targets, depth/stencil, shader buffers và dữ liệu driver. | Graphics/Memory Profiler, công cụ GPU/platform; mức độ quan sát tùy API và target. |
| **OS/process footprint** | RAM resident/committed/PSS và những thành phần khác thuộc tiến trình. | Android Studio/`dumpsys meminfo`, Xcode Instruments/Memory Gauge, OS termination logs. |

**Một asset có thể góp chi phí ở nhiều nơi.** Ví dụ một texture có dữ liệu tải/giải nén ở CPU memory và bản được upload sang GPU; `Read/Write Enabled` hoặc kiểu import ảnh hưởng phần nào được giữ lại. Không kết luận “texture 16 MiB thì process chỉ tăng đúng 16 MiB”, cũng không luôn cộng CPU+GPU thành con số chính xác mà thiếu dữ liệu platform.

### 2.1. Các chỉ số không cộng trực tiếp vào nhau

`Profiler.GetTotalAllocatedMemoryLong()` là chỉ số liên quan tới **bộ cấp phát nội bộ của Unity**, không phải bộ đếm tổng RSS/PSS của hệ điều hành. `GC.GetTotalMemory(false)` chỉ phản ánh một phần **managed heap**; nó không nói texture GPU đang dùng bao nhiêu. Memory Profiler snapshot mô tả những vùng và object mà công cụ theo dõi được, nhưng vẫn có thể không bao gồm đầy đủ memory của driver, OS hoặc các thư viện bên ngoài.

Các số như **Allocated, Reserved, Used, Resident và Peak** có ý nghĩa riêng:

- **Allocated/Used**: bộ nhớ đang gắn với object/dữ liệu theo phép đo tương ứng.
- **Reserved**: vùng Unity/runtime đã dành từ allocator/OS, có thể còn rảnh bên trong nhưng vẫn chưa trả lại OS.
- **Resident/PSS**: chỉ số hệ điều hành về trang nhớ vật lý/quy tắc phân bổ; không đồng nghĩa Unity Allocated.
- **Peak**: mức lớn nhất trong cửa sổ đo; đặc biệt quan trọng khi load/unload và tạo asset trung gian.

Không được lấy `Unity allocated + OS resident + GPU estimated` làm tổng RAM: có thể **đếm hai lần** các vùng đã nằm trong process footprint. Luôn ghi tên phép đo, công cụ, phiên bản Unity, platform, thời điểm và đơn vị **MB (10^6 B)** hay **MiB (2^20 B)**.

### 2.2. Rò bộ nhớ hay cache đang được giữ?

| Tình huống | Có nhất thiết là leak? | Cần xác minh |
| --- | --- | --- |
| Managed Used tăng rồi giảm sau GC | Thường **không**, có thể là allocations tạm. | Lặp thao tác, xem retained objects sau collection. |
| Managed Reserved không giảm sau khi object được dọn | **Không nhất thiết**; runtime giữ heap để tái dùng. | So **used** và **reserved** sau cùng thao tác. |
| Texture/GPU resource còn sống sau unload Scene | Chưa đủ kết luận. | Reference ở static field, pool, Addressables handle, render texture và unload policy. |
| Mỗi lần vào/ra một level tăng thêm 50 MiB không hồi lại | **Dấu hiệu cần điều tra**. | Snapshot diff sau nhiều chu kỳ và ownership. |
| Pool giữ 100 VFX inactive để dùng lại | Cache có chủ đích nếu có giới hạn. | Dung lượng retained và chính sách trim khi thiếu RAM. |

## 3. Vì sao Editor khác thiết bị thật?

### 3.1. Editor là một môi trường khác

Unity Editor chạy trong một tiến trình chứa **cửa sổ Inspector, Scene View, import pipeline, asset database, gizmos, preview và tooling**. Một phần bộ nhớ đó là của chính Editor; một phần khác chỉ được giữ nhờ reference từ Editor. **Play Mode không tương đương build Player**: domain reload/scene reload, Profiler, Deep Profiling, serialization và lựa chọn runtime backend có thể khác bản phát hành.

| Sự khác biệt | Tác động dễ gặp |
| --- | --- |
| Máy phát triển có RAM/GPU lớn | Cảnh vượt budget mobile vẫn chạy trong Editor. |
| Graphics API và GPU khác | Texture compression support, shader buffers, render targets và driver memory khác. |
| Texture import per-platform | Editor có thể xem cấu hình khác bản Android/iOS; ASTC/ETC2/format fallback có chi phí khác. |
| Mono/IL2CPP, architecture và stripping | Managed layout, allocations, code paths và behavior có thể khác theo target. |
| Chế độ Development/Autoconnect Profiler | Có overhead; cần so với Release build khi xác nhận cuối. |
| Hệ điều hành quản lý nền | Android/iOS có thể dừng tiến trình khi áp lực RAM; PC thường có chính sách bộ nhớ khác. |
| Asset import và Addressables build target | Player có bundles/catalog và staging riêng, không giống đường editor asset trực tiếp. |

**Không kết luận từ “Editor chỉ dùng 1,2 GB” rằng điện thoại 4 GB RAM chắc chắn đủ.** RAM công bố của thiết bị còn phục vụ OS, GPU/driver, ứng dụng nền và các hạn mức tiến trình; dung lượng thực có thể phụ thuộc model, OS version và điều kiện hệ thống.

### 3.2. Android và iOS khác nhau ở cách thiếu RAM biểu hiện

- **Android:** hệ thống có thể phát cảnh báo về bộ nhớ và sau đó kill tiến trình khi bộ nhớ bị căng. Thông tin có thể lấy từ Android Studio Profiler, `adb shell dumpsys meminfo <package>`, logcat hoặc Memory Profiler gắn vào Player. PSS/RSS cần giải thích đúng theo phiên bản OS.
- **iOS:** memory pressure có thể dẫn đến **jetsam termination**. Xcode Instruments (Allocations/VM Tracker), Memory Gauge và báo cáo chấm dứt tiến trình giúp điều tra. App có thể biến mất **mà không ném exception C# và không bảo đảm chạy OnApplicationQuit**.
- **Desktop:** có thể có paging/virtual memory khiến lỗi biểu hiện dưới dạng khựng và tăng bộ nhớ tiến trình trước khi crash; ngưỡng và cách đo khác mobile.

`Application.lowMemory` là **tín hiệu có ích, không phải bảo đảm được báo trước mọi lần OOM**. Đừng thiết kế hệ save hoặc giải phóng dựa trên giả định “thiếu RAM thì Unity luôn gọi lowMemory để mình kịp xử lý”. Chuẩn bị budget và tải có kiểm soát ngay từ đầu.

Nếu game cần khôi phục sau OS kill, hãy lưu checkpoint **ở những mốc gameplay an toàn từ trước**, dùng `Application.persistentDataPath` hoặc backend lưu trữ được nền tảng hỗ trợ; đừng đợi tới callback thiếu RAM mới cố ghi một file save lớn.

## 4. Nhìn đúng peak memory trong lúc chuyển Scene

Một game có các thành phần:

~~~text
Persistent systems / shared assets        180 MiB
Old Scene (Level A)                       300 MiB
New Scene (Level B)                       420 MiB
Transient loading / decode / upload        90 MiB
~~~

Nếu tải Level B **khi Level A còn resident**, một ước lượng thô của tổng các phần trên là:

\[
M_{\mathrm{peak}}\approx180+300+420+90=\mathbf{990\ MiB}.
\]

Nếu giải phóng phần lớn Level A trước khi nạp B, đỉnh *minh họa* có thể gần:

\[
M_{\mathrm{peak}}\approx180+420+90=\mathbf{690\ MiB}.
\]

**Chênh 300 MiB chỉ là bài toán minh họa**, không phải bảo đảm `UnloadSceneAsync` ngay lập tức trả đúng 300 MiB cho OS. Bộ đệm/allocator, reference ngoài Scene, asset dùng chung, GC và driver có thể khiến bộ nhớ vẫn được giữ; 990 MiB cũng **chưa bao gồm mọi phần RAM của tiến trình**. Hãy đo peak thực trên Player và xác định khối nào đang giữ reference.

### 4.1. Một luồng chuyển Scene có ý thức về bộ nhớ

~~~text
Nhận yêu cầu chuyển level
        |
        v
Ngừng spawn nội dung tùy chọn + chặn yêu cầu load mới
        |
        v
Hủy/hoàn tất các task đang dùng asset Scene cũ
        |
        v
Release handles / pool và tài nguyên chỉ thuộc Level A
        |
        v
Unload Scene A nếu không còn cần giữ A
        |
        v
Cho phép engine giải phóng asset không còn tham chiếu
        |
        v
Load Scene B bằng async + giới hạn số bundle nạp song song
        |
        v
Warmup nội dung thiết yếu, mở gameplay
        |
        v
Ghi snapshot ở điểm ổn định + đo peak trong suốt quá trình
~~~

Đây là **một chiến lược cho màn có thể unload hoàn toàn**, không phải công thức bắt buộc cho mọi game. Với **seamless streaming/additive scenes**, có thể phải giữ vùng A đến khi vùng B sẵn sàng để tránh màn đen; khi đó cần **budget cho hai vùng cùng tồn tại**, chọn streaming radius hoặc hạ chất lượng nội dung ở xa.

### 4.2. Phân biệt Scene unload và asset unload

`SceneManager.UnloadSceneAsync` hủy GameObject thuộc Scene được unload, nhưng asset được Scene tham chiếu **có thể còn sống** vì object trong Scene khác, static singleton, pool hoặc AssetBundle/Addressables handle còn giữ. `Resources.UnloadUnusedAssets()` yêu cầu Unity tìm asset không được tham chiếu và giải phóng phần có thể unload, nhưng có thể **tốn thời gian**, không bảo đảm giải phóng mọi native/driver allocation và không thay thế quy tắc release handles.

Với `LoadSceneMode.Single`, Unity có những hành vi unload khác `Additive` và tùy API/version; **đo thay vì giả định** mọi bước đã trả RAM. Với nhiều scene cùng active, phải kiểm tra `activeScene`, quyền sở hữu hệ thống và thời điểm unload trước khi xóa dữ liệu người chơi đang dùng.

## 5. Những nhóm tài nguyên thường làm RAM tăng mạnh

| Nhóm | Chi phí đặc trưng | Cách giảm đúng hướng |
| --- | --- | --- |
| **Texture** | CPU/GPU storage, mips, import format, Read/Write copy, render textures. | Platform compression, Max Size, mips đúng nhu cầu, texture streaming, tắt Read/Write khi không cần. |
| **AudioClip** | PCM sau decode, compressed data, streaming buffer và decoder. | Load Type phù hợp (Decompress On Load, Compressed In Memory, Streaming), unload/release đúng lúc. |
| **Mesh/Animation** | Vertex/index buffers, blend shapes, animation curves, có thể giữ CPU-readable copy. | Optimize mesh, giải phóng asset theo level, cấu hình đọc CPU đúng nhu cầu. |
| **RenderTexture/Camera** | Color/depth buffers, MSAA, HDR, post-process intermediate. | Release RT tự cấp phát; giảm resolution/scale và số camera/pass theo GPU profile. |
| **Addressables/AssetBundles** | Download/decompress, catalog, dependencies, loaded asset handles và staging buffers. | Ownership, release theo cặp, tránh giữ scene cũ + scene mới khi không cần. |
| **Object pools** | Inactive GameObject/Component giữ instance, tham chiếu và có thể giữ asset phụ thuộc. | Giới hạn cache, trim **chỉ object inactive** trong bước memory pressure. |
| **Managed collections** | List/Dictionary caches, array lớn, static events, strings. | Xóa reference không dùng, cap cache, tránh allocations lặp; đo heap sau GC có kiểm soát. |

### 5.1. Raw texture 2048 × 2048 để hình dung quy mô

Một texture RGBA32 không nén kích thước 2048 × 2048 có dữ liệu pixel thô:

\[
2048\times2048\times4=16{,}777{,}216\ \text{byte}
=\mathbf{16\ MiB}.
\]

Với toàn bộ mipmap chain lý thuyết, số dữ liệu pixel tăng xấp xỉ **1/3**, thành gần **21,33 MiB**. Mười texture tương tự có thể tương ứng **160 MiB không mip** hoặc khoảng **213 MiB có mip** cho **một bản dữ liệu thô**. Điều này không đồng nghĩa tổng memory do Unity/OS báo vì định dạng GPU có thể là ASTC/ETC2/BC, mip streaming có thể chưa resident hết, dữ liệu CPU có thể được giữ thêm và engine có alignment/overhead.

**Độ phân giải render (Render Scale)** và **texture Max Size** không phải một. Hạ URP Render Scale giúp giảm pixel của một số render targets; nó **không tự co** toàn bộ texture/sprite/AudioClip đang load. Nếu Memory Profiler cho thấy texture assets chiếm phần lớn, tối ưu Render Scale có thể không giải quyết đúng vấn đề.

### 5.2. Audio: streaming khác với “không tốn RAM”

Nhạc dài dùng `Streaming` có thể giảm nhu cầu giữ toàn bộ PCM, nhưng còn **buffer I/O/decode và cache**; nhiều stream đồng thời có thể tăng CPU và bộ nhớ tạm. `Decompress On Load` giảm chi phí decode khi phát nhưng có thể tăng RAM; `Compressed In Memory` giữ dạng nén và decode trong lúc phát theo cách engine hỗ trợ. Chọn theo loại âm, thời lượng, tần suất và profile trên thiết bị, không dùng một Load Type cho mọi clip.

### 5.3. Đừng quên asset được share

Hai prefab có thể dùng chung một texture/material; nếu đo riêng từng prefab rồi cộng dung lượng texture, bạn có thể **đếm trùng**. Ngược lại, cùng texture trong bộ nhớ vẫn có thể có **hai bản tải** nếu pipeline/import/asset bundle packaging gây duplication. Memory Profiler snapshot và Build Layout/Addressables Analyze phù hợp sẽ giúp tìm vấn đề này; không ước lượng từ số GameObject.

## 6. Quyền sở hữu tài nguyên: release đúng đối tượng, đúng thời điểm

Khi thấy Memory Profiler báo texture lớn, phản xạ “gọi `Resources.UnloadUnusedAssets` ngay” có thể không hiệu quả nếu texture vẫn đang được tham chiếu. Phải xác định **ai đang giữ quyền sở hữu**:

| Tài nguyên | Ai thường giữ? | Cách kết thúc vòng đời |
| --- | --- | --- |
| Scene do `SceneManager` tải | SceneManager và các component/asset refs. | `UnloadSceneAsync` khi không còn cần Scene; kiểm references còn lại. |
| Asset từ `Resources.Load` | GameObject, static field, script references hoặc cache. | Bỏ references không dùng, sau đó xem xét `UnloadUnusedAssets` tại điểm phù hợp. |
| Addressables `LoadAssetAsync` | `AsyncOperationHandle<T>` và các đối tượng phụ thuộc. | `Addressables.Release(handle)` **sau khi người dùng của asset hoàn tất**. |
| Addressables `InstantiateAsync` | Instance và hệ reference counting của Addressables. | `Addressables.ReleaseInstance(instance)` theo đúng API đã instantiate. |
| Addressables Scene load | Handle/`SceneInstance`. | `Addressables.UnloadSceneAsync` với handle/instance hợp lệ theo phiên bản. |
| AssetBundle | Bundle và references tới assets load từ bundle. | `AssetBundle.Unload` theo chính sách; lưu ý `Unload(true)` có thể hủy asset đang dùng. |
| `ObjectPool<T>` | Pool chứa instance inactive và caller giữ active instance. | `Clear` để bỏ các **inactive**; active phải được trả đúng lúc. |
| `RenderTexture` cấp phát thủ công | Camera, Renderer Feature, script hoặc graph. | `Release`/`Destroy` tùy cách tạo; không hủy RT thuộc hệ khác. |

**Addressables dùng reference counting, không phải “hễ xong hàm Load thì Release ngay”.** Nếu prefab được load rồi dùng để Instantiate nhiều object, phải giữ asset handle trong khi các instance còn cần dependencies. Nếu instance được tạo qua `Addressables.InstantiateAsync`, dùng **đúng cơ chế ReleaseInstance**; không tự suy rằng `Destroy(instance)` luôn đồng thời giảm ref count đúng. Nếu dùng `Addressables.LoadAssetAsync` kết hợp `Object.Instantiate` trực tiếp, vòng đời instance và asset handle phải được quản lý rõ ràng trước khi Release.

### 6.1. Ví dụ về reference bị giữ ngoài ý muốn

~~~text
Level A Scene bị unload
     |
     +-- GameObject của A đã bị hủy
     |
     +-- static List<Texture2D> vẫn còn 20 phần tử  <--- giữ texture
     |
     +-- AudioManager còn reference tới clip của A  <--- giữ clip
     |
     +-- VFXPool DontDestroyOnLoad có 80 inactive   <--- giữ prefab/material
     |
     +-- Addressables handle A chưa được Release    <--- giữ dependencies
     |
     v
Resources.UnloadUnusedAssets() không thể bỏ mọi asset đó
vì vẫn có owner/reference còn sống.
~~~

Khi điều tra, mở Memory Profiler snapshot **sau khi Scene A đã unload và sau một điểm đồng bộ phù hợp**, tìm reference chain hoặc handle đang giữ asset. Đừng tự xóa static collection chứa dữ liệu của Scene còn hoạt động; phải xác nhận quyền sở hữu trước.

### 6.2. Thứ tự ưu tiên khi thiếu RAM

1. **Dừng phát sinh nhu cầu RAM mới**: tạm hoãn preload texture/video/Scene phụ, hạn chế spawn VFX trang trí.
2. **Trim cache không thiết yếu**: pooled object inactive, preview thumbnails, cache chưa cần trong màn hiện tại.
3. **Release handle và references do mình sở hữu**: chỉ đối tượng chắc chắn không còn dùng ở gameplay hiện tại.
4. **Dọn ở điểm an toàn**: cho phép các thao tác Destroy kết thúc, cân nhắc `Resources.UnloadUnusedAssets` khi có thời gian/loading screen.
5. **Giảm chất lượng có chủ đích**: giảm texture variant/render targets/streaming budget, nhưng phải xác minh memory thực giảm.
6. **Ghi nhận mức dùng sau cleanup và giới hạn lần thử**: nếu vẫn tăng đến mức nguy hiểm, thiết kế fallback chuyển về menu nhẹ hoặc ngừng nạp nội dung bổ sung.

Không mặc định ép `GC.Collect()` trong `Update` hoặc ngay trong mỗi cảnh báo. GC không giải phóng mọi native/GPU asset và có thể làm khung hình đứng; đo trước khi dùng bất kỳ collection chủ động nào.

## 7. C#: phản ứng có kiểm soát với `Application.lowMemory`

Ví dụ minh họa tách **nhận tín hiệu** và **thực hiện dọn dẹp**. Callback chỉ đánh dấu yêu cầu; cleanup nặng chạy trong coroutine trên main thread và chỉ tác động các cache được khai báo là **tùy chọn**.

### 7.1. Giao ước cache được phép trim

Tạo **`MemoryTrimTarget.cs`** trong runtime assembly:

~~~csharp
using UnityEngine;

public abstract class MemoryTrimTarget : MonoBehaviour
{
    // Trả số instance tùy chọn đã yêu cầu bỏ.
    // Không đụng tới object đang phục vụ gameplay.
    public abstract int TrimInactive();
}
~~~

Một target triển khai giao ước phải **sở hữu cache của chính mình**. Không được lấy một tham chiếu GameObject bất kỳ rồi hủy chỉ vì đang thấy thiếu RAM; nếu Player, Enemy hoặc Scene khác còn dùng instance đó, cleanup sẽ phá gameplay.

### 7.2. Coordinator đăng ký và hủy đăng ký event

Tạo **`MemoryPressureCoordinator.cs`**. Gắn lên GameObject quản lý tải tài nguyên, kéo các cache optional vào `optionalCaches` trong Inspector. Chỉ để **một coordinator chịu trách nhiệm trên mỗi phạm vi quản lý** để tránh gọi cleanup trùng nhau:

~~~csharp
using System;
using System.Collections;
using UnityEngine;

public sealed class MemoryPressureCoordinator : MonoBehaviour
{
    [SerializeField] private MemoryTrimTarget[] optionalCaches;
    [SerializeField, Min(1f)]
    private float minSecondsBetweenTrims = 20f;
    [SerializeField] private bool unloadUnusedAfterTrim = true;

    private bool pending;
    private bool trimming;
    private bool pauseOptionalLoading;
    private float nextAllowedTime;

    public bool PauseOptionalLoading => pauseOptionalLoading;

    private void OnEnable()
    {
        Application.lowMemory += OnLowMemory;
    }

    private void OnDisable()
    {
        Application.lowMemory -= OnLowMemory;
    }

    private void OnLowMemory()
    {
        // Callback chỉ ghi cờ; không Instantiate, Destroy hàng loạt,
        // đồng bộ lưu file hoặc gọi GC.Collect ở đây.
        pending = true;
        pauseOptionalLoading = true;
    }

    private void Update()
    {
        if (pending && !trimming &&
            Time.unscaledTime >= nextAllowedTime)
        {
            StartCoroutine(TrimInSteps());
        }
    }

    private IEnumerator TrimInSteps()
    {
        pending = false;
        trimming = true;
        nextAllowedTime =
            Time.unscaledTime + minSecondsBetweenTrims;

        if (optionalCaches != null)
        {
            foreach (MemoryTrimTarget cache in optionalCaches)
            {
                if (cache == null || !cache.isActiveAndEnabled)
                    continue;

                try
                {
                    cache.TrimInactive();
                }
                catch (Exception e)
                {
                    Debug.LogException(e, cache);
                }
            }
        }

        // Destroy bị trì hoãn tới cuối frame; không giả định
        // mọi instance biến mất ngay khi vừa gọi Destroy().
        yield return null;

        if (unloadUnusedAfterTrim)
        {
            AsyncOperation op = Resources.UnloadUnusedAssets();
            yield return op;
        }

        trimming = false;
        // Không tự bật lại optional loads: chỉ resume khi
        // scene/loading policy xác nhận bộ nhớ đã ổn định.
    }

    public void ResumeOptionalLoadsWhenSafe()
    {
        if (!pending && !trimming)
            pauseOptionalLoading = false;
    }

#if UNITY_EDITOR
    [ContextMenu("Diagnostics/Simulate Low Memory")]
    private void SimulateLowMemory()
    {
        OnLowMemory();
    }
#endif
}
~~~

**Bắt buộc hiểu rõ giới hạn ví dụ:**

- Không có bảo đảm `Application.lowMemory` được gọi trước mọi lần OS kill. Coordinator **bổ sung cho budget**, không thay thế thiết kế peak memory.
- Dọn cache càng sớm càng tốt nhưng `Resources.UnloadUnusedAssets` có thể tạo **hitch và thời gian quét** ngay cả khi gọi qua `AsyncOperation`; production có thể tách cleanup nặng sang màn loading hoặc trạng thái an toàn. Không chạy nó mỗi frame.
- `pauseOptionalLoading` là **cờ chính sách**; script load Addressables/texture phụ phải **thực sự đọc cờ và hoãn yêu cầu mới**. Chỉ đặt flag mà các loader bỏ qua sẽ không giúp giảm peak.
- Cần quản lý coroutine khi Scene/owner bị unload hoặc coordinator bị disable. Nếu dự án dùng nhiều loading contexts, đặt coordinator trong service có lifetime rõ ràng và hủy requests khi thoát.
- `ResumeOptionalLoadsWhenSafe()` là hành động của hệ điều phối sau khi đo trạng thái ổn định; không bật lại ngay khi coroutine vừa kết thúc.
- Cấu hình phát hành cần xác minh event đăng ký/hủy đúng một lần và không tạo nhiều coordinator đang active qua `DontDestroyOnLoad`/additive scenes.

### 7.3. Ví dụ cache VFX chỉ trim object inactive

Dưới đây là pool sở hữu **riêng các VFX trang trí**, không dùng cho projectile gây sát thương hay boss. Nó giữ instance bằng `ObjectPool<GameObject>` và có khả năng xóa **chỉ danh sách inactive do pool quản lý**.

Tạo **`OptionalVfxPool.cs`**:

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class OptionalVfxPool : MemoryTrimTarget
{
    [SerializeField] private GameObject inactivePrefab;
    [SerializeField, Min(1)] private int maxInactive = 24;
    [SerializeField, Min(1)] private int maxConcurrent = 32;

    private ObjectPool<GameObject> pool;
    private readonly HashSet<GameObject> rented =
        new HashSet<GameObject>();

    public int ActiveCount => rented.Count;
    public int InactiveCount =>
        pool != null ? pool.CountInactive : 0;

    private void Awake()
    {
        if (inactivePrefab == null)
        {
            Debug.LogError("Thiếu prefab VFX.", this);
            enabled = false;
            return;
        }

        pool = new ObjectPool<GameObject>(
            createFunc: () =>
            {
                GameObject go = Instantiate(
                    inactivePrefab, transform);
                go.SetActive(false);
                return go;
            },
            actionOnGet: _ => { },
            actionOnRelease: go =>
            {
                go.SetActive(false);
                go.transform.SetParent(transform, false);
            },
            actionOnDestroy: go =>
            {
                if (go != null) Destroy(go);
            },
            collectionCheck: true,
            defaultCapacity: 8,
            maxSize: Mathf.Max(1, maxInactive));
    }

    public bool TryRent(
        Vector3 position, Quaternion rotation,
        out GameObject instance)
    {
        instance = null;
        if (pool == null || rented.Count >= maxConcurrent)
            return false;

        GameObject go = pool.Get();
        go.transform.SetPositionAndRotation(position, rotation);
        rented.Add(go);
        go.SetActive(true);
        instance = go;
        return true;
    }

    public bool Return(GameObject instance)
    {
        if (pool == null || instance == null ||
            !rented.Remove(instance))
        {
            return false; // Không trả object lạ / trả trùng.
        }

        pool.Release(instance);
        return true;
    }

    public override int TrimInactive()
    {
        if (pool == null)
            return 0;

        int count = pool.CountInactive;
        pool.Clear(); // Không thu hồi các instance còn rented.
        return count;
    }

    private void OnDestroy()
    {
        if (pool != null)
            pool.Clear();
        pool = null;
    }
}
~~~

**Giả định cho prefab:** root của `inactivePrefab` nên được đặt inactive sẵn trong asset; nếu prefab active, `OnEnable` có thể chạy lúc Instantiate trước khi cấu hình vị trí. VFX phải **trả pool đúng một lần** khi kết thúc playback, reset ParticleSystem/Trail/Audio và huỷ các callback cũ trước khi mượn lại. Đoạn này cố ý không viết logic playback cho từng loại effect.

Khi gọi `TrimInactive`, **chỉ các object nhàn rỗi** bị xóa khỏi pool. Nếu đang có 4 VFX active và 20 inactive, lệnh yêu cầu bỏ **20 inactive**, còn 4 active phải kết thúc theo lifecycle riêng. `ObjectPool.Clear` không đồng nghĩa toàn bộ memory được trả ngay cho OS: `Destroy` thường hoàn tất sau frame, shared assets có thể còn references và Unity allocator có thể giữ reserved space.

`maxConcurrent` là **giới hạn chủ động cho số VFX đang mượn**, để hệ thống có thể từ chối sinh thêm trang trí khi nhiều effect cùng hoạt động. `maxInactive` chỉ giới hạn số đã trả về được giữ lại; `ObjectPool<T>.maxSize` **không tự chặn các lệnh Get mới** nếu thiếu cache rảnh.

**Cảnh báo:** không gọi `Return(instance)` sau khi đã tự `Destroy(instance)` từ script ngoài; trách nhiệm quản lý instance phải thống nhất. Nếu muốn cắt những VFX đang phát khi cảnh báo đến, đó là **một policy gameplay riêng** có ưu tiên rõ, không được lẫn vào hành động trim inactive.

## 8. Tính dung lượng texture thô bằng C# và NUnit

Để tránh nhầm **MB và MiB**, tạo hàm tính đúng số byte RGBA32 **cho một bản dữ liệu pixel**. Nó không đo VRAM thực hoặc chi phí format nén ASTC/ETC:

~~~csharp
using System;

public static class RawTextureMemoryMath
{
    public static long Rgba32Bytes(
        int width, int height, bool includeMipmaps)
    {
        if (width <= 0 || height <= 0)
            throw new ArgumentOutOfRangeException(
                nameof(width), "Kích thước phải dương.");

        long total = 0;
        int w = width;
        int h = height;

        do
        {
            checked
            {
                total += (long)w * h * 4L;
            }

            if (!includeMipmaps || (w == 1 && h == 1))
                break;

            w = Math.Max(1, w / 2);
            h = Math.Max(1, h / 2);
        }
        while (true);

        return total;
    }

    public static double BytesToMiB(long bytes)
    {
        if (bytes < 0)
            throw new ArgumentOutOfRangeException(nameof(bytes));

        return bytes / (1024d * 1024d);
    }
}
~~~

Ví dụ `RawTextureMemoryMath.Rgba32Bytes(2048, 2048, false)` cho **16.777.216 byte = 16 MiB**. Khi `includeMipmaps = true`, tổng lý thuyết của texture vuông kích thước power-of-two là **22.369.620 byte ≈ 21,33 MiB**.

Tạo **`RawTextureMemoryMathTests.cs`** trong Test Assembly EditMode:

~~~csharp
using System;
using NUnit.Framework;

public sealed class RawTextureMemoryMathTests
{
    [Test]
    public void TwoKTextureWithoutMips_IsSixteenMiB()
    {
        long bytes = RawTextureMemoryMath.Rgba32Bytes(
            2048, 2048, false);

        Assert.AreEqual(16777216L, bytes);
        Assert.AreEqual(16d,
            RawTextureMemoryMath.BytesToMiB(bytes));
    }

    [Test]
    public void TwoKTextureWithMips_IsAboutTwentyOneMiB()
    {
        long bytes = RawTextureMemoryMath.Rgba32Bytes(
            2048, 2048, true);

        Assert.AreEqual(22369620L, bytes);
        Assert.That(
            RawTextureMemoryMath.BytesToMiB(bytes),
            Is.EqualTo(21.33333d).Within(0.0001d));
    }

    [Test]
    public void OneKTextureWithoutMips_IsFourMiB()
    {
        Assert.AreEqual(4194304L,
            RawTextureMemoryMath.Rgba32Bytes(
                1024, 1024, false));
    }

    [Test]
    public void InvalidDimensions_AreRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            RawTextureMemoryMath.Rgba32Bytes(
                0, 2048, false));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            RawTextureMemoryMath.Rgba32Bytes(
                2048, -1, true));
    }
}
~~~

Những test trên **xác minh số học**, không thể chứng minh 16 MiB đó được đặt ở CPU hay GPU trên Android/iOS. Với một texture thực, hãy xem import format, Max Size, mip residency, `Read/Write` và Memory Profiler trên đúng Player build.

## 9. Đo bằng Unity Memory Profiler và công cụ hệ điều hành

Không lấy một lần chụp snapshot trong Editor để kết luận Player mobile đang thiếu hay thừa RAM. Quy trình đáng tin cậy cần **thời điểm có thể so sánh** và **cùng thiết bị/build**:

1. Tạo **Development Build** phù hợp platform và bật kết nối Profiler nếu cần; ghi Unity version, scripting backend, Graphics API, texture quality và build revision.
2. Khởi động Player ở một **Scene nhẹ**, đợi tài nguyên thiết yếu load xong; chụp snapshot **B0**.
3. Vào Level A, chơi ở trạng thái ổn định; chụp **B1**.
4. Chuyển A → B theo luồng hiện tại, ghi **memory timeline/peak**; khi B ổn định, chụp **B2**.
5. Unload tài nguyên chỉ thuộc A, release handles và trim cache theo logic sản phẩm; đợi các thao tác hoàn tất, chụp **B3**.
6. Lặp lại **A → B → A → B** thêm vài chu kỳ; nếu memory sau cùng trạng thái cứ tăng, dùng **snapshot diff** tìm object/reference còn giữ.
7. Đối chiếu snapshot với **OS/process memory** và GPU tools trên thiết bị. Một chỉ số Unity giảm không bảo đảm OS resident giảm ngay.
8. Làm lại kịch bản trên **Release/non-development build** nếu phù hợp quy trình đo cuối, vì Development Build/Profiler có overhead đáng kể.

### 9.1. Đọc snapshot theo câu hỏi cụ thể

| Câu hỏi | Tìm ở đâu | Diễn giải thận trọng |
| --- | --- | --- |
| Managed heap tăng sau 5 lần chuyển Scene? | Managed objects, reference chains, GC allocated/used. | Tìm static references/events, collections, async task còn giữ object. |
| Native objects không giảm? | Memory Profiler Native Objects/Allocations. | Kiểm Scene objects, meshes, textures, AudioClips, RenderTextures. |
| Texture có nhiều bản giống nhau? | Texture categories/asset references và build layout. | Phân biệt shared asset với duplicate bundles/instances. |
| GPU hay OS báo nhiều hơn Unity? | Graphics/native platform tools, OS resident/PSS. | Có thể do driver, external libraries, buffers hoặc cách accounting. |
| Memory Reserved giữ cao nhưng Used đã giảm? | Reserved vs allocated/used trong cùng công cụ. | Allocator có thể giữ vùng trống để tái sử dụng; chưa đủ kết luận leak. |
| Peak chỉ xuất hiện khi chuyển Scene? | Timeline/counters trong lúc A và B overlap. | Snapshot sau khi mọi thứ ổn định có thể **bỏ lỡ đỉnh**. |

**Snapshot là thao tác tốn thời gian và có thể tăng memory tạm.** Nếu thiết bị đã sát ngưỡng OOM, thao tác capture itself có thể khiến app bị kill. Trước tiên thu các bộ đếm nhẹ/timeline; chỉ chụp snapshot ở thời điểm thiết bị còn headroom hoặc dùng cấu hình phát triển có kiểm soát.

### 9.2. Một bộ đếm nhẹ để gắn với mốc gameplay

Tạo **`UnityMemoryMarker.cs`** trong một build chẩn đoán nếu cần đánh dấu thời điểm trước/sau tải level:

~~~csharp
using UnityEngine;
using UnityEngine.Profiling;

public sealed class UnityMemoryMarker : MonoBehaviour
{
    [ContextMenu("Diagnostics/Log Unity Memory")]
    public void LogCurrentMemory()
    {
        long allocatedBytes =
            Profiler.GetTotalAllocatedMemoryLong();
        long reservedBytes =
            Profiler.GetTotalReservedMemoryLong();

        Debug.Log(
            "Unity allocator: allocated=" + allocatedBytes +
            " B, reserved=" + reservedBytes + " B",
            this);
    }
}
~~~

Đây là **bộ đếm từ Unity allocator**, không phải tổng RAM process hay GPU, cũng không đo peak giữa hai lần gọi. Không log mỗi frame vì logging, nối chuỗi và Console có thể làm nhiễu CPU/managed allocations. Nếu muốn xem số thực của thiết bị, đối chiếu Android Studio/Xcode; không cộng trực tiếp các kết quả từ nguồn khác nhau.

### 9.3. Công cụ hỗ trợ theo platform

| Nền tảng | Công cụ thường dùng | Cần kiểm |
| --- | --- | --- |
| Unity Player | Profiler Memory, Memory Profiler package, Profile Analyzer nếu cần so frame. | Managed/native allocations, reference retention, snapshots và thời điểm tải. |
| Android | Android Studio Profiler, `adb shell dumpsys meminfo <package>`, logcat, GPU tooling. | Process memory/PSS, graphics buffers, tín hiệu memory pressure và OS kill. |
| iOS | Xcode Instruments, Memory Gauge, crash/jetsam reports. | Process footprint, lifecycle khi background và memory termination. |
| Desktop | OS process monitor, Unity Profiler, graphics debugging tools. | RAM/VRAM và virtual memory; không suy ra mobile threshold. |

Công cụ và trường số liệu có thể đổi theo **Unity version/OS/Graphics API**. Ghi rõ số đến từ đâu, mốc trước/sau gì và có bật Development/Deep Profiling không; tránh so snapshot giữa hai phiên bản build khác nhau mà không chú thích.

## 10. PlayMode test: trim cache không phá object đang active

Tạo Scene thử **`MemoryTestArena`** chứa một `OptionalVfxPool` với prefab VFX **inactive** đã kéo vào Inspector. Test dưới đây xác nhận logic ownership của pool, **không xác nhận memory OS đã giảm**:

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class OptionalVfxPoolPlayModeTests
{
    [UnityTest]
    public IEnumerator Trimming_RemovesOnlyInactiveVfx()
    {
        AsyncOperation op = SceneManager.LoadSceneAsync(
            "MemoryTestArena", LoadSceneMode.Single);

        Assert.IsNotNull(op);
        while (!op.isDone)
            yield return null;

        yield return null; // Cho các Awake/Start đầu Scene chạy.

        OptionalVfxPool pool =
            Object.FindObjectOfType<OptionalVfxPool>();

        Assert.IsNotNull(pool);

        Assert.IsTrue(pool.TryRent(
            Vector3.zero, Quaternion.identity,
            out GameObject activeFx));
        Assert.IsTrue(pool.TryRent(
            Vector3.one, Quaternion.identity,
            out GameObject cachedFx));

        Assert.IsTrue(pool.Return(cachedFx));
        Assert.AreEqual(1, pool.ActiveCount);
        Assert.AreEqual(1, pool.InactiveCount);

        int trimmed = pool.TrimInactive();
        Assert.AreEqual(1, trimmed);
        Assert.AreEqual(0, pool.InactiveCount);

        // Asset/instance đang mượn không được bị thu hồi.
        Assert.IsNotNull(activeFx);
        Assert.IsTrue(activeFx.activeInHierarchy);
        Assert.AreEqual(1, pool.ActiveCount);

        Assert.IsTrue(pool.Return(activeFx));
        Assert.AreEqual(0, pool.ActiveCount);
        Assert.IsFalse(pool.Return(activeFx)); // Chống trả trùng.
    }
}
~~~

Trong dự án production, bổ sung test **memory warning giả lập** qua Context Menu ở Editor để xác nhận `MemoryPressureCoordinator.PauseOptionalLoading` đổi thành `true` và loader tùy chọn thực sự ngừng nhận request. **Test thật của OS lowMemory** không phải một UnityTest đơn giản; dùng device testing có kiểm soát, không cố ý cấp phát vô hạn để “ép OOM”.

Một PlayMode test pass chỉ nói pool không hủy object borrowed; `ObjectPool.Clear` gọi `Destroy` cho cached instances, nhưng bộ nhớ native/OS có được trả ngay hay không phải xem snapshot và timeline.

## 11. Ma trận kiểm thử trên thiết bị đích

| Ca thử | Dữ kiện/cách chạy | Điều kiện PASS cần đo |
| --- | --- | --- |
| **Cold start** | Mở app sau khi process đã đóng hẳn. | Scene đầu vào tải được, memory peak dưới budget thực nghiệm, không crash. |
| **A → B** | Chuyển từ level nhiều texture sang level khác. | Không vượt peak limit, trạng thái gameplay đúng, không mất asset. |
| **A → B → A nhiều lần** | Lặp 5–10 chu kỳ với cùng thao tác. | Memory ở **cùng trạng thái ổn định** không tăng không giới hạn; reference ownership hợp lý. |
| **Additive overlap** | Cố ý giữ A trong lúc stream B. | Peak được đo và nằm trong giới hạn thiết kế, kể cả staging. |
| **Optional cache trim** | Có active VFX + inactive VFX; kích hoạt sự kiện giả lập. | Inactive được thu hồi; active không bị phá, không double release. |
| **Low-memory signal thật** | Chạy trong điều kiện thử do QA/platform cho phép. | Phản ứng không crash, hạn chế optional loads; **không coi không có event là lỗi test**. |
| **Background/foreground** | Đưa app ra nền rồi trở lại. | Không tải nhân đôi, không giữ references cũ, save/state còn hợp lệ. |
| **Memory pressure/OS kill** | Quan sát OS reports trong thử nghiệm có giám sát. | App có checkpoint phù hợp, cold restart phục hồi được; không phụ thuộc OnApplicationQuit. |
| **Long session** | Chơi 20–30 phút với scene transitions/VFX. | Không tăng cache vô hạn, frame time/thermal ổn định. |
| **Low-end device** | Test thiết bị mục tiêu có RAM/thermal hạn chế. | Đạt budget release trên thiết bị thật, không chỉ Editor hoặc máy mạnh. |
| **Release build** | Không bật Profiler nặng. | Không phát sinh khác biệt nghiêm trọng so với Development Build; gameplay và memory ổn định. |

### 11.1. Một bảng log ngắn nhưng có thể dùng để điều tra

~~~text
Build       : Android Development / revision abc123
Device      : Model X / OS version / Graphics API
Scenario    : Level_A -> Level_B -> Level_A (cycle 3)
Checkpoint  : A stable / peak during B load / B stable
Unity allocated / reserved : ... MiB
OS PSS / process footprint : ... MiB
Memory Profiler snapshot   : B0, B1, B2, B3
Active/inactive VFX        : 10 / 40
Addressables handles       : owned by Scene A/B managers
Result      : PASS / FAIL + exact step + logs
~~~

Không log dữ liệu người chơi thật, đường dẫn nhạy cảm hoặc nội dung save cá nhân khi gửi report. Các số minh họa trong bài không được điền vào báo cáo như số đã đo từ thiết bị.

## 12. Bài thực hành: chuyển Scene vượt ngân sách RAM

### Đề bài

Một game hành động dùng **URP trên Android** có màn hình chọn level và hai Scene **Harbor_A**/**Harbor_B**. Các nhóm tài nguyên được ước tính ban đầu (dữ kiện **giả định**) như sau:

| Nhóm | Dung lượng được tính trong bài |
| --- | ---: |
| Persistent managers + shared assets | **180 MiB** |
| Dữ liệu chỉ thuộc Scene Harbor_A | **300 MiB** |
| Dữ liệu chỉ thuộc Scene Harbor_B | **420 MiB** |
| Buffer tạm lúc tải/giải mã B | **90 MiB** |
| Giới hạn mục tiêu nội bộ cho tổng các nhóm trên | **900 MiB** |

Game hiện **giữ Harbor_A khi nạp Harbor_B** nhằm chuyển mượt. QA nhận thấy Editor ổn nhưng Player đôi lúc bị OS kill ngay khi chuyển. Trong Harbor_A còn có một pool trang trí với **40 VFX inactive**, **10 VFX active**, và một Addressables handle giữ texture chỉ dùng cho Harbor_A.

### Yêu cầu

1. Tính mức bộ nhớ minh họa khi A và B cùng tồn tại; cho biết nó vượt ngưỡng nội bộ **900 MiB** bao nhiêu.
2. Tính lại nếu Level A được unload và references độc quyền được release **trước khi** tải B; nêu vì sao số này không phải bảo đảm về RAM thực.
3. Giải thích vì sao chỉ gọi `Resources.UnloadUnusedAssets` mà chưa release Addressables handle có thể không đủ.
4. Chọn mục **được phép trim** trong pool (active/inactive), không phá hiệu ứng đang phát.
5. Viết các bước đo B0–B3 bằng Memory Profiler và công cụ Android; lặp A → B để tìm retention.
6. Đề xuất phương án nếu bắt buộc phải giữ A và B cùng tồn tại để streaming không màn đen.
7. Chạy `RawTextureMemoryMathTests`, `OptionalVfxPoolPlayModeTests` trong dự án mẫu; ghi rõ test chỉ xác minh điều gì.
8. Xác nhận trên thiết bị thật sau khi đổi texture import/platform compression, Addressables release order và lịch tải.

### Đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| Peak minh họa khi giữ A trong lúc tải B? | `180 + 300 + 420 + 90 = 990 MiB`. |
| Vượt budget 900 MiB bao nhiêu? | **90 MiB**. |
| Nếu giải phóng hoàn toàn phần A trước khi tải B? | `180 + 420 + 90 = 690 MiB`. |
| 690 MiB có bảo đảm process chỉ dùng từng đó RAM? | **Không**; driver/native/allocator/staging và tài nguyên còn được tham chiếu chưa tính hết. |
| Cảnh báo lowMemory có bảo đảm đến trước OS kill? | **Không**. |
| Khi trim pool 40 inactive + 10 active, được yêu cầu bỏ bao nhiêu? | **40 inactive**, giữ **10 active** trừ khi policy riêng cho phép hủy. |
| Vì sao `Addressables.Release` cần kiểm ownership? | Release sớm có thể làm asset/dependencies không còn hợp lệ cho người đang dùng; release muộn giữ bộ nhớ. |
| 2048 × 2048 RGBA32 không mip là bao nhiêu? | **16 MiB** cho một bản pixel thô. |
| Có full mip chain RGBA32 là bao nhiêu? | Khoảng **21,33 MiB** cho một bản pixel thô. |
| Giảm Render Scale có tự thu hồi texture lớn của Scene A? | **Không**; render target scale khác asset texture residency. |
| PlayMode test trả pool pass có chứng minh hết OOM mobile? | **Không**; cần snapshot/OS stats và chuyển Scene thật. |
| Khi OS kill app không gọi OnApplicationQuit, nên làm gì? | Save/checkpoint từ trước, thiết kế cold restart/restore và giảm peak memory; không dựa vào sự kiện quit. |

### Lời giải đề xuất cho streaming bắt buộc overlap

Nếu phải giữ A khi B đang tải, không thể chỉ đổi thứ tự unload. Hãy thử **giảm vùng A còn resident**, tải một phần B theo **streaming chunks**, nạp nội dung thiết yếu trước và hoãn decorations/audio phụ, hạ platform texture variants hoặc tắt những camera/render targets không cần. Dùng Memory Profiler xem các assets bị giữ sau khi chunk A không còn được dùng. Sau mỗi thay đổi, chạy lại A/B trên Player và kiểm visual/gameplay; không cắt nhầm tín hiệu bắt buộc hoặc dữ liệu đang được AI/physics dùng.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm |
| --- | --- | --- |
| Editor ổn, mobile bị kill không báo lỗi C# | OS memory termination hoặc khác Graphics API/asset import. | Xem logcat/jetsam report, Player memory peak và platform overrides. |
| Cứ chuyển Scene nhiều lần thì RAM tăng | Static field, event, pool, Addressables handle hoặc native allocations giữ references. | Snapshot diff tại **cùng trạng thái** sau nhiều chu kỳ. |
| `UnloadSceneAsync` xong nhưng texture còn | Asset vẫn có chủ sở hữu ở Scene khác, static cache hoặc handle. | Kiểm reference chain, release đúng rồi đo lại. |
| `Resources.UnloadUnusedAssets` không giảm process RSS | Asset còn referenced hoặc allocator/driver giữ reserved memory. | So Unity Used/Reserved với OS footprint, không chỉ một số. |
| Đã gọi `GC.Collect` nhưng GPU memory không giảm | GC chỉ xử lý managed objects. | Hủy/release render targets/assets đúng cách và đo GPU/native memory. |
| Pool inactive ngày càng nhiều | maxInactive/cap quá cao hoặc chưa có đường trim. | Giới hạn pool, gọi `Clear` tại điểm an toàn. |
| Trim pool phá VFX đang phát | Script hủy nhầm active object hoặc không kiểm owner. | Trim **chỉ inactive**; có test borrowed instances. |
| Sau lowMemory game lag mạnh | Dọn file/GC/unload đồng bộ trong callback hoặc mỗi frame. | Chỉ đánh dấu trong event, cleanup theo bước/cooldown. |
| Streamed audio vẫn tăng RAM | Buffers, decoder, nhiều stream đồng thời. | Đo import settings, số stream và âm lượng nội dung. |
| Texture 2K tốn hơn 16 MiB dự đoán | Mipmaps, CPU-readable copy, graphics format/driver memory. | Kiểm mips, Read/Write, platform texture compression và snapshots. |
| Giảm resolution nhưng RAM không giảm nhiều | Texture assets chiếm chính; chỉ render target bị ảnh hưởng. | Phân nhóm texture/render texture/native allocations. |
| Memory snapshot làm game crash | Snapshot capture thêm memory tạm khi đã sát OOM. | Đo counters nhẹ trước, capture ở trạng thái có headroom. |
| Android và iOS báo memory khác nhau | Công cụ OS dùng định nghĩa RSS/PSS/footprint khác nhau. | Ghi metric và tool cụ thể, không so số thô như cùng đơn vị. |
| Release Addressables sớm làm object mất tài nguyên | Handle bị release trước khi instance/consumer kết thúc. | Thiết kế lifetime, load/release đối xứng và test. |
| Development Build đủ RAM, Release khác | Debug/Profiler/runtime settings/stripping khác. | Kiểm cả Development và Release trên build target. |

## 14. Quy tắc triển khai trong GAME_UNITY

- **Ngân sách theo Player và peak:** đừng dựa vào RAM máy lập trình hoặc dung lượng thiết bị công bố.
- **Phân biệt memory metrics:** managed/native/GPU và OS process footprint không cùng phạm vi, không cộng tùy tiện.
- **Theo dõi cả lúc tải:** old Scene + new Scene + transient buffers có thể cao hơn trạng thái ổn định.
- **Cấp phát có chủ sở hữu:** Addressables handles, asset references, pools và RenderTextures cần đường release rõ ràng.
- **Xử lý lowMemory như tín hiệu khẩn, không như bảo hiểm:** hoãn tải tùy chọn, trim cache, hạn chế cleanup nặng ở callback; không giả định OS sẽ chờ.
- **Giữ nội dung thiết yếu:** không hủy Player, Collider, asset cần thiết cho gameplay để cố giảm số RAM trên màn hình.
- **Kiểm thử nhiều lớp:** NUnit cho công thức, PlayMode cho ownership, Player build cho memory pressure và cold restart.
- **Đo lặp ở cùng checkpoint:** snapshot diff và log Android/iOS cần có build revision, thời điểm và đơn vị nhất quán.

## Ghi nhớ

**Thiếu bộ nhớ trong Unity không chỉ là GC và không thể đánh giá bằng Editor.** Cần nhìn **managed, native, graphics và OS process memory** theo đúng metric, đo **đỉnh tải Scene** thay vì chỉ trạng thái cuối, release assets theo **quyền sở hữu** và trim những cache **không còn được sử dụng**. `Application.lowMemory` giúp báo động nhưng không bảo đảm xuất hiện trước OS kill; giải pháp bền vững là **budget sớm, tải có kiểm soát, kiểm thử trên Player build** và thiết kế gameplay/save chịu được việc hệ điều hành kết thúc ứng dụng bất ngờ.
