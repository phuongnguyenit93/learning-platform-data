# Đo bộ nhớ và thời gian tải trên thiết bị đích

## 1. Vì sao “chạy mượt trong Editor” chưa đủ?

Một game Unity có thể tải Scene trong một giây trên máy phát triển nhưng mất nhiều giây trên điện thoại, đứng hình khi người chơi mở inventory hoặc bị hệ điều hành đóng khi chuyển sang màn chơi có nhiều texture. Sự khác biệt không chỉ do CPU yếu: thiết bị có tốc độ đọc dữ liệu, bộ giải nén, bộ nhớ khả dụng, GPU, bộ nhớ đệm, hệ điều hành và điều kiện mạng khác nhau.

Bài học thuộc chương **Tải và quản lý tài nguyên** của module `GAME_UNITY`. Mục tiêu là biết **đo đúng thứ cần tối ưu** khi tải Scene, GameObject, Prefab, texture, âm thanh, animation và tài nguyên qua Addressables hoặc AssetBundle, thay vì nhìn một con số FPS rồi đoán nguyên nhân.

Sau bài học, bạn có thể:

1. Phân biệt thời gian **đọc/tải asset**, **khởi tạo đối tượng**, **kích hoạt Scene** và **thời điểm nội dung thực sự sẵn sàng cho người chơi**.
2. Đọc được các chỉ số bộ nhớ **managed, native/Unity, reserved, GPU và bộ nhớ tiến trình** mà không cộng chồng những số liệu khác phạm vi.
3. Thiết kế phép thử **cold/warm load**, lặp lại nhiều lượt, có mốc baseline và kiểm soát cache.
4. Viết đoạn C# đo tải Addressables, ghi mốc bộ nhớ và dọn handle đúng vòng đời.
5. Dùng Unity Profiler, Memory Profiler và công cụ hệ điều hành trên bản build của thiết bị đích để xác định spike, retention và rủi ro hết bộ nhớ.

**Nguyên tắc:** thời gian load và lượng bộ nhớ không có một con số “đúng” độc lập với tình huống. Phải ghi rõ **thiết bị, build, tập asset, phương pháp đo, trạng thái cache và thời điểm lấy mẫu**.

## 2. Chọn các mốc thời gian trước khi bắt đầu đo

Một thao tác như mở màn chơi có thể gồm nhiều giai đoạn:

```mermaid
flowchart LR
    A[Người chơi nhấn Play] --> B[Đọc / tải dữ liệu]
    B --> C[Giải nén, tạo asset]
    C --> D[Instantiate / kích hoạt Scene]
    D --> E[Awake, OnEnable, binding]
    E --> F[Frame có nội dung sẵn sàng]
```

| Chỉ số | Cách xác định | Điều dễ nhầm |
| --- | --- | --- |
| **Request-to-complete** | Từ lúc phát lệnh load tới lúc `AsyncOperation`/handle báo hoàn tất | Không nhất thiết là thời điểm UI đã vẽ hoặc người chơi điều khiển được. |
| **Download time** | Từ lúc bắt đầu nhận dữ liệu từ mạng tới khi download hoàn thành | Lẫn với thời gian tải từ bộ nhớ đệm và giải nén nếu không tách giai đoạn. |
| **Instantiate/activation time** | Thời gian tạo instance, bật GameObject/Scene và chạy callback | Gọi `LoadSceneAsync` không loại bỏ mọi spike ở thời điểm kích hoạt. |
| **Time to interactive** | Từ thao tác người chơi đến khi Scene, UI, input và dữ liệu cần thiết sẵn sàng | Phải có điều kiện “sẵn sàng” do gameplay xác định. |
| **Time to first visible frame** | Từ yêu cầu đến khung hình đầu tiên thực sự có nội dung | Callback C# hoặc `WaitForEndOfFrame` không đo chính xác photon trên màn hình. |
| **Frame hitch** | Frame có thời gian vượt ngưỡng ngân sách | Một load nhanh tổng thể vẫn có thể gây một frame khựng 80 ms. |

Ví dụ một màn chơi có thời gian load handle là **180 ms**, nhưng tạo 150 Prefab và chạy `Awake` mất thêm **90 ms**, rồi camera/Canvas cần thêm các frame để sẵn sàng. Chỉ báo “180 ms” sẽ làm mất dấu nút thắt cảm nhận được.

Nếu mục tiêu 60 FPS, ngân sách trung bình mỗi frame khoảng **16,67 ms**; với 30 FPS là khoảng **33,33 ms**. Đây là ngân sách cho **toàn bộ frame** (render, script, animation, physics, GC...), không phải định mức riêng của việc tải tài nguyên.

## 3. Hiểu các loại bộ nhớ trước khi đọc Profiler

