# Tối ưu thời gian khởi động, shader warmup và tải lần đầu

> **Chương:** Bộ nhớ và tải  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Người chơi mở game, nhìn màn hình đen ba giây, chờ logo, rồi chờ thêm ở màn hình loading. Khi vào trận đầu tiên, một vụ nổ xuất hiện và hình ảnh khựng trong khoảnh khắc. Trên máy phát triển, hiệu ứng đó đã chạy nhiều lần nên không còn giật; trên điện thoại mới cài game, nó lại xuất hiện ngay cú đánh đầu tiên.

Có **hai nhóm vấn đề khác nhau**. Thời gian từ mở ứng dụng đến lúc người chơi **có thể tương tác** là vấn đề **startup/loading**. Khựng khi một shader, prefab, texture hoặc animation được sử dụng lần đầu là vấn đề **first-use hitch**. Một cách “tối ưu” thiếu đo lường có thể chỉ chuyển khựng từ gameplay sang màn hình loading, làm thời gian vào game dài hơn nhưng không giảm tổng chi phí.

Bài học này hướng dẫn xây **timeline khởi động**, chọn dữ liệu cần tải sớm, chuẩn bị shader variants một cách có giới hạn, tải scene bất đồng bộ và kiểm chứng bằng **Unity Profiler/Memory Profiler trên Development Build của thiết bị đích**. Ví dụ dùng MonoBehaviour và URP làm bối cảnh chính, nhưng nguyên tắc phân tách chi phí vẫn áp dụng cho Built-in Render Pipeline và HDRP với API/cấu hình tương ứng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cold launch**, **warm launch**, **thời gian tới khung hình đầu**, **thời gian tới tương tác** và **lần đầu xuất hiện hiệu ứng**.
2. Liệt kê những loại công việc xảy ra khi khởi động: native/engine initialization, plugin, scene load, asset load/decompression, shader/graphics pipeline preparation và MonoBehaviour lifecycle.
3. Đặt ngân sách cho từng giai đoạn thay vì báo cáo duy nhất một con số “loading”.
4. Phân biệt **Shader**, **shader keyword/variant**, **ShaderVariantCollection**, **shader stripping** và việc driver tạo graphics pipeline state.
5. Biết khi nào `ShaderVariantCollection.WarmUp()` hữu ích và vì sao nó **không bảo đảm** loại mọi khựng shader trên mọi graphics API.
6. Thiết kế một **Bootstrap scene** nhẹ, nạp trước tài nguyên thiết yếu, warm up nhóm shader nhỏ rồi gọi `SceneManager.LoadSceneAsync`.
7. Giải thích vòng đời handle/ref-count khi dùng **Addressables**, sự khác nhau giữa preload dữ liệu và khởi tạo instance GameObject.
8. Đo **time to interactive**, first-use spike và **peak memory** để nhận diện đánh đổi giữa startup và trải nghiệm gameplay.
9. Thu profile trên thiết bị thật, lập thử nghiệm A/B kiểm soát shader cache, thermal state và cấu hình build.
10. Xây checklist kiểm chứng trước khi phát hành mà không tùy tiện tải toàn bộ asset vào RAM.

## 2. Định nghĩa thời gian khởi động cho đúng

### 2.1. Bốn mốc thời gian nên tách riêng

```mermaid
flowchart LR
    A["Người dùng mở ứng dụng"] --> B["OS/native & Unity engine init"]
    B --> C["Unity Splash / Bootstrap scene"]
    C --> D["Tải dữ liệu tối thiểu, warmup cần thiết"]
    D --> E["Gameplay scene kích hoạt"]
    E --> F["Điều khiển đầu tiên nhận input"]
    F --> G["VFX/Enemy/UI đặc biệt xuất hiện lần đầu"]
```

| Mốc | Định nghĩa thực tế | Phương pháp đo phù hợp |
| --- | --- | --- |
| **Launch → first visible frame** | Từ yêu cầu mở ứng dụng đến lúc có hình ảnh đầu tiên hữu ích. | OS/platform startup trace, video tốc độ cao hoặc công cụ hiệu năng nền tảng. |
| **Unity bootstrap duration** | Từ khi mã quản lý startup trong Unity bắt đầu đến lúc hoàn tất phần bootstrap. | `Time.realtimeSinceStartupAsDouble` / `Stopwatch` / Profiler markers với điểm bắt đầu rõ. |
| **Time to Interactive (TTI)** | Người chơi có thể nhận input và thực hiện hành động đầu tiên có ý nghĩa. | Mốc readiness của game + trace ngoài nếu cần tính từ app launch. |
| **First-use hitch** | Frame bị kéo dài khi lần đầu dùng VFX, material, UI, audio hoặc asset nào đó. | CPU/GPU Profiler Timeline, frame time/p95, log event marker. |

**Không được đồng nhất** thời điểm `MonoBehaviour.Awake()` của Bootstrap với thời điểm người dùng chạm biểu tượng ứng dụng. Trước khi Unity gọi Awake, OS, native plugin và Unity engine có thể đã tiêu tốn thời gian. Code C# chạy trong scene chỉ đo được **đoạn nó quan sát**, không đo chính xác phần native startup trước đó.

### 2.2. Cold, warm và lần đầu cài đặt

- **Cold launch:** ứng dụng được khởi chạy sau khi process không còn hoạt động; một số cache của OS/driver vẫn có thể còn, tùy thiết bị.
- **Warm launch/resume:** ứng dụng hoặc một phần tài nguyên còn trong bộ nhớ/cached; kết quả thường nhanh hơn.
- **Fresh install / fresh graphics cache:** lần chạy trên thiết bị chưa có cache liên quan, có thể phát sinh thêm tải/compile. “Force stop” ứng dụng **không bảo đảm** xóa toàn bộ shader/driver cache.
- **First use within session:** ngay cả khi app đã mở, prefab/VFX hoặc shader variant chưa dùng có thể gây khựng lần đầu.

Một báo cáo nghiêm túc phải ghi **điều kiện khởi chạy**. Không so một lượt cold launch trên thiết bị A với warm resume trên thiết bị B rồi kết luận bản code B nhanh hơn.

### 2.3. Hai mục tiêu có thể xung đột

| Mục tiêu | Thao tác thường giúp | Có thể gây tác dụng phụ |
| --- | --- | --- |
| Vào menu đầu tiên nhanh | Đẩy tải dữ liệu của level sang giai đoạn sau. | Tải đầu trận lâu hoặc hitch khi tương tác. |
| Gameplay đầu tiên không giật | Preload critical assets và warmup shader/material cần dùng. | TTI dài hơn, RAM/VRAM peak cao hơn. |
| RAM thấp | Release asset không dùng, stream theo vùng. | Phải load/decode lại, tăng latency/hitch. |
| Chuyển scene mượt | Load bất đồng bộ và chia nhỏ khởi tạo. | Phức tạp về trạng thái/ownership và thời điểm kích hoạt. |

**Quy tắc tối ưu:** định nghĩa yêu cầu trải nghiệm trước. Ví dụ “vào menu trong thời gian chấp nhận được” và “không có spike quá ngưỡng khi đòn đầu tiên xuất hiện” là **hai tiêu chí riêng**. Không đạt mục tiêu thứ nhất bằng cách âm thầm làm xấu mục tiêu thứ hai.

## 3. Những tác vụ thường làm khởi động chậm

### 3.1. Bản đồ nguyên nhân

| Tác vụ | Triệu chứng | Chỗ kiểm tra |
| --- | --- | --- |
| Native/engine initialization | Màn đen trước khi script startup có log. | OS startup trace, Xcode Instruments, Android Perfetto/trace. |
| SDK/analytics/ads initialization | Startup có bước chờ network hoặc plugin làm việc nặng. | Native/plugin markers, log giai đoạn, tách critical khỏi optional. |
| Scene đầu quá nặng | Awake/OnEnable/Start nhiều object cùng chạy, load chậm. | CPU Timeline, scene hierarchy, số object/components. |
| Instantiate prefab hàng loạt | Spike CPU khi các GameObject/component được khởi tạo. | CPU Usage, markers quanh Instantiate, Awake/OnEnable. |
| Load/decompress asset | Disk I/O, managed/native allocations, texture/audio decode. | Loading/Memory/CPU modules và platform I/O tools. |
| Upload texture/mesh lên GPU | Khựng lúc renderer hoặc texture dùng lần đầu. | GPU/CPU Timeline, graphics tools; đo riêng lần đầu render. |
| Shader variant/PSO first use | Hiệu ứng đầu tiên khựng, lần hai mượt. | GPU capture, shader/pipeline logs, thử warmup trước first draw. |
| Resources/Addressables catalog | Chờ initialize, tìm location, tải bundle/remote content. | Đo initialize, download, dependency load riêng. |
| GC hoặc logging dày | Spike khi tạo nhiều string/list hoặc log hàng loạt. | GC.Alloc, GC.Collect, CPU Timeline. |

Không mặc định lỗi “shader compile” cho mọi cú khựng lần đầu. Một prefab VFX có thể khởi tạo ParticleSystem, tải texture, cấp phát buffer GPU, chạy Animator và phát audio cùng lúc. Phải **cô lập từng nhóm** trước khi quy nguyên nhân.

### 3.2. Khi nào scene đầu nên nhỏ?

Một **Bootstrap scene** chỉ nên có những thứ cần cho điểm bắt đầu:

- Game bootstrap controller và loading UI tối giản;
- các service tối quan trọng như cấu hình người chơi hoặc phiên chơi;
- một tập tài nguyên cần thiết **trước tương tác đầu tiên**;
- cơ chế chuyển sang scene kế tiếp.

Không tự thêm toàn bộ Character prefabs, full inventory icon atlas, shader variants của mọi biome hay toàn bộ AudioClips chỉ vì chúng có thể được dùng **sau vài giờ chơi**. Một bootstrap quá lớn thường chính là nguồn startup chậm.

## 4. Shader warmup thực chất làm gì?

### 4.1. Shader và shader variant

Một Shader trong Unity có thể có nhiều biến thể được xác định bởi **keywords**, renderer features, lighting/shadow options và cấu hình build. Ví dụ một material có thể dùng các trạng thái khác nhau:

- Có/không additional lights;
- nhận bóng hoặc không;
- normal map;
- alpha clipping;
- fog;
- các đường render khác nhau tùy pipeline.

Mỗi tổ hợp có thể dẫn tới **variant** khác. Số tổ hợp tiềm năng có thể rất lớn; Unity/pipeline build thường có cơ chế **shader variant stripping** để loại biến thể không cần. Nhưng nếu strip một variant thực sự cần ở runtime, hiệu ứng có thể hiển thị sai hoặc fallback; warmup không “phát minh lại” variant đã bị loại khỏi build.

### 4.2. Ba lớp chi phí không đồng nghĩa

| Lớp | Có thể xảy ra khi nào? | Ghi chú |
| --- | --- | --- |
| Shader asset/variant trong build | Build time và lúc tải dữ liệu tương ứng. | Stripping và collection ảnh hưởng tập dữ liệu. |
| CPU/driver compile, chuẩn bị mã GPU | Startup/warmup hoặc first use. | Phụ thuộc graphics API và cache. |
| Graphics pipeline state / material state / resource setup | Có thể xảy ra tại first draw của cách phối hợp render state. | Không phải mọi PSO đều được bảo đảm chuẩn bị bởi một lệnh warmup shader. |

Vì vậy, `ShaderVariantCollection.WarmUp()` có thể hữu ích để chuẩn bị các variant trong collection, nhưng **không cam kết mọi graphics pipeline state, texture upload hoặc graphics driver work đã hoàn tất**. Trong một số phiên bản Unity/graphics API, việc chuẩn bị pipeline đầy đủ cần workflow/công cụ bổ sung tương ứng.

**Đừng đánh đồng “warmup đã chạy” với “first draw chắc chắn không hitch”.** Kết quả phải được kiểm chứng trên **thiết bị và Graphics API** thật.

### 4.3. ShaderVariantCollection là gì?

`ShaderVariantCollection` (SVC) là asset chứa một danh sách các shader variant dự định chuẩn bị. Bạn có thể:

1. Thu thập biến thể **thực sự xuất hiện ở cảnh quan trọng** bằng workflow/Shader Variant Collection phù hợp phiên bản Unity;
2. Kiểm tra collection không chứa quá nhiều shader/keywords không liên quan;
3. Gán SVC vào Bootstrap controller;
4. Gọi `WarmUp()` khi người chơi đang ở một giai đoạn loading có chủ đích;
5. Đo lại spike ở lần đầu hiệu ứng render.

Các mục **Graphics Settings → Shader Preloading**, trình tạo SVC hoặc API thu collection có thể khác giữa các phiên bản Unity/URP. Không sao chép một file SVC từ render pipeline khác rồi giả định mọi variant trong đó đều phù hợp với player đang build.

### 4.4. Vì sao không WarmUpAllShaders mặc định?

Unity có `Shader.WarmupAllShaders()` trong các phiên bản hỗ trợ API, nhưng warmup mọi shader/variant liên quan có thể:

- làm **startup chậm mạnh**;
- tiêu tốn CPU/driver và bộ nhớ;
- cố xử lý rất nhiều variant không bao giờ được dùng trong scene đầu;
- vẫn không loại tất cả first-use GPU/PSO hitch trên mọi graphics API.

Mục tiêu của bài là **nhóm shader thiết yếu**, không phải warmup toàn bộ catalogue shader của dự án.

### 4.5. Warmup có thể tự tạo khựng

`ShaderVariantCollection.WarmUp()` là lời gọi thực hiện công việc có thể **đồng bộ và tốn thời gian** trong phiên bản/driver đang chạy. Bọc nó trong một coroutine **không biến công việc nội tại thành background job**.

Ví dụ:

```csharp
foreach (ShaderVariantCollection collection in collections)
{
    collection.WarmUp(); // Lời gọi này có thể block một frame.
    yield return null;   // Chỉ chia giữa các collection.
}
```