Không nên cộng mọi cột trong một biểu đồ bộ nhớ: một số số liệu là tập con của số liệu khác, còn những số liệu lấy từ hệ điều hành có cách tính khác Unity.

| Nhóm | Chứa gì | Cách quan sát |
| --- | --- | --- |
| **Managed memory** | Đối tượng C# trên managed heap, chuỗi, mảng, collection, phần do GC quản lý | Unity Profiler/Memory Profiler, thông tin managed heap và allocation. |
| **Unity native memory** | Dữ liệu do engine quản lý, ví dụ nhiều loại texture, mesh, audio, animation và hệ thống engine | Memory Profiler và Profiler Memory module. |
| **Reserved vs allocated** | Bộ nhớ engine **giữ chỗ** so với bộ nhớ đã **cấp phát** trong phạm vi allocator được đo | API `Profiler` và Memory module; reserved không phải toàn bộ RAM vật lý đang dùng. |
| **Graphics/GPU memory** | Texture, render target, buffer và dữ liệu driver/GPU | Unity Rendering/Memory, GPU tools và công cụ hệ điều hành tùy nền tảng. |
| **Process resident/footprint** | Bộ nhớ tiến trình mà hệ điều hành quy cho app theo một cách đo cụ thể | Android Studio/`dumpsys meminfo`, Xcode Instruments hoặc công cụ nền tảng. |
| **Disk/download cache** | AssetBundle/file được lưu trên ổ đĩa sau tải hoặc qua cache mạng | Thống kê cache, file size, công cụ tải mạng; không đồng nghĩa RAM đang dùng. |

**Ví dụ:** nếu `Profiler.GetTotalReservedMemoryLong()` báo 600 MiB và `GetTotalAllocatedMemoryLong()` báo 430 MiB, không thể kết luận app đang tiêu thụ chính xác 600 MiB RAM cư trú, cũng không được cộng thêm 430 MiB như hai nhóm độc lập. Hai số phản ánh **trạng thái allocator theo phạm vi Unity theo dõi**.

`SystemInfo.systemMemorySize` cho biết dung lượng RAM thiết bị theo khả năng Unity báo cáo (tính theo MB), **không phải** ngân sách RAM mà game được hệ điều hành cho phép chiếm. Trên mobile, rủi ro bị dừng do thiếu bộ nhớ còn phụ thuộc OS, các tiến trình khác, thiết bị và điều kiện chạy.

### Kiểm tra mức tăng và mức giữ lại

Với cùng một tác vụ, nên ghi ít nhất bốn mốc:

1. **Baseline** sau khi vào Scene ổn định.
2. **Peak** trong lúc load và kích hoạt.
3. **Steady** khi màn chơi đã dùng được.
4. **Post-unload** sau khi dỡ nội dung và cho hệ thống có cơ hội giải phóng.

`Peak - Baseline` cho biết áp lực bộ nhớ nhất thời, còn `Post-unload - Baseline` là dấu hiệu **có dữ liệu còn được giữ**. Giá trị sau unload cao hơn baseline **chưa đủ chứng minh memory leak**: Addressables, AssetBundle, shader/texture cache, pool hoặc allocator đã reserved có thể giữ tài nguyên có chủ đích. Cần xem **loại object, reference và lặp nhiều chu kỳ**.

## 4. Chuẩn bị phép thử tái lập trên thiết bị đích

### 4.1. Cố định điều kiện

| Nhóm | Cần ghi trong biên bản |
| --- | --- |
| **Thiết bị** | Model, chip, RAM, phiên bản OS, dung lượng trống, tần số màn hình. |
| **Game/build** | Unity version, scripting backend (Mono/IL2CPP), Development/Release, compression, quality, render pipeline. |
| **Asset** | Scene, số Prefab, texture format/max size, kích cỡ bundle, Addressables catalog và phiên bản nội dung. |
| **Tài nguyên hệ thống** | Battery/power mode, mức nhiệt, app nền, mạng Wi-Fi/cellular/offline. |
| **Cache** | Cold start, warm start, Addressables/AssetBundle cache, data đã tải về hay chưa. |
| **Quy trình** | Số lần chạy, cách reset, mốc bắt đầu/kết thúc và cách lấy số liệu. |

**Cold load** là tình huống tài nguyên chưa được nạp hoặc cache chưa sẵn theo định nghĩa của phép thử. **Warm load** là tình huống nội dung đã có trong cache hoặc từng được đọc. Chúng thường khác nhau rất lớn; đừng ghi chung hai lượt trong một giá trị trung bình. Việc khởi động lại app **không bảo đảm** cache OS hoặc bundle download bị xóa.

Nếu muốn đo **download lần đầu**, cần một quy trình reset cache được phép và có kiểm soát trên máy thử, đồng thời đo network riêng. Đừng xóa dữ liệu người dùng thật hoặc thay đổi cache trên máy không dành cho test.