`yield return null` giúp **chèn frame giữa hai collection**, nhưng nếu **một collection rất lớn**, frame chứa `WarmUp()` vẫn có thể khựng đáng kể. Khi điều đó xảy ra, chia SVC theo nhóm nhỏ hơn hoặc điều chỉnh workflow warmup theo API/graphics backend được hỗ trợ; không gắn nhãn “async” cho một thao tác đồng bộ.

## 5. Tải trước tài nguyên gì, vào lúc nào?

### 5.1. Phân loại theo thời điểm cần

Một phân nhóm hữu ích:

| Nhóm | Ví dụ | Chính sách thường hợp lý |
| --- | --- | --- |
| **Bắt buộc để vào menu** | Font menu, nút chính, dữ liệu ngôn ngữ hiện tại, cấu hình profile tối thiểu. | Load trong bootstrap, giữ nhỏ. |
| **Bắt buộc cho gameplay đầu** | HUD, Player prefab, hit VFX đầu tiên, clip click/attack phổ biến. | Preload trước khi cho phép hành động dùng chúng. |
| **Có thể cần sau vài phút** | Boss, biome thứ hai, skin hiếm, cutscene. | Lazy load hoặc preload theo dự báo/đường đi. |
| **Tùy chọn** | Hình nền sự kiện, thư viện cosmetic, gói ngôn ngữ khác. | Tải khi cần, tránh chặn TTI. |

**Critical path** là chuỗi công việc mà nếu chưa xong thì người chơi chưa thể có tương tác hữu ích. Chỉ nên đặt công việc thật sự cần vào critical path. Mọi tác vụ khác nên được trì hoãn hoặc thực hiện theo lịch an toàn sau khi trải nghiệm đã bắt đầu.

### 5.2. Load asset khác Instantiate

Giả sử bạn đã gọi async load cho một prefab Enemy:

- **Load prefab asset:** đưa asset và dependencies vào trạng thái có thể dùng theo hệ asset.
- **Instantiate:** tạo GameObject/components trong scene; chạy một số lifecycle methods, có thể cấp phát managed/native memory.
- **First render:** renderer và driver có thể chuẩn bị GPU resources/shader state lần đầu.
- **First audio/animation:** còn có chi phí decoder, Animator state, v.v.

Vì vậy preload prefab thành công **không bảo đảm** cú Instantiate/first draw không tạo spike. Nếu gameplay cho phép, bạn có thể **pre-instantiate vài instance vào pool**, giữ chúng inactive rồi kích hoạt trong trận; nhớ đo chi phí prewarm, RAM và side effects của `Awake/OnEnable`.

### 5.3. Addressables, Resources và AssetBundle khác nhau

| Cách | Điểm mạnh | Rủi ro cần quản lý |
| --- | --- | --- |
| **Serialized reference** | Đơn giản, không cần key lookup runtime. | Asset/dependencies được kéo vào dependency graph của scene/prefab. |
| **Resources.LoadAsync** | API đơn giản cho demo, không bắt buộc thêm package. | Resources dễ phình build và gây khó kiểm soát vòng đời/nội dung quy mô lớn. |
| **AssetBundle.LoadAssetAsync** | Quản lý bundle cụ thể, linh hoạt phân phối. | Dependencies, Unload, version và ref ownership do bạn kiểm soát. |
| **Addressables.LoadAssetAsync** | Quản lý key/location/dependencies và handles, hỗ trợ local/remote. | Initialize/download, catalog, reference counting, release và thời điểm có thể unload. |

Bài không yêu cầu chuyển toàn bộ dự án sang Addressables chỉ để tối ưu startup. Dùng hệ đang phù hợp rồi **đo đúng đoạn initialize, load, instantiate và unload**.

## 6. Thiết kế scene Bootstrap và các giai đoạn tải

### 6.1. Cấu trúc scene minh họa

```text
Assets/
├── Scenes/
│   ├── 00_Bootstrap.unity
│   └── 01_Gameplay.unity
├── Shaders/
│   ├── SVC_FirstSceneEffects.shadervariants
│   └── SVC_FirstCombatEffects.shadervariants
├── Scripts/
│   └── StartupFlowController.cs
└── UI/
    └── LoadingCanvas.prefab
```

Đây là **cấu trúc gợi ý**, không phải danh sách file được tạo tự động khi học. Các tên SVC chỉ minh họa, bạn cần tạo collection đúng shader/variants của project.

Trong `00_Bootstrap`:

- Một GameObject root `BootstrapRoot` có `StartupFlowController`;
- loading Canvas nhỏ được đặt dưới root đó;
- danh sách các SVC nhỏ, đúng nhu cầu gameplay đầu;
- trường tên scene tiếp theo `01_Gameplay`.

Đưa hai scene vào **Build Profiles/Build Settings scene list**, và đặt `00_Bootstrap` làm scene đầu. Kiểm tra Unity version đang dùng biết tên scene build theo tên hoặc đường dẫn asset tương ứng.

### 6.2. Các pha rõ ràng

```mermaid
stateDiagram-v2
    [*] --> BootVisible: Awake / Start
    BootVisible --> WarmupCritical: Kiểm tra scene và dữ liệu
    WarmupCritical --> LoadingScene: SVC nhóm quan trọng xong
    LoadingScene --> SceneReady: LoadSceneAsync hoàn tất
    SceneReady --> Interactive: Gameplay báo đã sẵn sàng
    Interactive --> [*]: Boot UI được gỡ
```

Cần phân biệt **scene đã được activate** với **gameplay có thể tương tác**. Unity có thể hoàn tất `LoadSceneAsync` nhưng các hệ AI, Addressables dependencies hoặc UI setup riêng của game vẫn chưa sẵn. Trong sản phẩm thật, một **Readiness Gate** có thể chờ các service quan trọng gửi tín hiệu hoàn tất trước khi mở input.

Bài mẫu dùng `LoadSceneAsync` làm ranh giới gần đúng của pha chuyển scene; phần mở rộng Readiness Gate sẽ được mô tả sau.

## 7. Script 1 — StartupFlowController.cs

Tạo `Assets/Scripts/StartupFlowController.cs`, gắn lên GameObject root trong `00_Bootstrap`. Script này dùng **UnityEngine/SceneManager/ProfilerMarker**, không phụ thuộc Addressables và không sửa asset trong Editor.

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.SceneManagement;
using Unity.Profiling;

public sealed class StartupFlowController : MonoBehaviour
{
    private static readonly ProfilerMarker WarmupMarker =
        new ProfilerMarker("GAME_UNITY.ShaderWarmup");

    private static readonly ProfilerMarker BootstrapMarker =
        new ProfilerMarker("GAME_UNITY.BootstrapSetup");

    [Header("Boot flow")]
    [SerializeField] private string gameplaySceneName =
        "01_Gameplay";

    [SerializeField] private CanvasGroup loadingCanvas;

    [Header("Critical shader collections only")]
    [SerializeField] private bool enableShaderWarmup = true;

    [SerializeField]
    private ShaderVariantCollection[] criticalCollections =
        new ShaderVariantCollection[0];

    // Chỉ để UI có thể đọc nếu được nối thêm.
    public float Progress01 { get; private set; }
    public string CurrentPhase { get; private set; }

    private double managedStartTime;
    private bool started;