### 4.2. Tách phép thử chức năng và phép thử hiệu năng

- **Độ đúng:** asset hiện hình đúng, Scene có collider và input, Animator không Missing, audio không mất, object được release khi không dùng.
- **Tốc độ:** thời gian request, kích hoạt, interactive và các frame spike.
- **Bộ nhớ:** baseline, peak, steady, retention sau unload, xu hướng sau nhiều vòng.
- **Độ ổn định:** không crash, không bị OS kill, không mất handle hoặc reference khi đổi Scene.

Nên có ít nhất một **Development Build có Profiler** để tìm nguyên nhân và một **build đại diện chế độ phát hành** để đánh giá chi phí thực. Development Build, Deep Profiling, log và việc gắn Profiler có thể thêm overhead; không so các build đó như thể chúng giống nhau.

## 5. Công cụ đo trong Unity và trên thiết bị

### Unity Profiler

Khi kết nối Profiler tới **Player build**, xem:

- **CPU Usage / Timeline:** nơi main thread chờ load, giải nén, khởi tạo Prefab, `Awake`/`OnEnable`, Animator, `GarbageCollector` hoặc `UnloadUnusedAssets`.
- **Memory:** Unity-tracked allocations, reserved/used, phân nhóm tài nguyên và diễn biến qua frame.
- **Rendering / GPU:** texture, render target, upload và spike hiển thị, tùy khả năng thu thập của nền tảng.
- **Loading / AssetBundle / Addressables**: xem công cụ phù hợp với phiên bản Unity/package; không phải mọi phiên bản đều có cùng module hoặc sự kiện hiển thị.

Với **Addressables**, các công cụ như **Addressables Event Viewer** hoặc profiler integration (tên/vị trí tùy phiên bản package) hỗ trợ xem hoạt động và số tham chiếu. Chúng không tự chứng minh không có leak: cần đối chiếu với vòng đời thật của GameObject và handle.

### Memory Profiler

Package **Memory Profiler** cho phép chụp và so sánh snapshot, khảo sát các đối tượng native/managed, loại texture/mesh, kích thước và đường reference giữ tài nguyên. Một workflow có ích:

1. Snapshot A khi đã vào menu và hệ thống ổn định.
2. Tải gameplay Scene, đi qua các điểm có Spawn Prefab/Texture, chụp snapshot B.
3. Quay lại menu, dọn đối tượng và cho hệ thống unload theo thiết kế, chụp snapshot C.
4. So B–A và C–A; điều tra những asset/instance còn được giữ và reference owner của chúng.

**Lưu ý:** chụp snapshot có thể tạm dừng, làm thay đổi thời gian chạy và dùng thêm tài nguyên. Dùng snapshot để **phân tích cấu trúc bộ nhớ**, không dùng thời gian chụp snapshot làm thời gian load sản phẩm. Trong môi trường thiếu bộ nhớ, bản thân snapshot có thể gây áp lực; hãy kiểm soát phép thử.

### Công cụ hệ điều hành

- **Android:** Android Studio Profiler, `adb shell dumpsys meminfo <package>`, log hệ thống và bộ công cụ GPU/trace phù hợp. Kiểm tra PSS/RSS/native/graphics theo cách OS trình bày thay vì coi đó là cùng một số với Unity Memory Profiler.
- **iOS:** Xcode Instruments (Allocations/Memory, Time Profiler), Memory Gauge, thiết bị thật và log cảnh báo hoặc kết thúc do bộ nhớ khi có thể quan sát.
- **Windows/desktop:** công cụ bộ nhớ tiến trình, GPU profiler và Unity Profiler/Memory Profiler; xem cả VRAM nếu asset là texture/render target lớn.

Số RAM/VRAM và tên chỉ số có thể khác giữa phiên bản OS, driver và công cụ. Đặt **cùng một định nghĩa** trong mỗi bảng so sánh, không trộn chỉ số “reserved của Unity” với “resident của Android” như thể chúng đo giống nhau.

## 6. Đặt mốc bộ nhớ bằng C#

Khi đo những đoạn tải cụ thể, có thể lưu mốc bằng API `UnityEngine.Profiling.Profiler` ngay trên thiết bị. Script sau là **telemetry nhẹ**, không gọi GC cưỡng bức và không tự giải phóng asset.

```csharp
using UnityEngine;
using UnityEngine.Profiling;

public sealed class MemoryCheckpoint : MonoBehaviour
{
    [ContextMenu("Probe/Log Memory Checkpoint")]
    public void LogCheckpoint()
    {
        Capture("Manual");
    }

    public static void Capture(string label)
    {
        const double mib = 1024.0 * 1024.0;

        long allocated = Profiler.GetTotalAllocatedMemoryLong();
        long reserved = Profiler.GetTotalReservedMemoryLong();
        long managedUsed = Profiler.GetMonoUsedSizeLong();

        Debug.Log(
            $"[MEM] {label}; frame={Time.frameCount}; " +
            $"unityAllocated={allocated / mib:F1} MiB; " +
            $"unityReserved={reserved / mib:F1} MiB; " +
            $"managedUsed={managedUsed / mib:F1} MiB");
    }
}
```