    private void Awake()
    {
        managedStartTime = Time.realtimeSinceStartupAsDouble;

        // Root sống qua LoadSceneMode.Single cho tới khi scene mới xong.
        DontDestroyOnLoad(gameObject);

        using (BootstrapMarker.Auto())
        {
            CurrentPhase = "Bootstrap";

            if (loadingCanvas != null)
            {
                loadingCanvas.alpha = 1f;
                loadingCanvas.interactable = false;
                loadingCanvas.blocksRaycasts = true;
            }
        }
    }

    private IEnumerator Start()
    {
        if (started)
            yield break;

        started = true;

        if (string.IsNullOrWhiteSpace(gameplaySceneName) ||
            !Application.CanStreamedLevelBeLoaded(
                gameplaySceneName))
        {
            Debug.LogError(
                "Scene gameplay chưa có trong build scene list: "
                + gameplaySceneName,
                this
            );
            yield break;
        }

        CurrentPhase = "Preparing critical shaders";
        Progress01 = 0.05f;

        if (enableShaderWarmup && criticalCollections != null)
        {
            for (int i = 0; i < criticalCollections.Length; i++)
            {
                ShaderVariantCollection collection =
                    criticalCollections[i];

                if (collection != null)
                {
                    // Chỉ profile lời gọi đồng bộ này.
                    // Không để marker scope kéo qua yield.
                    using (WarmupMarker.Auto())
                    {
                        collection.WarmUp();
                    }
                }

                // Cho player vẽ frame giữa các collection.
                Progress01 = 0.05f + 0.20f *
                    (i + 1f) / criticalCollections.Length;

                yield return null;
            }
        }

        CurrentPhase = "Loading gameplay scene";
        Progress01 = 0.25f;

        AsyncOperation operation =
            SceneManager.LoadSceneAsync(
                gameplaySceneName,
                LoadSceneMode.Single
            );

        if (operation == null)
        {
            Debug.LogError(
                "LoadSceneAsync không khởi tạo được.", this
            );
            yield break;
        }

        while (!operation.isDone)
        {
            // progress của Unity chỉ là tiến độ tải tương đối,
            // không phải thời gian còn lại chính xác.
            float normalized = Mathf.Clamp01(
                operation.progress / 0.9f
            );

            Progress01 = 0.25f + 0.75f * normalized;
            yield return null;
        }

        Progress01 = 1f;
        CurrentPhase = "Scene activated";

        double elapsed =
            Time.realtimeSinceStartupAsDouble -
            managedStartTime;

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log(
            "GAME_UNITY managed bootstrap duration: "
            + elapsed.ToString("F3")
            + " s (không gồm OS/native startup trước Awake)",
            this
        );
#endif

        // Đây chưa phải đo "app icon -> TTI" trọn vẹn.
        // Khi gameplay có readiness riêng, chờ signal trước.
        Destroy(gameObject);
    }
}
```

### 7.1. Những điều script đo đúng và chưa đo

`Time.realtimeSinceStartupAsDouble` không bị ảnh hưởng bởi `Time.timeScale` theo cách đồng hồ game thông thường. Thời gian ghi từ `Awake` đến khi scene load xong hữu ích để so **pha managed bootstrap**, nhưng **không bao gồm** native startup trước Awake hay thời gian Player ở menu khi Unity chưa tạo scene.

Script chỉ báo một mốc **Scene activated**. Với game có hệ gameplay readiness riêng, cần đánh dấu một mốc khác khi Player/HUD/Input/critical assets **thật sự sẵn sàng**. Nếu khai báo TTI mà không kiểm chứng input hoạt động, bạn đang đo sai đại lượng.

### 7.2. Vì sao marker chỉ bao quanh lệnh đồng bộ?

`ProfilerMarker.Auto()` quản lý một scope CPU. Mỗi `WarmUp()` được đánh dấu riêng; `yield return null` nằm **ngoài scope**. Không nên giữ marker mở qua nhiều frame/coroutine yield, vì marker dành cho đoạn thực thi CPU có ranh giới xác định.

Việc `LoadSceneAsync` tiến triển qua các frame được quan sát bằng module **Loading/CPU/Memory** và timeline tổng; chỉ bọc lệnh khởi tạo load trong một marker không đo toàn bộ công việc load bất đồng bộ.

### 7.3. Vì sao progress bar không chứng minh đã tối ưu?

`Progress01` là tiến độ **tương đối được thiết kế cho UI**:

- 5–25% dành cho nhóm warmup;
- 25–100% cho scene load.

Hai giai đoạn có **thời gian thực tế khác nhau**; vì vậy progress bar có thể đứng lâu tại một tỷ lệ dù loader vẫn hoạt động. **Không coi Progress01 là số đo GPU/CPU**, cũng không dùng nó để nội suy “còn 2 giây”.

Nếu muốn chỉ báo tiến độ cho nhiều Addressables operations, dùng báo cáo tiến độ thích hợp của từng handle và trọng số dựa trên dữ liệu thật, nhưng vẫn phải cảnh báo rằng phần final activation/upload có thể không tuyến tính.

### 7.4. Quy tắc về DontDestroyOnLoad và cleanup

`DontDestroyOnLoad(gameObject)` chỉ cần để Bootstrap root/loading UI sống qua `LoadSceneAsync(LoadSceneMode.Single)`. Khi scene mới hoàn tất, ví dụ gọi `Destroy(gameObject)` để không giữ loading Canvas và references SVC không cần thiết qua suốt phiên chơi.

Nếu project có một **AppServices** persistent khác, đừng để nó là child của Bootstrap root bị Destroy. Di chuyển service đó thành root persistent riêng hoặc chọn ownership phù hợp.

**Không đưa cả Player gameplay vào Bootstrap root**, vì dễ tạo duplicate khi nạp scene 01_Gameplay, kéo theo audio listener, event subscriptions và tài nguyên giữ ngoài dự kiến.

### 7.5. Mở rộng bằng readiness gate

Một hợp đồng dễ kiểm thử:

```text
SceneManager.LoadSceneAsync -> Scene activated
Critical HUD ready          -> HUDReady
Player/Camera ready         -> PlayerReady
Critical sound/VFX ready    -> ContentReady
All three ready             -> Enable Input, hide loading
```

Hệ thống scene gameplay nên **tự phát tín hiệu ready** sau khi các dependency quan trọng đã đủ. Không chỉ dùng một `yield return new WaitForSeconds(2f)` để đoán rằng loading đã hoàn tất; trên thiết bị chậm, 2 giây có thể không đủ, còn trên máy nhanh sẽ làm người chơi chờ thừa.

## 8. Preload tài nguyên lần đầu bằng Addressables

### 8.1. Vì sao preload qua asset handle?

Với Asset có thể gọi bằng Addressables, ta cần phân biệt:

1. **Initialize/resolve key/location**;
2. **Download dependencies**, nếu nội dung nằm remote và chưa cache;
3. **LoadAssetAsync**, đưa dữ liệu vào trạng thái sử dụng được;
4. **InstantiateAsync** hoặc Instantiate prefab tạo object;
5. **First render/first playback** sử dụng những hệ thống/driver cần thiết;
6. **Release handles** và dọn instances theo vòng đời.

Nếu đo mọi thứ thành một “thời gian Addressables”, bạn sẽ không biết nút cổ chai nằm ở mạng, bundle decompression, instantiate hay shader.

### 8.2. Mẫu code handle ownership

Ví dụ này dùng package Addressables; **không chép vào project không cài `com.unity.addressables`**. Minh họa một service giữ prefab VFX đầu tiên trong memory từ lúc preload đến lúc hết sử dụng:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class FirstHitFxProvider : MonoBehaviour
{
    [SerializeField] private string fxAddress = "fx_first_hit";

    private AsyncOperationHandle<GameObject> prefabHandle;
    private bool ownsHandle;

    private IEnumerator Start()
    {
        // Demo: chạy trước khi first hit được phép xuất hiện.
        prefabHandle =
            Addressables.LoadAssetAsync<GameObject>(fxAddress);

        ownsHandle = true;

        yield return prefabHandle;

        if (prefabHandle.Status !=
            AsyncOperationStatus.Succeeded)
        {
            Debug.LogError(
                "Không tải được first-hit VFX: "
                + fxAddress,
                this
            );

            Addressables.Release(prefabHandle);
            ownsHandle = false;
        }
    }

    public GameObject Spawn(Vector3 position)
    {
        if (!ownsHandle ||
            !prefabHandle.IsValid() ||
            prefabHandle.Status !=
                AsyncOperationStatus.Succeeded)
        {
            // Gameplay vẫn cần fallback khi asset chưa ready.
            return null;
        }

        return Instantiate(
            prefabHandle.Result,
            position,
            Quaternion.identity
        );
    }

    private void OnDestroy()
    {
        // Trước khi service biến mất, chính owner gameplay phải
        // hủy các instances đang sống và không còn dùng prefab.
        if (ownsHandle && prefabHandle.IsValid())
        {
            Addressables.Release(prefabHandle);
            ownsHandle = false;
        }
    }
}
```

**Hợp đồng quan trọng:** `Addressables.LoadAssetAsync<GameObject>` nạp prefab asset và dependencies; `Instantiate(prefabHandle.Result)` tạo bản sao bằng Unity API thường. **Handle của asset gốc phải được giữ** trong suốt thời gian các instance còn cần asset/dependencies đó. Chỉ release sau khi hệ gameplay đã hủy các instance liên quan và không còn người sử dụng khác theo thiết kế.

Mẫu ở trên để đơn giản hóa việc học **chưa tự theo dõi danh sách instances**. Trong production, cần owner chịu trách nhiệm hủy/fade VFX trước khi provider release, hoặc sử dụng workflow `Addressables.InstantiateAsync`/`Addressables.ReleaseInstance` với handle và ownership tương ứng. Đừng release handle ngay sau `LoadAssetAsync` rồi vẫn mong prefab/texture được giữ an toàn qua mọi lần spawn.

### 8.3. Khi nào không nên preload?

- Một boss VFX chỉ xuất hiện sau 20 phút;
- texture của biome chưa đi tới;
- audio clip có thể stream thay vì decompressed toàn bộ vào RAM;
- UI ngôn ngữ mà người dùng không chọn;
- shader variant chỉ phục vụ một quality preset/platform khác.

Nếu preload những thứ này ở màn boot, bạn vừa kéo dài TTI vừa tăng memory peak. Một **load hint/prefetch gần thời điểm cần** thường thích hợp hơn.

## 9. First-use hitch không chỉ là shader

### 9.1. Bảng chẩn đoán

| Khựng ở thời điểm | Nguyên nhân ứng viên | Phép thử cô lập |
| --- | --- | --- |
| VFX đầu tiên xuất hiện | Shader/PSO, texture upload, ParticleSystem initialization, instantiate. | Preload asset trước; đo marker Instantiate; thử SVC warmup riêng. |
| Enemy đầu tiên được tạo | Prefab dependencies, Awake/OnEnable, Animator/SkinnedMesh. | Đo CPU instantiate và first render; thử pool prewarm. |
| Trang inventory mở lần đầu | Font atlas/glyph, UXML/UI element build, texture/icon load. | Đo UI rebuild, lazy load icon và kích thước atlas. |
| Tiếng súng đầu tiên | AudioClip decompression/first playback, audio system setup. | Test clip import settings và preload audio data phù hợp. |
| Lần đầu đổi sang scene khác | Scene assets, shader variants, lighting/nav data, Addressables dependencies. | Profile scene transition và asset-loading timeline. |
| Lần đầu mở popup có text tiếng Việt | Font/glyph atlas hoặc layout rebuild. | Kiểm tra font fallback/glyph cache và UI Profiler. |

**Đừng gán mọi khựng cho shader** chỉ vì hiệu ứng lần hai không còn giật. Nhiều cache/lazy initialization khác cũng khiến lần đầu chậm hơn.

### 9.2. Tách preload, instantiate và first draw

Một phép thử có ba biến thể:

- **A — Baseline:** không preload, gọi Instantiate và bật VFX lần đầu trong gameplay;
- **B — Asset preload only:** nạp trước prefab/dependencies nhưng chỉ Instantiate khi cần;
- **C — Asset preload + instance prewarm:** tạo sẵn vài instance trong loading, giữ inactive, kích hoạt khi gameplay cần.

Nếu **B giảm spike**, loading asset là ứng viên. Nếu **C mới giảm spike**, vấn đề có thể nằm ở Instantiate, Awake/OnEnable hoặc cache/render setup khác. Nếu C vẫn giật đúng first draw, cần xem GPU resource/PSO, shader variant hoặc rendering path trên device.

**Lưu ý quan trọng:** đặt một prefab inactive trong pool không bảo đảm mọi shader pipeline được driver chuẩn bị. Muốn xác nhận, phải đo lần **render thực sự** trên thiết bị và dùng workflow graphics warmup đúng version.

### 9.3. First-use sau thay đổi quality level

Trong URP, đổi quality có thể đổi:

- URP Asset và renderer;
- render scale, HDR/MSAA;
- shadow cascades, soft shadows, additional lights;
- shader keywords/variants và render passes.

Vì vậy warmup ở quality **High** không nhất thiết chuẩn bị hết nhu cầu khi người chơi chuyển sang **Low** hoặc ngược lại. Tập SVC phải phù hợp **platform/quality path thực sự được build và chạy**. Đừng preload variants cho mọi tổ hợp nếu game chỉ có một quality profile trên thiết bị.

## 10. Tối ưu tải scene lần đầu

### 10.1. LoadSceneAsync giúp gì, không giúp gì?

`SceneManager.LoadSceneAsync` cho phép Unity tiến hành một phần công việc load qua nhiều frame và giúp bạn giữ một loading scene/UI hoạt động. Nhưng:

- nó **không bảo đảm mọi bước đều tránh spike**;
- activation scene, `Awake/OnEnable/Start` của lượng lớn object vẫn có thể tạo công việc đáng kể;
- dữ liệu/texture/shader upload có thể còn first-use cost sau khi scene kích hoạt;
- nếu main thread bận ở một giai đoạn đồng bộ, UI loading vẫn có thể đứng hình.