Gắn script này vào một GameObject thử nghiệm. Trong Play Mode có thể gọi lệnh từ Context Menu hoặc gọi `MemoryCheckpoint.Capture("BeforeLoad")`, `Capture("AfterLoad")` ở bộ điều phối.

**Diễn giải an toàn:** các API nêu trên phản ánh những phạm vi Unity/managed mà engine theo dõi; giá trị `managedUsed` không phải toàn bộ managed heap reserved và không đồng nghĩa toàn bộ RAM tiến trình. Bộ nhớ GPU, OS/driver và native allocation bên ngoài Unity có thể không được phản ánh đầy đủ. Không dùng chênh lệch của một mốc đơn lẻ để kết luận chắc chắn tài nguyên bị leak.

Trong phép thử hiệu năng cuối, giảm lượng log, vì chính việc format chuỗi và gọi `Debug.Log` cũng phát sinh chi phí. Để theo dõi liên tục, có thể dùng `ProfilerRecorder` với các counter được hỗ trợ ở phiên bản Unity đang dùng hoặc ghi dữ liệu tổng hợp thưa theo thời gian.

## 7. Ví dụ đo thời gian tải Addressables trên thiết bị

**Addressables** là hệ thống nạp tài nguyên theo địa chỉ/nhãn, có cơ chế xử lý dependency và đếm tham chiếu thông qua handle. Một phép thử tốt cần phân biệt:

1. Thời gian từ khi yêu cầu một texture tới khi `LoadAssetAsync` hoàn tất.
2. Thời gian tới lúc texture đã gắn lên UI và một frame có thể được gửi đi render.
3. Chênh lệch bộ nhớ trước/sau, và bộ nhớ sau khi release đúng vòng đời.

Ví dụ yêu cầu package **Addressables** đã cài, texture đã đánh dấu Addressable với địa chỉ `UI/LoadingBackdrop` và Canvas có `RawImage` trong Scene. Script chỉ dành cho **một request tại một thời điểm**.

### `AddressableTextureLoadProbe.cs`

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

public sealed class AddressableTextureLoadProbe : MonoBehaviour
{
    [SerializeField] private string textureAddress =
        "UI/LoadingBackdrop";
    [SerializeField] private RawImage preview;

    private AsyncOperationHandle<Texture2D> handle;
    private bool ownsHandle;
    private bool loading;

    [ContextMenu("Probe/Load Addressable Texture")]
    public void BeginLoad()
    {
        if (!isActiveAndEnabled || loading || ownsHandle) return;
        StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        loading = true;
        MemoryCheckpoint.Capture("BeforeTexture");
        double start = Time.realtimeSinceStartupAsDouble;

        handle = Addressables.LoadAssetAsync<Texture2D>(
            textureAddress);
        ownsHandle = true;
        yield return handle;

        double completed = Time.realtimeSinceStartupAsDouble;

        if (handle.Status != AsyncOperationStatus.Succeeded ||
            handle.Result == null)
        {
            Debug.LogError("Không tải được Addressable texture.");
            loading = false;
            ReleaseOwnedHandle();
            yield break;
        }

        MemoryCheckpoint.Capture("AfterLoadAsset");
        if (preview != null)
            preview.texture = handle.Result; // Main thread.

        // Mốc cuối frame: chỉ là proxy cho việc submit render.
        yield return new WaitForEndOfFrame();
        double endOfFrame = Time.realtimeSinceStartupAsDouble;

        Debug.Log(
            $"Addressables load: {(completed - start) * 1000.0:F1} ms; " +
            $"to frame end: {(endOfFrame - start) * 1000.0:F1} ms");
        loading = false;
    }

    [ContextMenu("Probe/Release Addressable Texture")]
    public void ReleaseTexture()
    {
        if (loading) return;
        ReleaseOwnedHandle();
        MemoryCheckpoint.Capture("AfterReleaseRequest");
    }

    private void ReleaseOwnedHandle()
    {
        if (preview != null) preview.texture = null;
        if (ownsHandle && handle.IsValid())
            Addressables.Release(handle);
        ownsHandle = false;
    }