Đừng dùng “đã gọi LoadSceneAsync” như bằng chứng game không có loading hitch. Kiểm tra Timeline trong đoạn load **và** vài giây gameplay ngay sau activation.

### 10.2. Bẫy allowSceneActivation = false

Một mẫu hay gặp:

```csharp
AsyncOperation op =
    SceneManager.LoadSceneAsync("01_Gameplay");

op.allowSceneActivation = false;

// op.progress thường dừng gần 0.9 trước activation.
```

Điều này có thể dùng khi cần chờ người dùng bấm “Tiếp tục”, nhưng **khi một AsyncOperation scene-load đang bị giữ tại mốc sẵn sàng activation**, một số async operations khác có thể **không tiến triển** cho đến khi cho phép activation (theo cơ chế Unity). Nếu bạn đồng thời đợi một tác vụ khác phải hoàn tất trước khi `allowSceneActivation = true`, có thể gặp tình trạng chờ lẫn nhau.

**Mẫu đơn giản trong bài không tự giữ activation**. Với thiết kế cho phép chờ người dùng, hãy kiểm tra hoạt động của những async tasks khác và xác định thứ tự nạp trước khi đặt chặn.

### 10.3. Chia công việc khởi tạo nặng

Nếu một scene có 2.000 NPC và một script khởi tạo pathfinding cho tất cả ở `Awake`, cách tốt hơn thường là:

1. Tạo/tải object cần nhìn thấy đầu tiên;
2. phân tầng priority: Player/HUD/nearby NPC trước;
3. khởi tạo hệ ngoài màn hình sau khi tương tác đã sẵn sàng;
4. phân bổ công việc dài qua nhiều frame bằng một job queue với budget;
5. kiểm tra không có race condition khi gameplay truy cập một đối tượng chưa ready.

Chia công việc chỉ có ích nếu **logic có thể chạy từng phần**. Một lệnh đồng bộ rất nặng bên trong coroutine vẫn có thể khóa main thread.

### 10.4. Background loading và giới hạn của thread

Unity có những cơ chế background loading/decompression và `Application.backgroundLoadingPriority` cho phép tác động tới cách phân bổ một số công việc tải nền. Tuy vậy, không phải API UnityEngine nào cũng **thread-safe**, và nhiều bước khởi tạo GameObject/render resources vẫn cần main thread hoặc graphics thread.

**Đừng tự dùng `Task.Run` để gọi `Instantiate`, `GetComponent`, `SceneManager.LoadSceneAsync` hay chỉnh Material** từ thread phụ rồi kỳ vọng Unity chạy an toàn. Nếu cần xử lý dữ liệu C# thuần ở worker thread, tách phần đó khỏi thao tác Unity object và đưa kết quả về main thread theo kiến trúc có kiểm soát.

## 11. Memory: preloading luôn có giá

### 11.1. Ba con số cần theo dõi

| Chỉ số | Vì sao cần |
| --- | --- |
| **Peak memory during startup/transition** | Có thể cao hơn mức ổn định vì scene cũ + scene mới + tải dependencies + shader caches cùng tồn tại. |
| **Resident memory after interaction** | RAM/VRAM ứng dụng đang giữ khi người chơi bắt đầu chơi. |
| **Memory after scene unload** | Phát hiện asset/handle còn reference hoặc pool persistent giữ quá nhiều dữ liệu. |

Bằng cách preload cả hai biome trước khi vào scene đầu, có thể khiến TTI tăng 2 giây và memory peak tăng mạnh. Ngay cả khi gameplay đầu không giật, thiết bị RAM thấp có thể bị OS kill lúc load.

### 11.2. Reference count và vòng đời asset

Khi dùng Addressables:

- `LoadAssetAsync` tạo hoặc nhận handle cho một asset/dependency graph;
- giữ handle khi asset/dependencies còn được sử dụng;
- `Addressables.Release(handle)` khi không còn user;
- nếu dùng `InstantiateAsync`, quản lý instance/handle và `ReleaseInstance` phù hợp;
- release **quá sớm** có thể gây vấn đề khi instance vẫn dùng asset; release **quá muộn** giữ memory.

Khi dùng `Resources.LoadAsync` hoặc direct references, memory lifecycle khác Addressables. Không gọi `Resources.UnloadUnusedAssets` giữa gameplay nóng chỉ vì vừa Destroy một GameObject: việc dọn có thể tốn thời gian và phụ thuộc references còn sống. Cân nhắc thực hiện ở **scene transition/loading window** sau khi đã bỏ các reference không cần thiết.

### 11.3. Texture, audio và shader memory

Tải sớm một sprite atlas nhỏ thường khác hoàn toàn tải sớm texture 4K, vài phút nhạc decompressed và hàng nghìn shader variants.

Đo:

- kích thước texture, compression và mipmaps theo platform;
- audio import: Decompress On Load, Compressed In Memory hoặc Streaming;
- mesh data/Read-Write Enabled khi không cần CPU access;
- số prefab instances prewarmed và lượng managed/native allocations;
- shader/graphics pipeline caches theo công cụ platform khi có thể.

**Không tối ưu startup bằng cách preload mọi thứ rồi chỉ kiểm tra CPU time.** Peak RAM và bandwidth GPU có thể trở thành giới hạn mới.

## 12. Đo profile startup và first-use trên thiết bị đích

### 12.1. Development Build và profiler

1. Build **Development Build** trên Android/iOS/desktop với Unity version và render pipeline đúng target.
2. Bật **Autoconnect Profiler** khi khả dụng; chọn đúng **player trên thiết bị**.
3. **Không bật Deep Profiling mặc định** cho baseline startup, vì overhead có thể làm thời gian sai lệch.
4. Thu CPU Timeline/Loading, Memory, Rendering/GPU Usage khi platform hỗ trợ.
5. Quan sát `GAME_UNITY.ShaderWarmup` và `GAME_UNITY.BootstrapSetup` nếu marker xuất hiện trong khoảng capture.
6. Thu thêm lần **first VFX activation** và frame trước/sau event.
7. Lưu profile data cùng Unity version, build options, device/OS, quality, shader warmup config và thời gian đo.
8. So sánh với **release build** theo cùng kịch bản để kiểm chứng lợi ích thực.

**Giới hạn:** Profiler attach có thể bắt đầu **sau một phần native startup**; không coi số frame đầu Profiler nhìn thấy là toàn bộ cold-launch path. Muốn đo từ lúc bấm icon đến first visible frame, dùng OS/platform tracing, video hoặc timestamp ngoài game.

### 12.2. Android và iOS

- **Android:** có thể kết hợp Unity Profiler, Android Studio/Perfetto trace, logcat và GPU profiler phù hợp thiết bị/driver. Cần USB debugging và quyền truy cập theo cấu hình.
- **iOS:** Unity Profiler kết hợp Xcode Instruments/Metal tools, startup trace và thiết bị thật. Xcode/iOS signing và developer mode phải được cấu hình hợp lệ.
- **Desktop:** Unity Profiler kết hợp OS process tracing/graphics tools; giữ cùng GPU (iGPU/dGPU), fullscreen mode và driver khi so.