    private void OnDisable()
    {
        // Trường hợp unload Scene hoặc tắt đối tượng giữa khi load.
        StopAllCoroutines();
        loading = false;
        ReleaseOwnedHandle();
    }
}
```

**Cách thử:** tạo nút gọi `BeginLoad()`, chạy trên build thiết bị đích và ghi thời gian cùng mốc bộ nhớ. Sau khi UI không còn cần texture, gọi `ReleaseTexture()`, lặp lại ở trạng thái warm và quan sát thay đổi. Nếu thay bằng prefab, hãy đo **hai phần riêng**: hoàn thành tải asset và chi phí `Instantiate`/`Awake`/`OnEnable`. Đừng release handle của một asset mà các instance hoặc hệ khác vẫn phụ thuộc, khi bạn chưa thiết kế quyền sở hữu tương ứng.

**Giới hạn của ví dụ:**

- `Time.realtimeSinceStartupAsDouble` dùng thời gian thực không bị `Time.timeScale` làm chậm; trên Unity rất cũ có thể cần API thời gian tương ứng.
- `WaitForEndOfFrame` chỉ là mốc trong Player Loop, **không phải phép đo input-to-photon hoặc thời điểm màn hình vật lý đã hiển thị**. Nó cũng có khác biệt khi thử trong Editor; hãy đo trên Player build.
- Thao tác release giảm số tham chiếu do code này nắm. Nếu các handle khác hoặc cache còn giữ tài nguyên, bộ nhớ không nhất thiết giảm ngay; `AfterReleaseRequest` không phải số đo “đã unload hoàn toàn”.
- Khi `OnDisable` chạy giữa lúc load, handle được release và coroutine dừng; công việc nền/download có thể không bị hủy tức thì. Mã này không dùng lại handle cũ sau khi đã release.
- Số đo tải lần đầu có thể gồm chi phí khởi tạo Addressables, đọc catalog, tải dependency hoặc download dữ liệu. Muốn so chi tiết, phải tách giai đoạn bằng phép thử riêng và kiểm soát cache.

Nếu script đã làm hiện texture trong UI nhưng Scene vẫn giữ `RawImage`, phải bỏ tham chiếu UI trước khi release. Với prefab được khởi tạo bằng `Addressables.InstantiateAsync`, nên quản lý vòng đời bằng handle/`Addressables.ReleaseInstance` tương ứng; không thay bằng `Destroy` thông thường rồi quên giải phóng tham chiếu Addressables.

## 8. Đo Scene load và kiểm tra mốc “sẵn sàng”

`SceneManager.LoadSceneAsync` trả về `AsyncOperation`; callback hoàn tất **không nhất thiết đồng nghĩa** gameplay sẵn sàng, vì nội dung có thể còn tải các asset phụ, spawn NPC, bind UI hoặc chờ hoạt ảnh khởi đầu.

Một loader dùng để đo nên nằm ở **Scene còn sống** hoặc một manager persistent. Nếu nó nằm trong Scene bị thay bởi `LoadSceneMode.Single`, coroutine có thể bị dừng khi GameObject bị hủy.

### Ví dụ tải một Scene additive

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneLoadProbe : MonoBehaviour
{
    [SerializeField] private string sceneName = "GameplayRoom";
    private bool loading;

    public void Begin()
    {
        if (!loading) StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        loading = true;
        double start = Time.realtimeSinceStartupAsDouble;
        MemoryCheckpoint.Capture("BeforeScene");

        AsyncOperation op = SceneManager.LoadSceneAsync(
            sceneName, LoadSceneMode.Additive);
        if (op == null)
        {
            loading = false;
            yield break;
        }

        yield return op;
        double loaded = Time.realtimeSinceStartupAsDouble;
        MemoryCheckpoint.Capture("SceneOperationComplete");

        // Chỉ đo mốc hệ thống load; gameplay tự định nghĩa READY.
        Debug.Log(
            $"Scene load operation: {(loaded - start) * 1000:F1} ms");
        loading = false;
    }
}
```

Để đo **time to interactive**, trong Scene mới cần một thành phần báo “ready” khi các điều kiện gameplay quan trọng đã đạt: Player spawn, UI được bind, camera có target, data cần thiết đã nạp và input đã được bật. Bộ điều phối lấy thời điểm nhận tín hiệu đó trừ mốc bắt đầu load. Nếu chỉ chờ thêm một `WaitForSeconds` cố định rồi báo ready, phép đo không phản ánh thực tế.

Với `AsyncOperation.allowSceneActivation = false`, progress có thể dừng quanh 0,9 cho tới khi cho phép activate; không lấy thời gian chờ người chơi trên màn hình Loading làm “thời gian CPU load thuần”. Kích hoạt Scene vẫn có thể phát sinh chi phí `Awake`/`OnEnable`, tải shader/texture hoặc tạo GameObject; hãy soi Timeline trong Profiler.

## 9. Release, unload và nguyên nhân bộ nhớ không giảm

| Cơ chế | Cách quản lý đúng | Sai lầm thường gặp |
| --- | --- | --- |
| **`Resources.LoadAsync`** | Chỉ dùng theo cấu trúc Resources được phép; giữ reference khi còn dùng | Nhầm load async với việc mọi chi phí instantiate/upload đã chạy nền. |
| **Addressables `LoadAssetAsync`** | Giữ `AsyncOperationHandle` theo owner; `Addressables.Release` khi không còn cần | Release quá sớm hoặc quên release handle. |
| **Addressables `InstantiateAsync`** | Quản lý instance và release bằng `ReleaseInstance`/handle phù hợp | `Destroy` instance nhưng bỏ quên ref-count Addressables. |
| **AssetBundle** | Quản lý bundle và các asset phụ thuộc, chọn chế độ unload phù hợp | `Unload(true)` khi object còn dùng hoặc giữ bundle mãi không giải phóng. |
| **SceneManager** | `UnloadSceneAsync` cho Scene đã load, phối hợp dọn reference/pool | Nghĩ unload Scene tự giải phóng mọi asset vẫn được manager hoặc Scene khác giữ. |
| **`Resources.UnloadUnusedAssets`** | Dùng tại điểm chuyển Scene/loading phù hợp nếu cần, theo kết quả đo | Gọi mỗi frame hoặc ngay trong gameplay rồi gây spike. |
| **Managed GC** | Giảm allocation không cần thiết, quản lý event/listener và collection | Cưỡng bức `GC.Collect()` liên tục để “giảm RAM”, tạo hitch. |

**Memory leak** là tình trạng tài nguyên không còn cần nhưng vẫn được giữ vì lỗi quyền sở hữu hoặc mất bước cleanup. **Cache/pool** có thể giữ bộ nhớ có chủ đích để lần load sau nhanh hơn. Cả hai đều có thể làm số liệu post-unload cao hơn baseline; phân biệt bằng snapshot, reference chain và thử lặp nhiều vòng.

Ví dụ: một `DontDestroyOnLoad` manager còn giữ `List<GameObject>` của các enemy thuộc Scene cũ, hoặc một event static giữ delegate tới Component đã không còn hợp lệ. Nếu tài nguyên vẫn có reference, unload Scene không nhất thiết trả được mọi bộ nhớ liên quan. Ngược lại, một texture được Addressables giữ trong cache sau release có thể còn trong footprint nhưng được tái sử dụng, không tự chứng minh leak.

**Phải phân biệt asset sống trong RAM với file nằm trên đĩa.** Xóa bundle cache ảnh hưởng cold/warm download; dọn cache **không** tương đương giải phóng texture đang được GPU sử dụng. Ngược lại, dỡ tài nguyên khỏi RAM không đồng nghĩa phải tải lại từ mạng nếu file vẫn nằm trong cache disk.

## 10. Tối ưu dựa trên bằng chứng

Khi phát hiện bottleneck, chọn giải pháp theo **nơi chi phí xuất hiện**:

| Kết quả đo | Hướng điều tra/giải pháp | Đánh đổi |
| --- | --- | --- |
| Download lâu trên mạng yếu | Kích cỡ bundle, CDN, compression, pre-download có kiểm soát | Dữ liệu được tải sớm hơn và chiếm cache disk. |
| Đọc/giải nén chậm trên thiết bị | File layout, compression, số request nhỏ, lưu trữ | Compression nhỏ hơn có thể cần CPU giải nén nhiều hơn. |
| Load handle nhanh nhưng spawn giật | Pool/đợt instantiate theo nhiều frame, giảm Awake/OnEnable | Thời gian đến full population có thể tăng. |
| Texture/mesh làm memory peak quá cao | Platform-specific texture compression, max size, mipmaps/streaming, LOD | Có thể giảm chất lượng hình hoặc tăng chi phí streaming. |
| Audio tăng bộ nhớ | Load Type (Decompress on Load, Compressed in Memory, Streaming) phù hợp clip | Giảm RAM có thể tăng CPU giải mã hoặc I/O. |
| Managed heap/GC tăng khi load | Giảm temporary collection/string, cache dữ liệu, tránh log dày | Cần thêm quản lý vòng đời và đo lại. |
| Sau unload còn nhiều tài nguyên | Kiểm tra handle, Scene owner, event static, object pool, Memory Profiler references | Release đúng có thể làm lần tải lại tốn thời gian hơn. |
| Frame hitch khi activate Scene | Chia khởi tạo, warm-up shader/animation có kiểm soát, spawn từng nhóm | Cần hệ thống “ready” và UX loading rõ ràng. |

Không nên tối ưu bằng cách nén tất cả texture xuống kích thước thấp nhất hoặc preload toàn bộ asset: preload giúp giảm hitch sau này nhưng tăng thời gian mở game và peak RAM; streaming giảm bộ nhớ cư trú nhưng có thể tăng I/O hoặc gây thiếu mip ở camera di chuyển nhanh. Chọn mức trade-off từ mục tiêu game và thiết bị cụ thể.