Nếu Unity GPU Profiler không hỗ trợ graphics API/hardware hiện có, ghi **“không có số liệu GPU”** và dùng platform tool; đừng điền giá trị đo từ máy Editor vào cột GPU của thiết bị.

### 12.3. Tách ba capture quan trọng

| Capture | Bắt đầu/kết thúc | Câu hỏi |
| --- | --- | --- |
| **A — Startup** | Từ khởi chạy ứng dụng đến mốc sẵn sàng theo nguồn đo có thể quan sát. | Phần nào nằm trên critical path đến TTI? |
| **B — First-use** | Vài frame trước/sau lần đầu xuất hiện VFX/Enemy/UI. | Spike đến từ instantiate, shader/PSO, texture, audio hay script? |
| **C — Steady-state** | Gameplay ổn định sau warm-up. | Việc preload/warmup có làm CPU/GPU steady-state tệ hơn hoặc RAM quá cao? |

Không gộp cả ba thành một “trung bình FPS”. Startup, first-use và steady-state có bản chất khác nhau.

### 12.4. Bảng đo mẫu

| Biến thể | Managed bootstrap (s) | TTI từ icon (s) | First-hit frame p95 (ms) | Peak memory (MB) | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| Baseline — không warmup | Đo | Đo ngoài/đồng bộ mốc | Đo | Đo | Xác nhận hit đầu tiên có spike hay không. |
| Chỉ SVC critical | Đo | Đo | Đo | Đo | Thời gian chuyển từ first use sang boot? |
| Chỉ preload prefab | Đo | Đo | Đo | Đo | Asset load có phải nguyên nhân? |
| SVC + preload | Đo | Đo | Đo | Đo | Hai kỹ thuật có cộng hiệu quả không? |
| SVC + preload + instance pool | Đo | Đo | Đo | Đo | RAM và thời gian boot tăng bao nhiêu? |

Dấu “Đo” là **ô cần thu dữ liệu thật**, không phải giá trị chưa điền có thể được coi là zero. Ghi thêm **cold/warm**, device, build mode, commit và trạng thái cache trong phần metadata.

## 13. Một ví dụ A/B có số liệu giả định

**Các số sau hoàn toàn là giả định để luyện quyết định; không phải kết quả đã profile thiết bị thật.**

| Phương án | TTI từ icon (s) | First hit frame (ms) | Peak memory (MB) |
| --- | ---: | ---: | ---: |
| **A — Không chuẩn bị trước** | 2,6 | 74 | 480 |
| **B — Warmup critical shader** | 3,0 | 39 | 500 |
| **C — Preload prefab/texture** | 2,9 | 48 | 530 |
| **D — Warmup + Preload** | 3,4 | 24 | 550 |

Diễn giải:

- B tăng TTI **0,4 giây** nhưng giảm first-hit frame **35 ms**; phù hợp khi ưu tiên tránh giật đầu trận, nếu thêm 0,4 giây chờ là chấp nhận được.
- C tăng TTI **0,3 giây** và peak memory **50 MB**; phải cân nhắc device RAM thấp.
- D cho first hit tốt nhất nhưng kéo dài TTI **0,8 giây** và peak memory tăng **70 MB**; không tự coi D là “tối ưu nhất”.
- Nếu giới hạn startup của sản phẩm là **3 giây**, D vi phạm; bạn có thể chuyển một phần warmup sang màn hình chuyển cảnh hoặc chuẩn bị sau khi người dùng vào menu.
- Phải đo lặp nhiều lượt, gồm cold launch/first install khi kiểm tra shader cache, trước khi kết luận.

Đừng cộng hiệu quả B và C một cách máy móc để suy D. Các cơ chế cache, file I/O, CPU/GPU concurrency và memory pressure có thể tương tác.

## 14. Những tình huống tối ưu sai thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Warmup xong nhưng vẫn hitch ở vụ nổ đầu | SVC thiếu variant, PSO/driver còn việc first draw, texture upload hoặc instantiate. | Profile vùng first use; kiểm tra SVC thực tế và graphics API. |
| Khởi động chậm hơn rõ sau khi thêm warmup | Collection quá lớn hoặc `WarmUp()` đồng bộ chặn main thread. | Giảm tập variants, chia nhóm nhỏ và đo thời gian warmup. |
| Đã dùng coroutine nhưng UI loading vẫn đứng | `WarmUp()` hoặc instantiate lớn vẫn chạy đồng bộ trong một frame. | Chia công việc đúng bản chất, đừng đồng nhất coroutine với multithreading. |
| Shader/mat màu hồng trong build | Variant bị stripped, shader không tương thích pipeline hoặc lỗi build. | Kiểm tra shader stripping/variants/URP renderer/graphics API, không chỉ warmup. |
| Variant High quality warmup nhưng Low vẫn giật | Hai quality/renderer modes dùng variant hoặc pipeline state khác. | Thu/chuẩn bị variant theo quality/platform thực tế. |
| Preload xong nhưng Animator/Enemy đầu tiên vẫn giật | Instantiate/Awake/OnEnable/first render chưa được chuẩn bị. | Tách thử pre-load asset và pre-instantiate; đo từng pha. |
| Menu vào rất nhanh nhưng load gameplay lâu | Đẩy toàn bộ công việc ra sau menu; tối ưu một mốc nhưng bỏ mốc khác. | Ghi cả TTI menu và TTI gameplay/first-use. |
| Loading progress đứng ở 90% | Scene activation, work đồng bộ hoặc `allowSceneActivation=false`. | Kiểm tra flow activation và các async tasks khác. |
| Async operations không tiến khi giữ scene activation | LoadSceneAsync bị chặn chờ `allowSceneActivation=true`. | Xem lại thứ tự phụ thuộc, tránh chờ vòng lẫn nhau. |
| RAM tăng sau khi chuyển scene | Handle Addressables còn giữ, service persistent/reference chưa release. | Dọn owner, release sau khi hết người dùng; chụp Memory Profiler. |
| Texture bị unload khi VFX còn dùng | Release handle quá sớm hoặc ownership không rõ. | Giữ handle đến sau khi mọi instance phụ thuộc đã được hủy. |
| “Đã preload hết” nhưng thiết bị bị OS kill | Peak memory/VRAM quá cao hoặc tài nguyên cần/decode quá nhiều. | Giảm preload, stream theo nhu cầu, đo memory thiết bị thấp. |
| Warm launch mượt hơn cold launch | OS/driver/cache hoặc process memory còn giữ dữ liệu. | Ghi điều kiện đo, thử cold/fresh install riêng có kiểm soát. |
| Development Build chậm hơn release | Profiling/logging/instrumentation overhead. | Dùng Dev để tìm nguyên nhân, release để kiểm chứng trải nghiệm. |
| Thử trên Editor mượt nhưng mobile lần đầu giật | Graphics driver/API, disk I/O, CPU/GPU và shader pipeline khác. | Profile player thật trên thiết bị đích. |
| Chỉ xem CPU nhưng hitch do GPU upload | CPU marker không giải thích first draw/driver work. | GPU profiler, RenderDoc/platform trace khi hỗ trợ. |
| Tách công việc nhưng gameplay truy cập asset chưa ready | Race condition, missing reference hoặc logic input mở quá sớm. | Readiness gate và fallback/disable action đến khi asset sẵn. |