### Một bộ số liệu giả định để thực hành phân tích

Giả sử nhóm chọn một thiết bị Android làm **máy đo minh họa** và thu được:

| Mốc | Unity-tracked allocated | Thời gian/ghi chú |
| --- | ---: | --- |
| Baseline menu | 420 MiB | Đã ổn định sau mở app. |
| Đỉnh khi load | 690 MiB | Có spike 85 ms ở bước kích hoạt Scene. |
| Steady gameplay | 560 MiB | Scene đã tương tác được. |
| Sau unload | 470 MiB | Đã dỡ Scene và release handle đã biết. |

Phân tích:

- **Peak tăng 270 MiB** so với baseline (690 − 420), đáng điều tra trên thiết bị RAM hạn chế.
- **Steady tăng 140 MiB** (560 − 420) trong lúc gameplay hoạt động, có thể hoàn toàn hợp lý.
- **Post-unload còn cao hơn 50 MiB** (470 − 420), **chưa thể kết luận leak**. So snapshot reference và lặp 10 chu kỳ để xem mức này ổn định hay tăng dần.
- Spike **85 ms** lớn hơn nhiều ngân sách 33,3 ms ở 30 FPS. Cần dùng CPU Timeline xác định việc nào chiếm frame (tạo object, GC, upload...), không chỉ tối ưu file download.

Đây là **số liệu giả định**, không phải kết quả chuẩn của Unity/Android. Mỗi dự án phải tự đặt memory budget dựa trên thiết bị thấp nhất cần hỗ trợ, app/OS overhead và mức ổn định quan sát được; không lấy `SystemInfo.systemMemorySize` làm hạn mức được phép sử dụng.

## 11. Ma trận kiểm thử trên thiết bị đích

| Ca | Điều kiện | Dữ liệu cần ghi |
| --- | --- | --- |
| **A — Cold local load** | Khởi động với tài nguyên chưa được load trong phiên, kiểm soát trạng thái cache | Request-to-complete, time-to-interactive, peak RAM, spike. |
| **B — Warm local load** | Tải lại Scene hoặc asset đã từng dùng | Chênh thời gian so với cold, retention và cache owner. |
| **C — Network first install** | Download bundle trên mạng có điều kiện xác định | Kích thước tải, thời gian mạng, lỗi/retry và cache disk. |
| **D — Offline sau cache** | Ngắt mạng sau lần tải thành công theo thiết kế | Asset còn dùng được không, có request ngoài ý muốn không. |
| **E — Scene + NPC spawn** | Tải Scene có số NPC/Animator/Collider thực tế | CPU `Awake`/`OnEnable`, frame hitch, thời gian tới ready. |
| **F — 10 chu kỳ load/unload** | Lặp cùng Scene với cùng cấu hình, reset state theo kịch bản | Bộ nhớ sau mỗi vòng, handle còn sống, đối tượng bị giữ. |
| **G — Low memory/background** | Chuyển app sang nền rồi quay lại, thử thiết bị RAM thấp | Crash/OS kill, texture phục hồi, chính sách tải lại. |
| **H — Nhiều asset cùng tải** | Mở inventory/đổi skin khi Scene vẫn chạy | Độ trễ UI, spike CPU/GPU, peak do giữ hai bộ asset cùng lúc. |
| **I — PC vs mobile** | Cùng nội dung nhưng compression/platform override khác | Footprint, load time, quality và nguyên nhân khác biệt. |
| **J — Release build** | Chạy bản tương đương phát hành trên máy đích | Xác nhận tối ưu có tác dụng ngoài Development Build. |

Với chỉ số thời gian, lấy **nhiều lượt đo** và báo median (P50), P95 hoặc kết quả xấu nhất cùng số mẫu; nếu chỉ có 3 lượt, không nên dùng P95 như bằng chứng thống kê mạnh. Khi so A/B, giữ cùng máy và điều kiện nhiệt/nguồn điện; thay **một yếu tố mỗi lần**.

### Ứng xử khi hệ điều hành báo thiếu bộ nhớ

Unity có `Application.lowMemory` để ứng dụng có thể nhận cảnh báo ở những nền tảng hỗ trợ:

```csharp
using UnityEngine;

public sealed class LowMemoryObserver : MonoBehaviour
{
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
        Debug.LogWarning("Thiết bị báo áp lực bộ nhớ.");
        // Báo cho resource manager: giảm cache tùy chọn,
        // bỏ preview hoặc nội dung không còn cần.
        // Không Destroy tài nguyên gameplay vẫn đang sử dụng.
    }
}
```