## 15. Bài tập tự luyện

### Bài 1 — Xác định mốc đo

Game có các mốc: người dùng bấm icon lúc 0,0 s; Unity gọi `Bootstrap.Awake` lúc 1,2 s; bootstrap hoàn tất lúc 2,6 s; Player nhận input ở 3,1 s; vụ nổ đầu hiện ở 8,0 s. Tính **managed bootstrap duration** và **TTI từ icon**. Vì sao không được gọi 1,4 s là startup time toàn ứng dụng?

### Bài 2 — Warmup có đáng không?

Baseline có TTI 2,2 s, first-hit frame 68 ms. Sau SVC warmup, TTI 2,8 s và first-hit frame 27 ms; peak RAM tăng 30 MB. Mục tiêu sản phẩm: TTI dưới 2,5 s và first-hit frame dưới 40 ms. Phương án warmup hiện tại đã đáp ứng cả hai chưa? Bạn sẽ đổi workflow ra sao?

### Bài 3 — Coroutine và một collection lớn

Bạn có ba SVC: A warmup 8 ms, B warmup 45 ms, C warmup 5 ms trên thiết bị thử. Code gọi `collection.WarmUp(); yield return null` cho mỗi collection. Vì sao vẫn có thể khựng 45 ms dù đã dùng coroutine? Nêu ít nhất hai cách giảm trải nghiệm xấu.

### Bài 4 — Addressables handle

Code `Addressables.LoadAssetAsync<GameObject>` thành công, sau đó gọi `Addressables.Release(handle)` ngay nhưng vẫn giữ prefab reference và tạo instances về sau. Rủi ro là gì? Lập quy tắc owner đơn giản để giữ prefab đến khi những instance VFX không còn cần nó.

### Bài 5 — Chọn cách chẩn đoán first hit

Trong một Development Build, vụ nổ đầu gây spike 80 ms, vụ thứ hai chỉ 15 ms. Kỹ sư A nói “shader”, kỹ sư B nói “Instantiate”, kỹ sư C nói “texture upload”. Hãy thiết kế **ba phép thử tách biệt** để phân biệt giả thuyết, và nêu các số đo cần ghi.

### Gợi ý tự đối chiếu

**Bài 1:** managed bootstrap từ Awake đến hoàn tất: \(2{,}6-1{,}2=1{,}4\) s. TTI từ icon: **3,1 s**. Trước Awake còn **1,2 s** native/OS/engine work không được C# bootstrap đo. Gameplay ready còn thêm 0,5 s sau bootstrap.

**Bài 2:** warmup đạt ngưỡng first-hit frame 27 ms nhưng **TTI 2,8 s vượt 2,5 s**. Thử thu nhỏ SVC critical, dời một phần warmup sang khoảng chờ vào trận hoặc tiền tải theo ngữ cảnh, và đo lại cả RAM. Không được chỉ báo “first hit đã mượt” rồi bỏ qua startup budget.

**Bài 3:** `WarmUp()` là lời gọi đồng bộ; frame của B vẫn có thể mất 45 ms. Thử chia B thành collections nhỏ hơn, chỉ warm variants thật sự quan trọng hoặc thực hiện warmup trong một loading window mà người chơi không đòi tương tác; kiểm chứng trên driver/backend tương ứng.

**Bài 4:** release handle quá sớm có thể cho hệ Addressables unload dependencies khi vẫn còn người sử dụng, gây lỗi asset/reference hay hành vi khó dự đoán. Owner giữ `AsyncOperationHandle` cho tới khi các instance dùng asset đã được hủy/không cần nữa; nếu dùng `Addressables.InstantiateAsync` thì release instance theo API ownership phù hợp.

**Bài 5:** (1) preload prefab asset nhưng không instantiate, đo first-hit; (2) preload rồi pre-instantiate vài instance vào pool trước hit, đo first activation; (3) warmup collection shader cần dùng với điều kiện asset/instance giữ nhất quán, đo first render. Lưu CPU/GPU Timeline, first-hit frame, warmup duration, TTI và peak memory; so cùng device, build, render path và cache condition.

## 16. Checklist trước khi phát hành

- [ ] Đã phân biệt cold/warm/fresh-install và ghi rõ nguồn của từng số đo startup.
- [ ] Có mốc **first visible frame**, **managed bootstrap**, **TTI** và **first-use event** khi cần.
- [ ] Scene Bootstrap chỉ chứa các service/UI/tài nguyên tối quan trọng, không mang toàn bộ catalogue game vào startup.
- [ ] Có danh sách **critical assets** cần trước tương tác đầu tiên và asset có thể tải muộn.
- [ ] Shader variants cần warmup được chọn theo render pipeline, graphics API, quality level và các cảnh thực sự dùng.
- [ ] Đã đo `ShaderVariantCollection.WarmUp()`; không mặc định warmup tất cả shader/variant.
- [ ] Hiểu warmup shader không bảo đảm mọi PSO/first draw/texture upload sẽ không hitch.
- [ ] Coroutine chia việc giữa các collection, không giả định một `WarmUp()` lớn tự thành bất đồng bộ.
- [ ] Scene load dùng `LoadSceneAsync` phù hợp; đã kiểm tra giai đoạn activation và các callback Awake/OnEnable.
- [ ] Không dùng `allowSceneActivation=false` theo cách gây chờ vòng các async operations.
- [ ] Gameplay chỉ bật input khi Player/HUD/critical dependencies đã ready; có fallback khi asset chưa tải.
- [ ] Prefab preload và instance prewarm được đo **riêng**, không nhầm asset load với Instantiate hoặc first render.
- [ ] Addressables handles và instances có owner rõ; release sau khi hết người sử dụng.
- [ ] Đã theo dõi peak memory trong startup/transition và RAM sau scene unload, đặc biệt trên thiết bị RAM thấp.
- [ ] Đã thu CPU/GPU/Loading/Memory profile trên **Development Build ở thiết bị thật** với overhead được ghi lại.
- [ ] Đã so baseline/candidate với cùng scene, device, quality, nhiệt tương đối và điều kiện cache/launch.
- [ ] Đã đo lặp và ghi cả TTI, first-use spike, p95 frame và peak memory, không chỉ một FPS trung bình.
- [ ] Đã xác minh release build để kiểm tra startup và cảm giác chơi ngoài profiler.
- [ ] Không giữ tối ưu chỉ vì giảm first-hit frame nếu nó làm vi phạm startup budget hoặc memory budget.

**Kết luận:** tối ưu thời gian khởi động và tải lần đầu trong Unity không phải là đưa càng nhiều việc vào màn hình loading càng tốt. Hãy **định nghĩa mốc tương tác**, tìm chính xác chi phí asset/shader/instantiate/driver nào nằm trên critical path, chọn nhóm shader thật sự cần warmup, tải dữ liệu theo nhu cầu và quản lý vòng đời reference. Khi đánh giá đồng thời **TTI, first-use hitch và peak memory** trên thiết bị đích, GAME_UNITY có thể cho người chơi vào game nhanh mà vẫn tránh những cú khựng khó chịu ở lần tương tác đầu tiên.