Cảnh báo có thể đến muộn hoặc không được gửi trong mọi tình huống, **không phải bảo đảm cứu ứng dụng khỏi OS kill**. Quy hoạch peak memory ngay từ thiết kế nội dung quan trọng hơn việc chờ event này rồi mới dọn.

## 12. Bài tập vận dụng

Một game Unity dùng Addressables để nạp Scene gameplay gồm **40 enemy Prefab**, texture môi trường và audio thoại. Trên máy Android thử, nhóm thấy `LoadSceneAsync` hoàn tất sau **0,7 giây**, nhưng màn hình chỉ điều khiển được sau **1,4 giây**; Memory Profiler ghi baseline **350 MiB**, peak **620 MiB**, steady **500 MiB** và post-unload **395 MiB**. Khi tải cùng Scene lần thứ hai, thời gian operation giảm xuống **0,25 giây**, nhưng sau 10 lần load/unload số liệu post-unload tăng đều thêm khoảng **12 MiB mỗi vòng**.

**Yêu cầu:**

1. Chỉ ra vì sao operation hoàn thành ở 0,7 giây chưa phải thời điểm gameplay ready; đề xuất các điều kiện sẵn sàng cần đo.
2. Tính mức tăng peak, steady và post-unload lần đầu so với baseline.
3. Giải thích vì sao warm load nhanh hơn cold load và những yếu tố cache cần kiểm soát.
4. Đề xuất hai phép đo bằng CPU Timeline để tìm nguyên nhân chênh **0,7 giây** giữa operation completion và interactive.
5. Nêu quy trình điều tra phần bộ nhớ tăng **12 MiB mỗi vòng**: kiểm tra handle, Prefab instance, event, pool, snapshot reference và các counter OS.
6. Thiết kế ca thử trên PC và Android thấp cấu hình, có so sánh Development Build với build phát hành.

### Tự đối chiếu

- Chênh `1,4 − 0,7 = 0,7 giây` có thể nằm ở spawn, binding, initialize gameplay hoặc frame render; cần đo theo milestone, không mặc định do tải dữ liệu chậm.
- Peak tăng `620 − 350 = 270 MiB`; steady tăng `500 − 350 = 150 MiB`; post-unload đầu tiên còn hơn baseline `395 − 350 = 45 MiB`.
- Warm load nhanh có thể do asset/bundle/OS disk cache hoặc hệ thống đã khởi tạo; không suy rằng mọi lượt sau đều nhanh khi app khởi động lạnh thật.
- Xu hướng tăng thêm **khoảng 12 MiB sau mỗi vòng** đáng nghi, nhưng cần snapshot so loại đối tượng và reference để khẳng định leak; có thể là cache/pool tăng đến một mức ổn định. Sau 10 vòng, phải ghi cụ thể số đo từng lượt chứ không phán từ hai mốc.
- Nếu dùng `Addressables.InstantiateAsync`, phải release instance/handle theo cơ chế tương ứng; nếu manager còn giữ enemy, subtitle hoặc texture, cần dọn reference và chỉ giải phóng khi không còn người dùng.

## 13. Checklist trước khi chốt bản phát hành

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Đã định nghĩa rõ “load xong” và “chơi được” chưa? | Có mốc request, activation, interactive; không chỉ thời gian API hoàn tất. |
| Đã phân biệt cold/warm và network/local chưa? | Có quy trình cache rõ, số lượt và trạng thái thiết bị. |
| Đã đo peak, steady, post-unload chưa? | Có timeline bộ nhớ và snapshot/reference, không dựa một số tổng. |
| Có kiểm soát Addressables/AssetBundle handle không? | Owner, release, lifetime Prefab/Scene và dependency rõ. |
| Có đo frame hitch khi Instantiate/Activate chưa? | Có CPU Timeline và mốc gameplay ready trên Player build. |
| Có so với footprint OS/GPU không? | Hiểu sự khác nhau giữa Unity allocator, managed heap, GPU và tiến trình. |
| Đã thử nhiều chu kỳ unload/reload chưa? | Không tăng bộ nhớ không kiểm soát hoặc còn reference sai. |
| Thiết bị thấp nhất và release build đã được đo chưa? | Có ngân sách riêng, nhiệt/điện/nền tảng và dữ liệu thực tế. |

**Ghi nhớ:** tối ưu tải tài nguyên không chỉ là làm `LoadAssetAsync` trả về sớm hơn. Một hệ thống ổn định cần **đo thời gian tới khi người chơi thực sự tương tác**, giữ **peak memory** trong ngân sách thiết bị, quản lý **reference/handle** đúng vòng đời và hiểu sự khác biệt giữa **cache có chủ đích** với **rò rỉ**. Khi ghi mốc nhất quán và quan sát bằng Profiler trên bản build thật, các quyết định về preload, streaming, texture, Prefab và Scene mới có cơ sở định lượng.
