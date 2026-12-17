# Thiết kế streaming nội dung và chuyển scene trong ngân sách bộ nhớ

Trong một trò chơi Unity, người chơi đi từ **thị trấn** vào **hang động**, camera vừa quay đã phải nhìn thấy địa hình kế tiếp, còn nhạc, UI và dữ liệu nhân vật cần tồn tại xuyên các màn. Cách đơn giản là nạp toàn bộ nội dung ngay khi mở game, nhưng texture, mesh, animation, audio và prefab có thể chiếm quá nhiều bộ nhớ. Cách ngược lại là dỡ mọi thứ rồi tải mới; bộ nhớ nhẹ hơn nhưng người chơi phải chờ màn hình tải. **Streaming nội dung** là nghệ thuật cân bằng giữa nội dung đang dùng, nội dung sắp cần và **đỉnh bộ nhớ trong quá trình chuyển đổi**.

Bài thuộc chương **Bộ nhớ và tải** của module **GAME_UNITY**. Trong quy trình thiết kế scene, GameObject/prefab, C# và MonoBehaviour, tích hợp hình ảnh/âm thanh/physics, quản lý tài nguyên và đo hiệu năng trên thiết bị đích, mục tiêu của chúng ta là xây cách tải **có thứ tự, có ngân sách và có đường khôi phục khi lỗi**. Ví dụ dùng Unity SceneManager và giải thích cách phối hợp với Addressables khi dự án có package đó.

Sau bài học, bạn có thể:

- Phân biệt **bộ nhớ đang được dùng**, **bộ nhớ dự trữ**, **bộ nhớ tài nguyên/đối tượng**, **đỉnh chuyển cảnh** và giới hạn của những số liệu trong Profiler.
- Lập ngân sách **resident + tải mới + staging + vùng dự phòng**, nhận ra khi nào không thể giữ hai scene cùng lúc.
- Chọn giữa `LoadSceneMode.Single`, **Bootstrap + Additive**, chuyển scene kiểu **unload-first** hoặc **overlap**.
- Thiết kế streaming cells theo **khoảng cách, ưu tiên, hysteresis, khả năng nhìn thấy** và chi phí ước lượng.
- Dùng `SceneManager.LoadSceneAsync`, `UnloadSceneAsync` và `SetActiveScene` mà không nhầm tiến độ tải với thời điểm scene có thể dùng.
- Quản lý đúng **tham chiếu tài nguyên**, Addressables handles, vòng đời object và thời điểm giải phóng bộ nhớ.
- Xây ví dụ C# chuyển gameplay scene có màn hình tải, cùng bộ streamer nhỏ cho vùng gần người chơi.
- Đo **peak memory, hitch, thời gian load, GC và GPU memory** trên Player; kiểm thử lỗi tải, lặp đi lặp lại và thiết bị RAM thấp.

## 1. Streaming là vấn đề cả không gian, thời gian lẫn quyền sở hữu

Một dự án thường có ba loại nội dung:

| Loại | Ví dụ | Vòng đời |
| --- | --- | --- |
| **Persistent** | Bootstrap, session/game flow, UI tải, audio mixer/service, cấu hình. | Tồn tại xuyên nhiều scene. |
| **Resident hiện tại** | Level đang chơi, các NPC, collider, ánh sáng, texture, audio. | Cần để người chơi có thể tương tác ngay. |
| **Prefetch/streamed** | Khu vực phía trước, room kế, asset của boss sắp xuất hiện. | Nạp trước khi cần, dỡ khi không còn dùng và không có phụ thuộc. |

```mermaid
flowchart LR
    B["Bootstrap / Services (thường trú)"] --> C["Scene hiện tại"]
    C --> P["Dự đoán vùng sắp đến"]
    P --> L["Nạp scene / tài nguyên theo ngân sách"]
    L --> R["Kích hoạt và bind gameplay"]
    R --> U["Dỡ vùng đã rời"]
    U --> M["Đo lại resident/peak"]
```

**Chuyển scene** là thay đổi tập nội dung lớn hoặc trạng thái gameplay chủ đạo. **Streaming** là cập nhật dần một phần nội dung, thường khi người chơi di chuyển qua các ô vùng/biome, để tránh phải chờ một lần tải khổng lồ. Cả hai đều cần giải quyết: **ai sở hữu tài nguyên, lúc nào được tải, khi nào phải dỡ, điều gì xảy ra nếu tải thất bại và người chơi đang làm gì trong khi chờ?**

**Không coi scene là đơn vị bộ nhớ tuyệt đối.** Hai scene có thể tham chiếu chung một texture/material; một scene cũng có thể tải thêm Addressables sau khi active. Số MB dùng bởi scene phải được **đo và ước lượng theo nội dung thực**, không suy từ kích thước file `.unity` hay số GameObject trong Hierarchy.

## 2. “Bộ nhớ của game” có nhiều lớp

| Thành phần | Ví dụ | Dễ nhầm với |
| --- | --- | --- |
| **Managed memory** | Đối tượng C#, mảng, string, cache của hệ gameplay. | Toàn bộ RAM tiến trình. |
| **Unity native memory** | GameObject, component, engine allocations, animation data. | Chỉ GC heap mà C# thấy. |
| **Graphics/texture/mesh memory** | Texture mips, GPU buffers, render targets, meshes. | Kích thước PNG/FBX nguồn. |
| **Audio memory** | Clip đã giải nén, buffer stream, mixer. | Dung lượng file âm thanh nén. |
| **Streaming/staging buffers** | Buffer giải nén/deserialize, upload, asset mới chưa activate. | Bộ nhớ resident ổn định sau load. |
| **Reserved vs allocated/used** | Vùng engine/allocator giữ để tái sử dụng. | Bộ nhớ chắc chắn đã được trả lại OS sau khi Destroy. |
| **Process/OS resident** | Bộ nhớ vật lý hệ điều hành đang ghi nhận cho ứng dụng. | Tổng của các counter Unity có phạm vi khác nhau. |

**Không cộng mọi dòng memory counter từ các công cụ khác nhau** thành một số “RAM chính xác”: một tài nguyên có thể được thể hiện ở nhiều nhóm hoặc có cả bản CPU/GPU, allocator dự trữ có cách tính riêng, và OS có cơ chế chia sẻ trang/cached memory. Trên mobile, giới hạn bộ nhớ khiến ứng dụng bị kill còn phụ thuộc thiết bị, OS, bộ nhớ nền và cách platform quản lý đồ họa.

### Khái niệm cần theo dõi

- **Resident/steady-state:** trạng thái sau khi tải xong và những gì cần giữ cho gameplay hiện tại.
- **Peak/transition:** đỉnh bộ nhớ khi scene cũ chưa dỡ hết, scene mới đang load, có buffer giải nén và object được khởi tạo.
- **Headroom:** khoảng dự phòng cho biến động, hiệu ứng bất ngờ, runtime/OS và thời gian giải phóng tài nguyên.
- **Retained references:** tham chiếu còn giữ asset/GameObject; có thể ngăn nội dung trở thành ứng viên unload dù scene đã biến mất.
- **Memory pressure:** thiết bị hoặc hệ điều hành báo thiếu bộ nhớ; cần giảm nội dung không thiết yếu theo chính sách, không chỉ gọi GC.

Một thiết bị có “RAM 4 GB” không đồng nghĩa game được phép dùng đủ 4 GB. **Ngân sách ứng dụng** là con số do nhóm xác định từ thử nghiệm trên cấu hình yếu nhất cần hỗ trợ, không phải thông số marketing của máy.

## 3. Tính ngân sách chuyển scene: quan trọng nhất là đỉnh

Một mô hình ước lượng trước khi có số đo chi tiết:

\[
\text{PeakOverlap} \approx P + O + N + T + H
\]

Trong đó:

- \(P\): bộ nhớ persistent/shared đang giữ.
- \(O\): phần nội dung scene cũ còn tồn tại.
- \(N\): phần scene mới và asset mới dự kiến cần.
- \(T\): **transient/staging** khi tải, giải nén, deserialize, khởi tạo, upload.
- \(H\): **headroom** dự phòng theo chính sách dự án.

Nếu **dỡ scene cũ trước khi nạp scene mới**, ước lượng mục tiêu sau khi thực sự dọn xong gần:

\[
\text{PeakUnloadFirst} \approx P + N + T + H.
\]

Đây là **mô hình kế hoạch**, không phải một phương trình mô tả chính xác memory allocator/OS. Nếu texture còn được tham chiếu, allocator giữ vùng dự trữ hoặc các hệ ngoài SceneManager còn giữ cache, việc unload scene cũ **không làm \(O\) giảm về 0 ngay lập tức**.

### Ví dụ tính toán có số liệu

Một đội phát triển đặt **ngân sách nội bộ 1.200 MiB** cho một kịch bản trên thiết bị RAM thấp. Các số liệu sau là **ước lượng giả định**, chưa phải Profiler capture:

| Hạng mục | Ước lượng |
| --- | ---: |
| Bootstrap, runtime và tài nguyên thường trú \(P\) | 360 MiB |
| Scene hiện tại: Town \(O\) | 420 MiB |
| Scene kế tiếp: Cave \(N\) | 360 MiB |
| Buffer/tạm trong khi tải \(T\) | 100 MiB |
| Dự phòng \(H\) | 180 MiB |
| **Giới hạn kế hoạch** | **1.200 MiB** |

```text
Giữ Town và Cave cùng lúc:
360 + 420 + 360 + 100 + 180 = 1.420 MiB
=> Vượt ngân sách 220 MiB.

Dỡ Town trước, rồi tải Cave:
360 + 360 + 100 + 180 = 1.000 MiB
=> Thấp hơn ngân sách 200 MiB (theo mô hình).
```

**Quyết định sơ bộ:** với số liệu này, **overlap toàn bộ hai scene là rủi ro**. Có thể chọn **unload-first + loading screen**, hoặc chia Cave thành những vùng nhỏ để nạp trước khoảng 100–150 MiB mà vẫn đủ headroom. Sau đó phải **đo peak thực tế**, nhất là ở thời điểm nạp asset mới và dỡ asset cũ.

### Không cộng trùng tài nguyên dùng chung

Nếu Town và Cave cùng dùng `UIAtlas`, `CharacterTextures` hoặc audio nền được giữ từ Bootstrap, đừng ghi toàn bộ chúng hai lần vào \(O\) và \(N\). Ngược lại, nếu nội dung dùng bundle trùng bản sao của một texture, bạn **có thể thật sự nạp hai bản**. Hãy nhìn **reference graph/AssetBundle dependency** và snapshot bộ nhớ để xác định đúng ownership, không tự áp công thức theo tên scene.

## 4. Chọn chiến lược chuyển cảnh theo ngân sách

| Chiến lược | Ưu điểm | Rủi ro / nên dùng khi |
| --- | --- | --- |
| **Single scene load** | Đơn giản cho game theo màn tách biệt. | Mất các object không persistent; chuyển cảnh có thể có load screen và khởi tạo lớn. |
| **Bootstrap + Additive, unload-first** | Peak dễ kiểm soát hơn; UI/service còn sống. | Có khoảng không có gameplay scene; phải có loading UI/fallback. |
| **Bootstrap + Additive, overlap** | Có thể chuyển mượt, dùng crossfade/preload. | Peak cùng giữ cũ + mới; camera, AudioListener và EventSystem có thể trùng. |
| **Streaming nhiều vùng nhỏ** | Chỉ giữ nội dung gần/đang cần, giảm tải một lần. | Cần priority, hysteresis, giới hạn nạp, quản lý dependencies. |
| **Addressables-based streaming** | Có địa chỉ/nhóm/handle và dependency management theo package. | Phải quản lý handle, catalog/build và vòng đời tải/dỡ; không tự cấp ngân sách. |

### Single và Additive khác nhau ở đâu?

- `SceneManager.LoadSceneAsync(name, LoadSceneMode.Single)` thay scene theo chế độ Single; hệ thống những object cần tồn tại phải được chuẩn bị cho vòng đời đó (ví dụ `DontDestroyOnLoad`, hoặc kiến trúc riêng).
- `SceneManager.LoadSceneAsync(name, LoadSceneMode.Additive)` **thêm scene** bên cạnh những scene đang nạp. Nó **không tự dỡ scene cũ** và cũng không tự chuyển scene active theo mọi ý định gameplay.
- `SceneManager.SetActiveScene(scene)` chọn scene active trong những scene đã load, ảnh hưởng đích mặc định của các GameObject được tạo và một số thiết lập scene như lighting; **không di chuyển các GameObject cũ** sang scene mới.
- `SceneManager.UnloadSceneAsync(scene)` dỡ các GameObject thuộc scene tương ứng. Asset không còn dùng có thể vẫn tồn tại do reference, cache hoặc bộ cấp phát; **dỡ scene không đồng nghĩa giải phóng toàn bộ RAM ngay lập tức**.

**Bootstrap** nên là một scene nhỏ được load đầu tiên, chứa loading UI, session/service và bộ điều phối. Các gameplay scenes có thể load additive và được thay thế. Không dùng `DontDestroyOnLoad` cho từng NPC, UI hay component một cách tùy tiện, vì chúng sẽ giữ tham chiếu và tạo bản trùng qua các lần đổi scene.

## 5. Thiết kế một cửa sổ streaming có dự đoán

Trong game thế giới lớn hoặc màn chơi nối liền, chia nội dung thành **cell**, **chunk**, **room** hoặc **biome segment** có ranh giới rõ. Mỗi cell có:

- **Stable ID/scene path** để load/unload; tránh phụ thuộc tên GameObject trong hierarchy.
- **Điểm/ranh giới kích hoạt** theo vị trí người chơi, camera hoặc portal.
- **Ước lượng chi phí** bộ nhớ và thời gian activate, được cập nhật từ Profiler.
- **Phụ thuộc**: shared textures, nav data, audio, lighting/occlusion data.
- **Trạng thái**: NotLoaded, Loading, Loaded, Unloading, Failed.
- **Quy tắc ưu tiên**: vùng trước mặt, vùng cần tương tác, vùng có thể bị nhìn thấy trước.

```text
   [Vùng xa: chưa nạp]
             │
   load radius = 35 units
             ▼
    [Vùng sắp đến / prefetch]
             │
         [Player]
             │
  unload radius = 50 units
             ▼
    [Vùng vừa rời, giữ tạm]
             │
       Khi đủ xa: unload
```

### Hysteresis chống tải/dỡ liên tục

Đặt **bán kính tải 35 units**, **bán kính dỡ 50 units**. Khi player tới gần hơn 35, cell được nạp. Khi player lùi ra 37, cell **vẫn giữ**. Chỉ khi đi xa hơn 50 mới dỡ. Khoảng giữa giúp tránh vòng `load → unload → load` khi nhân vật đứng gần ranh giới.

Không phải lúc nào khoảng cách Euclidean cũng là tiêu chí duy nhất: portal/camera visibility, teleport, tốc độ di chuyển và đường dẫn có thể khiến vùng sắp đến cần được nạp trước. Nếu player có thể dịch chuyển tức thời đến vùng chưa có, cần **màn hình chuyển tiếp/đợi** hoặc điểm spawn an toàn thay vì cho rơi qua sàn chưa có collider.

### Ưu tiên và giới hạn song song

Một streamer tối thiểu nên:

1. **Dỡ cell thật sự vượt vùng giữ** nếu đang chạm ngân sách.
2. **Ưu tiên cell cần ngay** (nhìn thấy/sắp bước vào) hơn cell chỉ dự đoán.
3. Chỉ bắt đầu load khi **dự đoán peak** không vượt hard/soft budget.
4. Giới hạn **số operation in-flight** để tránh nhiều buffer giải nén và activation cùng lúc.
5. Không unload cell đang giữ reference nhiệm vụ, camera, NPC hoặc hệ thống gameplay chưa chuyển quyền sở hữu.
6. Sau load, kiểm tra scene/collider/nav/AI thật sự đã sẵn sàng rồi mới cho player đi tiếp.

**Hysteresis không thay thế ngân sách.** Hai scene rất lớn dù nằm trong bán kính tải vẫn có thể làm vượt peak. Một ví dụ với giới hạn số cell chỉ là proxy; muốn đảm bảo theo MB phải có dữ liệu estimate/measurement và gate quyết định.

## 6. LoadSceneAsync không đồng nghĩa mọi công việc đều ngoài Main Thread

Khi gọi `SceneManager.LoadSceneAsync`, Unity tổ chức load ở mức engine, nhưng quá trình vẫn có thể phát sinh các đoạn **deserialize, tạo đối tượng, Awake/OnEnable, physics/collider setup, scene activation và GPU resource upload** gây hitch. Hãy tách:

| Giai đoạn | Cần quan sát |
| --- | --- |
| **Yêu cầu load được tạo** | Scene có nằm trong build/được resolver hỗ trợ không? |
| **Nạp dữ liệu** | I/O, giải nén, bộ nhớ staging, tiến độ. |
| **Kích hoạt scene** | GameObject, Awake/OnEnable/Start và những tác vụ khởi tạo. |
| **Đồng bộ gameplay** | Session, input, checkpoint, camera, audio, UI. |
| **Dỡ scene cũ** | GameObject bị Destroy/OnDisable/OnDestroy, scene references mất. |
| **Dọn tài nguyên không còn dùng** | Asset references, Addressables handles, GPU/managed/native memory và GC. |

### Cạm bẫy allowSceneActivation

Với `AsyncOperation.allowSceneActivation = false`, tiến độ `progress` của scene load thường dừng gần **0,9** cho đến khi được cho phép activate. `isDone` vẫn false; **một số hoạt động async khác trong hàng đợi Unity có thể bị chặn** khi bạn giữ operation này chưa activation. Không dùng nó như cơ chế “giữ sẵn cả scene nặng vô thời hạn rồi tiếp tục unload khác bất kỳ lúc nào”.

**Cách an toàn cho bài thực hành:** không đặt `allowSceneActivation = false`. Hiện một màn hình tải trong Bootstrap, `yield return LoadSceneAsync` để chờ completion, rồi chuyển scene active. Khi thực sự cần gated activation để làm loading bar/transition, thiết kế **thứ tự các operation**, deadline, memory peak và thời điểm mở khóa, đồng thời kiểm thử trên Player.

### Progress bar nói đúng sự thật

- `operation.progress` là chỉ báo tiến độ engine, **không phải tỷ lệ tổng công việc gameplay đã sẵn sàng**.
- Sau khi operation hoàn thành, game vẫn có thể cần bind hệ thống, spawn player, load Addressables phụ hoặc warm-up.
- Progress UI nên báo **“đang tải”, “đang chuẩn bị”, “sẵn sàng”** theo từng pha, thay vì lấy `progress * 100` làm bảo đảm toàn bộ level đã dùng được.
- Không bật input/gameplay khi collider, camera, PlayerController hoặc save state chưa được khôi phục đầy đủ.

## 7. Ví dụ C#: chuyển gameplay scene Additive bằng Bootstrap

Mục tiêu là một scene **Bootstrap** luôn được giữ, trong đó có Canvas loading, error overlay và script `AdditiveSceneTransitioner`. Người chơi có thể vào `Town` rồi chuyển sang `Cave` bằng một lệnh. Script cho phép chọn **dỡ cũ trước** để giảm peak hoặc **giữ chồng tạm** nếu ngân sách cho phép.

**Chuẩn bị scene:**

```text
Bootstrap.unity
├── BootstrapCamera + AudioListener (theo chính sách dự án)
├── BootstrapCanvas
│   ├── LoadingOverlay
│   └── ErrorOverlay
└── TransitionService
    └── AdditiveSceneTransitioner.cs

Town.unity / Cave.unity
├── Gameplay root / Camera / Player spawn
├── Geometry / Physics / NPC / VFX
└── SceneServices (chỉ những thứ thuộc riêng scene)
```

Đưa `Bootstrap`, `Town` và `Cave` vào **Scenes In Build/Build Profiles** theo phiên bản Unity. Không đặt cùng tên scene cho nhiều asset nếu gọi `GetSceneByName`; với dự án lớn, dùng **scene paths/ID ổn định** và bộ resolver rõ ràng.

Tạo file **`AdditiveSceneTransitioner.cs`** trong mã runtime:

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class AdditiveSceneTransitioner : MonoBehaviour
{
    [SerializeField] private string firstGameplayScene = "Town";
    [SerializeField] private GameObject loadingOverlay;
    [SerializeField] private GameObject errorOverlay;
    [SerializeField] private bool unloadOldFirst = true;

    private Scene bootstrapScene;
    private string currentGameplayScene;
    private bool busy;

    public event Action<Scene> SceneReady;
    public bool IsBusy => busy;

    private void Awake()
    {
        bootstrapScene = gameObject.scene;
        if (loadingOverlay != null)
            loadingOverlay.SetActive(false);
        if (errorOverlay != null)
            errorOverlay.SetActive(false);
    }

    private void Start()
    {
        if (!string.IsNullOrEmpty(firstGameplayScene))
            RequestTransition(firstGameplayScene);
    }

    public bool RequestTransition(string target)
    {
        if (busy || string.IsNullOrWhiteSpace(target) ||
            target == currentGameplayScene ||
            !Application.CanStreamedLevelBeLoaded(target))
        {
            Debug.LogWarning(
                "[SCENE_TRANSITION_REJECTED] " + target, this);
            return false;
        }

        Scene existing = SceneManager.GetSceneByName(target);
        if (existing.IsValid() && existing.isLoaded)
        {
            Debug.LogWarning(
                "[SCENE_ALREADY_LOADED] " + target, this);
            return false;
        }

        StartCoroutine(Transition(target));
        return true;
    }

    private IEnumerator Transition(string target)
    {
        busy = true;
        if (errorOverlay != null)
            errorOverlay.SetActive(false);
        if (loadingOverlay != null)
            loadingOverlay.SetActive(true);

        Scene previous = string.IsNullOrEmpty(currentGameplayScene)
            ? default(Scene)
            : SceneManager.GetSceneByName(currentGameplayScene);

        // Chế độ tiết kiệm peak: dỡ scene cũ trước.
        if (unloadOldFirst && previous.IsValid() && previous.isLoaded)
        {
            if (!SceneManager.SetActiveScene(bootstrapScene))
            {
                ShowFailure("Bootstrap scene is not active/loaded.");
                yield break;
            }

            AsyncOperation unload = SceneManager.UnloadSceneAsync(previous);
            if (unload != null)
                yield return unload;
            currentGameplayScene = null;
        }

        AsyncOperation load = null;
        try
        {
            load = SceneManager.LoadSceneAsync(
                target, LoadSceneMode.Additive);
        }
        catch (Exception error)
        {
            ShowFailure("Cannot start load: "
                + error.GetType().Name);
            yield break;
        }

        if (load == null)
        {
            ShowFailure("LoadSceneAsync returned null.");
            yield break;
        }

        // Giữ loading overlay cho đến khi Unity báo load hoàn tất.
        yield return load;

        Scene next = SceneManager.GetSceneByName(target);
        if (!next.IsValid() || !next.isLoaded ||
            !SceneManager.SetActiveScene(next))
        {
            ShowFailure("Scene did not become available: " + target);
            yield break;
        }

        // Chế độ overlap: giữ scene cũ cho đến khi scene mới sẵn.
        if (!unloadOldFirst && previous.IsValid() && previous.isLoaded)
        {
            AsyncOperation unload = SceneManager.UnloadSceneAsync(previous);
            if (unload != null)
                yield return unload;
        }

        currentGameplayScene = target;
        busy = false;
        if (loadingOverlay != null)
            loadingOverlay.SetActive(false);

        // GameFlow có thể bind player, UI, camera khi nhận thông báo.
        SceneReady?.Invoke(next);
    }

    private void ShowFailure(string reason)
    {
        Debug.LogError("[SCENE_LOAD_FAILED] " + reason, this);
        busy = false;
        if (loadingOverlay != null)
            loadingOverlay.SetActive(false);
        if (errorOverlay != null)
            errorOverlay.SetActive(true);
    }
}
```

### Giới hạn và trách nhiệm khi đưa vào game thật

1. **Chỉ dùng một transitioner** trong Bootstrap, và **không unload Bootstrap**. Nếu chuyển bằng Single ở nơi khác, script này có thể bị hủy.
2. `unloadOldFirst = true` giảm thời gian overlap nhưng gây khoảng trống nội dung. Bootstrap phải có **UI lỗi/quay lại hub** nếu load scene kế tiếp thất bại; đừng để player điều khiển khi không còn sàn/collider.
3. `unloadOldFirst = false` cho phép cả hai scene cùng được nạp trong thời gian chuyển cảnh, nhưng peak phải **được chứng minh phù hợp ngân sách**. Cần tắt hoặc điều phối camera, AudioListener, EventSystem, input, lighting và các services trùng lặp. Script không tự xử lý những phần này.
4. Script **từ chối yêu cầu mới khi busy**; nó không hủy scene load đang chạy. Cách này rõ ràng và an toàn hơn việc `StopCoroutine` rồi tưởng `AsyncOperation` đã bị hủy. Nếu sản phẩm cho phép thay target liên tục, dùng **request generation/token + queue** và bảo đảm operation cũ được xử lý đến trạng thái an toàn.
5. `SceneReady` chỉ thông báo rằng Unity đã load scene và transitioner hoàn tất luồng của nó. **Player spawn, checkpoint restore, nav setup hoặc Addressables phụ** vẫn cần được GameFlow xác nhận trước khi mở input; có thể giữ loading overlay đến một tín hiệu **GameplayReady** trong bản triển khai nâng cao.
6. Khi gọi `SceneManager.SetActiveScene`, không giả định rằng mọi GameObject mới tự chuyển về đúng scene nếu code khác chỉ dùng `DontDestroyOnLoad` hoặc tự MoveGameObjectToScene. Quyền sở hữu cần được thống nhất.
7. `SceneManager.LoadSceneAsync` có thể gây spike lúc activation, kể cả khi tên API chứa “Async”. Test cả **frame spike** và **peak memory**, không chỉ đếm số giây ở màn hình tải.

**Ví dụ này là đường chuyển cảnh cơ bản**, chưa triển khai retry tự động, telemetry, nhiều scene lighting, pause input và lỗi I/O/Addressables phức tạp. Những phần đó phải được thiết kế thêm theo yêu cầu sản phẩm, không suy rằng một coroutine đã bảo đảm mọi trường hợp.

## 8. Ví dụ C#: streamer nhiều cell với hysteresis và giới hạn tải

Để đi giữa các vùng mà không thay toàn bộ level, ta có thể dùng các scene additive nhỏ. Script dưới đây chỉ cho **một thao tác load/unload in-flight**, ưu tiên dỡ cell đã đi xa, và từ chối nạp thêm khi đạt **giới hạn số cell**. Đây là **bài học về vòng đời**, không phải bộ quản lý MB chuẩn production: số cell không tương đương kích thước bộ nhớ.

Tạo file **`SimpleSceneCellStreamer.cs`** và đặt trên GameObject thuộc một **Bootstrap/world root scene giữ lại**:

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SimpleSceneCellStreamer : MonoBehaviour
{
    [Serializable]
    public sealed class Cell
    {
        public string sceneName;
        public Transform anchor; // Ở Bootstrap, không nằm trong scene cell.
        [NonSerialized] public bool loaded;
        [NonSerialized] public bool failed;
    }

    [SerializeField] private Transform player;
    [SerializeField] private Cell[] cells;
    [SerializeField, Min(1f)] private float loadRadius = 35f;
    [SerializeField, Min(1f)] private float unloadRadius = 50f;
    [SerializeField, Min(1)] private int maxLoadedCells = 3;

    private bool operationInFlight;

    private void Update()
    {
        if (player == null || cells == null || operationInFlight)
            return;

        float loadSq = loadRadius * loadRadius;
        float unloadSq = Mathf.Max(
            unloadRadius, loadRadius + 1f);
        unloadSq *= unloadSq;

        int loadedCount = 0;

        // Dỡ cell xa trước; một thao tác mỗi lần.
        foreach (Cell cell in cells)
        {
            if (cell == null || cell.anchor == null)
                continue;

            float distSq = (player.position -
                cell.anchor.position).sqrMagnitude;

            if (cell.loaded)
            {
                loadedCount++;
                if (distSq > unloadSq)
                {
                    StartCoroutine(UnloadCell(cell));
                    return;
                }
            }
        }

        if (loadedCount >= maxLoadedCells)
            return;

        Cell nearest = null;
        float bestSq = loadSq;
        foreach (Cell cell in cells)
        {
            if (cell == null || cell.anchor == null ||
                cell.loaded || cell.failed)
                continue;

            float distSq = (player.position -
                cell.anchor.position).sqrMagnitude;
            if (distSq < bestSq)
            {
                bestSq = distSq;
                nearest = cell;
            }
        }

        if (nearest != null)
            StartCoroutine(LoadCell(nearest));
    }

    private IEnumerator LoadCell(Cell cell)
    {
        operationInFlight = true;
        if (!Application.CanStreamedLevelBeLoaded(cell.sceneName))
        {
            cell.failed = true;
            Debug.LogError(
                "[CELL_NOT_IN_BUILD] " + cell.sceneName, this);
            operationInFlight = false;
            yield break;
        }

        AsyncOperation op = null;
        try
        {
            op = SceneManager.LoadSceneAsync(
                cell.sceneName, LoadSceneMode.Additive);
        }
        catch (Exception error)
        {
            cell.failed = true;
            Debug.LogError(
                "[CELL_LOAD_EXCEPTION] " + error.GetType().Name, this);
        }

        if (op == null)
        {
            cell.failed = true;
            operationInFlight = false;
            yield break;
        }

        yield return op;
        Scene scene = SceneManager.GetSceneByName(cell.sceneName);
        cell.loaded = scene.IsValid() && scene.isLoaded;
        cell.failed = !cell.loaded;
        operationInFlight = false;
    }

    private IEnumerator UnloadCell(Cell cell)
    {
        operationInFlight = true;
        Scene scene = SceneManager.GetSceneByName(cell.sceneName);
        if (scene.IsValid() && scene.isLoaded)
        {
            if (SceneManager.GetActiveScene() == scene)
                SceneManager.SetActiveScene(gameObject.scene);

            AsyncOperation op = SceneManager.UnloadSceneAsync(scene);
            if (op != null)
                yield return op;
        }

        cell.loaded = false;
        operationInFlight = false;
    }
}
```

**Thiết lập trong Inspector:** tạo ba scene `Cell_North`, `Cell_Center`, `Cell_South` và đưa vào build; trong Bootstrap tạo ba empty Transforms **làm anchor** ở tâm vùng, không đặt anchors bên trong cell sẽ bị unload. Gán Player Transform, danh sách Cell, `loadRadius = 35`, `unloadRadius = 50`, `maxLoadedCells = 3`. Chạy player đi qua các mốc, theo dõi Hierarchy và Memory Profiler xem cell nào đang được load.

**Giới hạn có chủ ý:**

- Code chỉ biết scene được chính nó quản lý. **Không chạy đồng thời với transitioner mục 7 trên cùng những scene ấy** nếu chưa xây một **trình điều phối scene chung** để tránh load/trả reference chồng chéo.
- **Giới hạn ba cell không bảo đảm ngân sách MB**; cần gắn estimate theo từng cell, dự đoán peak, giới hạn staging và dùng memory measurements.
- Khi một cell ở quá gần nhưng cap đã đầy do các cell trong vùng giữ, streamer sẽ **chờ**. Game production cần ưu tiên vùng cần ngay, dỡ cell ít quan trọng hoặc chặn player ở ranh giới an toàn.
- Việc dỡ một cell có GameObject/Collider/player hoặc tham chiếu từ service khác cần **chuyển quyền sở hữu trước**. Trong ví dụ, player và anchors không nằm trong cell để tránh bị unload.
- Tên scene phải **duy nhất**. Nếu hai mục cấu hình dùng cùng sceneName, script này chưa dedupe; hệ thống thật cần stable scene IDs và bảng state trung tâm.
- Một operation hoàn tất không chứng minh navmesh, shader, AI spawn hoặc Addressables phụ đã sẵn sàng. Cần **ready handshake** trước khi cho player tiếp cận.
- Cell bị lỗi được đánh dấu `failed` để tránh spam retry mỗi frame. Muốn retry phải có UI/chính sách backoff và reset trạng thái có kiểm soát.

## 9. Addressables: load/release theo vòng đời, không theo tên asset

Khi game dùng **Addressables**, nội dung có thể được nhóm theo address/label, nạp qua handle và gói AssetBundle. Đây là công cụ hữu ích để tách nội dung khỏi scene chính, nhưng **Addressables không tự quyết định ngân sách RAM hoặc thứ tự streaming**.

### Đối tượng cần theo dõi

| Cơ chế | Mục đích | Nghĩa vụ của người gọi |
| --- | --- | --- |
| `Addressables.LoadAssetAsync<T>(key)` | Nạp một asset dùng chung, ví dụ prefab hoặc Texture2D. | Giữ handle khi còn dùng, `Addressables.Release(handle)` khi không cần. |
| `Addressables.InstantiateAsync(key)` | Tạo instance từ prefab được Addressables quản lý. | Dùng `Addressables.ReleaseInstance(...)` theo overload/quy trình đã chọn. |
| `Addressables.LoadSceneAsync(key, ...)` | Nạp scene qua Addressables, thường dùng Additive trong streaming. | Dỡ bằng `Addressables.UnloadSceneAsync(...)` theo hợp đồng handle/SceneInstance. |
| **Dependencies** | Bundle/texture/material mà asset/scene cần. | Không release sớm khi content khác còn tham chiếu; theo dõi reference count đúng. |
| **Catalog/remote content** | Xác định địa chỉ và nguồn tải content. | Xử lý mạng, integrity, version và fallback offline theo sản phẩm. |

**Không trộn “đã Instantiate prefab từ asset handle” với “Addressables.InstantiateAsync”** một cách tùy tiện. Nếu gọi `LoadAssetAsync`, rồi `UnityEngine.Object.Instantiate` thủ công, phải sở hữu rõ cả **asset handle** và các **instance**: chỉ release handle khi không còn instance/consumer nào cần asset đó. Nếu gọi `InstantiateAsync`, giải phóng đúng API instance/handle tương ứng. Mỗi Addressables API có overload và default auto-release khác nhau theo phiên bản package; cần tuân thủ đúng contract, không gọi Release hai lần.

**Cạm bẫy phổ biến:** một ScriptableObject/service static hoặc event handler giữ reference tới prefab/Texture2D của vùng đã dỡ. Dù scene biến mất, asset vẫn có thể không đủ điều kiện được dỡ. Ngược lại, release handle **quá sớm** khi instance vẫn dùng texture/material có thể làm hỏng vòng đời phụ thuộc hoặc tạo tải lại không mong muốn.

### Tránh nhân đôi bundle/content

Nếu cùng một texture được nhúng trùng vào hai AssetBundles thay vì được chia dependency hợp lý, chuyển từ scene A sang B có thể **nạp hai bản texture** hoặc tăng kích thước build/cache. Hãy kiểm tra **Addressables Analyze/build report**, dependencies và Memory Profiler theo asset thực. **Tương đồng tên tệp** không đủ để biết chúng có chia sẻ cùng GPU resource hay không.

### Content remote cần ngân sách khác RAM

Streaming qua mạng liên quan ba giới hạn riêng:

1. **Download/disk cache:** bytes trên mạng và trên ổ lưu.
2. **CPU/I/O/decompress:** thời gian và buffer khi mở bundle/asset.
3. **Resident CPU/GPU memory:** tài nguyên khi đã được tạo và sử dụng.

Không suy “AssetBundle chỉ 30 MB trên mạng thì lúc nạp chỉ tốn 30 MB RAM”. Texture/mesh/audio có thể giải nén và có nhiều representation trong memory; đỉnh lúc activate còn có staging.

## 10. Giải phóng: unload scene, release handle, Destroy, GC là khác nhau

| Hành động | Giải quyết điều gì? | Không bảo đảm |
| --- | --- | --- |
| `SceneManager.UnloadSceneAsync` | Dỡ GameObjects của scene additive. | Mọi asset tham chiếu/allocator được trả OS ngay. |
| `Addressables.Release` / `ReleaseInstance` | Giảm reference count/quyền sở hữu nội dung Addressables. | Asset được dỡ ngay nếu còn consumer/handle khác. |
| `Destroy(gameObject)` | Hủy runtime object theo vòng đời Unity. | Reference tới asset ngoài object biến mất tức thì. |
| `Resources.UnloadUnusedAssets()` | Yêu cầu unload những asset Unity xác định không còn được dùng. | Thay cho release handles, hủy mọi object hoặc bảo đảm zero-memory spike. |
| `GC.Collect()` | Thu gom managed objects đủ điều kiện theo .NET runtime. | Giải phóng toàn bộ texture GPU, mesh native hoặc bộ nhớ reserved. |
| **OS memory reclamation** | Thu hồi/điều phối vùng bộ nhớ tiến trình. | Đồng bộ tức thời với lệnh Destroy/Release từ C#. |

**Quy trình nên dùng:**

1. Dừng gameplay/input hoặc rời vùng một cách an toàn.
2. Ngắt event subscriptions và **gỡ references** do service/static caches giữ.
3. Destroy/unload các scene instances và release Addressables handles theo **ownership**.
4. Đợi các operation unload hoàn tất; xác minh không còn consumer.
5. Đo memory, chỉ gọi `Resources.UnloadUnusedAssets()` tại **điểm an toàn** (ví dụ màn hình tải) nếu thực sự cần và phù hợp chi phí; đây là thao tác bất đồng bộ có thể tốn thời gian.
6. Chỉ cân nhắc GC có chủ đích khi có bằng chứng và lịch phù hợp; tránh `GC.Collect()` trong combat/mỗi khi dỡ cell.

**Lưu ý:** asset được giữ bởi reference từ script, static field, loaded scene hoặc Addressables handle có thể còn sống. Trạng thái trong Memory Profiler cần được đọc theo **retention chain**. Cũng không nên kỳ vọng reserved memory trong Profiler giảm đúng bằng “số MB texture vừa dỡ”: allocator có thể giữ vùng để tái sử dụng.

### Không gọi unload cleanup vô hạn

Nếu dỡ từng cell mỗi vài giây mà lập tức gọi `Resources.UnloadUnusedAssets()`, bạn có thể tạo **frame spike hoặc loading hitch** đáng kể. Một chính sách hợp lý là gom cleanup vào đoạn chuyển khu vực/đứng yên/loading UI, đo CPU/GPU/memory trước và sau, rồi chọn tần suất theo thiết bị đích.

## 11. Theo dõi bộ nhớ có kiểm soát bằng C#

Trong giai đoạn phát triển, có thể lấy một vài **snapshot thô** tại các mốc: trước load, lúc scene cũ + mới cùng tồn tại, sau unload, sau cleanup. Các API `UnityEngine.Profiling.Profiler` dưới đây trả **những counter do Unity quản lý**, không phải toàn bộ OS process RSS/GPU allocation.

Tạo file **`LoadingMemoryProbe.cs`** và gắn trên Bootstrap:

```csharp
using UnityEngine;
using UnityEngine.Profiling;

public sealed class LoadingMemoryProbe : MonoBehaviour
{
    private const double BytesPerMiB = 1024.0 * 1024.0;
    private bool lowMemoryWarningSeen;

    private void OnEnable()
    {
        Application.lowMemory += OnLowMemory;
    }

    private void OnDisable()
    {
        Application.lowMemory -= OnLowMemory;
    }

    [ContextMenu("Log Memory Snapshot")]
    public void LogSnapshot()
    {
        long allocated = Profiler.GetTotalAllocatedMemoryLong();
        long reserved = Profiler.GetTotalReservedMemoryLong();
        long managedUsed = Profiler.GetMonoUsedSizeLong();

        Debug.Log(
            "[MEMORY_SNAPSHOT] UnityAllocated="
            + (allocated / BytesPerMiB).ToString("F1")
            + " MiB, UnityReserved="
            + (reserved / BytesPerMiB).ToString("F1")
            + " MiB, ManagedUsed="
            + (managedUsed / BytesPerMiB).ToString("F1")
            + " MiB, LowMemoryWarning="
            + lowMemoryWarningSeen
            + ". Not a full OS/GPU resident memory measurement.",
            this);
    }

    private void OnLowMemory()
    {
        lowMemoryWarningSeen = true;
        Debug.LogWarning(
            "[LOW_MEMORY] Memory pressure reported; "
            + "defer noncritical content and schedule cleanup.",
            this);
    }
}
```

**Cách dùng:** gọi `LogSnapshot()` **theo mốc**, không gọi mỗi frame: trước streaming, sau khi load, sau unload, và tại thời điểm trò chơi cảm thấy memory pressure. Nếu platform phát sự kiện `Application.lowMemory`, handler chỉ đánh dấu và báo trạng thái; **không lập tức Instantiate hoặc chạy GC/UnloadUnusedAssets nặng ngay trong callback**. Hệ streaming nên phản ứng bằng chính sách như dừng prefetch, hạ chất lượng cache, dỡ vùng phụ vào thời điểm an toàn.

**Độ phủ của counter có giới hạn:** Unity allocated/reserved không tương đương bộ nhớ RAM OS đang báo, và GPU allocations có thể thiếu/khác nhau tùy graphics API. Khi cần quyết định ngân sách phát hành, dùng **Unity Memory Profiler snapshots + platform memory tools**, ghi đồng thời peak process memory, native/managed/graphics breakdown, frame time và thời điểm load.

## 12. Tối ưu loading mà không đổi một hitch lớn thành nhiều hitch nhỏ

Chuyển từ `LoadScene` sang `LoadSceneAsync` có thể giảm blocking ở vài giai đoạn, nhưng **activation/spawn/setup** vẫn có thể gây spike. Một số hướng tối ưu:

| Nguyên nhân | Biểu hiện | Cách giảm có điều kiện |
| --- | --- | --- |
| **Awake/OnEnable tập trung** | Main Thread spike khi scene active. | Chuyển initialization không thiết yếu thành từng pha/tick; không hoãn logic sống còn. |
| **Spawn quá nhiều prefab** | Instantiate, Animator, collider và script setup tăng. | Pool hoặc chia batches; giới hạn số instance/frame khi phù hợp. |
| **Shader/texture upload lần đầu** | Frame đầu nhìn thấy VFX/mesh bị khựng. | Warm-up/preload đúng nhóm, đo startup peak và shader variants. |
| **Texture/mesh kích thước quá lớn** | Memory peak và I/O tăng. | Platform compression, mips, texture streaming, LOD, chia cell. |
| **Nhiều concurrent loads** | Staging buffers chồng lên nhau. | Giới hạn operation in-flight và đặt priority. |
| **UI loading quá nặng** | UI rebuild, dynamic fonts/VFX trong màn tải. | Dùng UI nhẹ trong Bootstrap, hạn chế update mỗi frame. |
| **Audio decode** | Lần đầu phát nhạc/voice nặng tạo jitter. | Chọn load type đúng, preload clip quan trọng theo điểm an toàn. |
| **Physics/nav setup** | Collider/NavMeshAgent tạo/sắp xếp tăng. | Chỉ activate vùng cần, kiểm tra dữ liệu nav tương thích scene. |
| **GC/UnloadUnusedAssets** | Spike sau chuyển cảnh. | Đưa cleanup vào loading phase, đo latency và tần suất. |

### Giữ gameplay hoạt động trong khi tải

Khi streaming cell từ xa, người chơi có thể tiếp tục di chuyển nếu:

- Collider/sàn và camera vùng hiện tại vẫn còn.
- Player chưa tới ranh giới của vùng chưa sẵn sàng.
- Resource load không gây hitch vượt ngân sách.
- Hệ gameplay không truy cập GameObject của cell **chưa loaded**.

Nếu không đáp ứng được các điều kiện trên, dùng **điểm dừng an toàn**, cửa/portal, animation che chuyển cảnh hoặc loading UI có phản hồi, thay vì cho player vượt vào vùng trống rồi “sửa bằng teleport” sau đó.

## 13. Đo thật: peak memory, thời gian tải và frame pacing

**Không chỉ đo FPS**. Cần ghi các chỉ số qua **toàn bộ vòng đời**:

| Chỉ số | Khi đo | Cách diễn giải |
| --- | --- | --- |
| **Resident memory trước load** | Scene hiện tại ổn định. | Baseline của nội dung đang giữ. |
| **Peak process memory** | Trong lúc overlap/staging/activate. | Nguy cơ OOM/OS kill, chỉ số quyết định thiết bị RAM thấp. |
| **Native/managed/graphics breakdown** | Memory Profiler snapshots ở các mốc. | Thành phần nào giữ nhiều, liệu asset có trùng/không được release. |
| **Loading wall-clock time** | Từ yêu cầu đến trạng thái GameplayReady. | Người chơi phải chờ bao lâu. |
| **Activation spike / CPU p95/p99** | Khi scene load kết thúc hoặc spawn. | “Async” có thực sự làm mượt không. |
| **GPU memory / GPU frame time** | Lúc texture/render targets mới xuất hiện. | GPU budget có được giữ không. |
| **Sau unload/cleanup** | Khi asset references đã được release. | Có leak/retention qua nhiều lượt chuyển không. |
| **Số lần tải lại cell** | Player đi qua ranh giới nhiều lần. | Hysteresis/cache policy có gây thrashing không. |

### Kịch bản A/B/A cơ bản

1. Build **A**: chuyển cảnh kiểu unload-first, cùng scene và Player device.
2. Build **B**: giữ overlap toàn bộ hoặc chuyển sang streaming cells, chỉ đổi một chiến lược rõ ràng.
3. Build **A** lần nữa để kiểm tra drift do nhiệt/bộ nhớ nền.
4. Với mỗi lượt, ghi **Unity version/build ID, OS/thiết bị, render resolution, quality, scenario, sample count**.
5. Đo riêng **cold-start**, **warm transition**, và **lặp chuyển Town ↔ Cave 10 lần**.
6. Nếu chỉ một lượt B có peak thấp, chưa kết luận; so nhiều lượt, tìm biến động và kiểm tra memory sau mỗi chu kỳ.

**Ưu tiên peak chứ không chỉ steady-state.** Một bản B có resident sau load thấp hơn nhưng peak cao hơn 250 MiB có thể **dễ bị kill hơn** trên mobile. Ngược lại, một bản unload-first có peak thấp nhưng loading UI kéo dài và mất nhịp gameplay; quyết định cần cân bằng UX với hard budget.

### Đọc Memory Profiler theo quyền sở hữu

Khi bộ nhớ sau 10 lần chuyển cảnh tăng đều:

1. So snapshot đầu/cuối, phân biệt **Managed Objects, Native Objects, Textures, Meshes, AudioClips** và phần khác theo công cụ.
2. Xem object/asset nào vẫn được tham chiếu từ **DontDestroyOnLoad, singleton/static, event, pool, Addressables handles hoặc scene còn loaded**.
3. Kiểm tra vùng bộ nhớ reserved tăng nhưng allocated không tăng; đừng vội kết luận leak nếu allocator đang giữ lại để tái sử dụng.
4. Dùng bước thử **release đúng handle/clear cache**, đo lại theo cùng kịch bản.
5. Theo dõi **peak process memory từ OS**, vì snapshot Unity có thể không phản ánh mọi graphics/driver memory.

## 14. Bài thực hành: chuyển Town → Cave trong 1.200 MiB

**Bối cảnh:** dự án 3D Unity có Bootstrap, Town, Cave và một scene nhỏ `CaveEntrance`. Người chơi có thể đi bộ qua portal hoặc chọn Fast Travel. Game cần duy trì audio/UI và không vượt **ngân sách kế hoạch 1.200 MiB** trên thiết bị tham chiếu.

**Dữ kiện ước lượng ban đầu:** Bootstrap và runtime **360 MiB**, Town **420 MiB**, Cave **360 MiB**, buffer tạm **100 MiB**, headroom **180 MiB**. Đây là **đề bài thiết kế**, không phải Memory Profiler capture.

### Phần A — chọn chiến lược

1. Tính **PeakOverlap** và **PeakUnloadFirst** theo mục 3, rồi chọn đường phù hợp khi chuyển Town → Cave.
2. Thiết kế Bootstrap chứa LoadingOverlay, ErrorOverlay, TransitionService và một AudioListener theo policy đã chọn.
3. Tạo Town và Cave là scenes riêng trong build. Gắn `AdditiveSceneTransitioner` vào Bootstrap, đặt `unloadOldFirst = true` cho phép thử ngân sách thấp.
4. Chạy Play Mode. Yêu cầu chuyển sang Town, sau đó sang Cave. Xác minh scene active, scene cũ đã unload và Bootstrap vẫn loaded.
5. Thử đổi thành `unloadOldFirst = false` ở **bản thử riêng**; quan sát thời điểm hai scene cùng loaded, ghi **peak thực**, kiểm soát camera/AudioListener/EventSystem trùng lặp trước khi chấp nhận chế độ này.

### Phần B — streaming entrance cell

6. Tạo `CaveEntrance` như một cell scene nhỏ, chỉ có sàn/collider, geometry và texture cần thiết cho vùng cửa; không giữ Player root trong scene cell.
7. Gắn `SimpleSceneCellStreamer` trong **một scene thử riêng** chỉ dành cho streaming, để không có hai coordinator cùng sở hữu CaveEntrance. Dùng `loadRadius = 35`, `unloadRadius = 50`, `maxLoadedCells = 3`.
8. Cho player di chuyển đến khoảng cách **34, 37, 49, 51 units** từ anchor. Ghi khi nào cell được load/giữ/unload; xác minh ở 37 và 49 cell vẫn loaded nếu đã được load ở 34.
9. Lặp qua ranh giới khoảng 35 units nhiều lần; kiểm tra không có chuỗi tải/dỡ liên tục. Thử player chạy nhanh/teleport để đánh giá khi nào cần loading gate.
10. Ước lượng cell entry **120 MiB** và tính liệu có thể prefetch trong khi Town vẫn resident hay không:

```text
Prefetch nhỏ: 360 + 420 + 120 + 100 + 180
             = 1.180 MiB
=> Dư 20 MiB theo mô hình kế hoạch.
```

Đừng coi 20 MiB đó là đủ an toàn trên thiết bị thật chỉ vì phép cộng nhỏ hơn giới hạn; sai số của estimate, buffer bổ sung và thời gian giải phóng có thể làm vượt budget.

### Phần C — đo và xử lý lỗi

11. Dùng `LoadingMemoryProbe.LogSnapshot()` ở các mốc: trước load, sau activate, sau unload, sau cleanup. Đồng thời dùng **Memory Profiler + OS platform tool** để ghi peak process memory.
12. Với build thử, cố ý gán một tên scene **không nằm trong build** và xác minh `RequestTransition` từ chối an toàn, không phá scene hiện tại.
13. Thử tình huống load mới thất bại sau khi scene cũ đã được dỡ (trên harness riêng nếu có cách tạo lỗi an toàn): Bootstrap phải hiển thị fallback hoặc cho trở về Hub; không mở input trong vùng trống.
14. Thử chuyển Town ↔ Cave **10 lần**. Nếu memory tăng theo mỗi chu kỳ, tìm references/handles còn giữ thay vì gọi `GC.Collect()` rồi kết luận đã sửa.
15. Thực hiện **Player build trên thiết bị đích**, đo thời gian chuyển scene, p95/p99 frame time khi activate, peak process memory và quality ở các mức thiết lập.

### Bảng báo cáo đối chứng

| Ca | Mô hình peak | Peak đo trên Player | Loading time | Kết luận |
| --- | ---: | --- | --- | --- |
| A — Full overlap Town+Cave | 1.420 MiB | Điền số đo | Điền số đo | Vượt budget kế hoạch. |
| B — Unload-first Town→Cave | 1.000 MiB | Điền số đo | Điền số đo | Có headroom theo estimate. |
| C — Prefetch CaveEntrance 120 MiB | 1.180 MiB | Điền số đo | Điền số đo | Chỉ dư 20 MiB theo estimate. |
| D — Lặp 10 transitions | Không có một giá trị cố định | Chuỗi số đo | Chuỗi số đo | Tìm memory retention/thrashing. |

**Tiêu chí đạt:** người học giải thích được vì sao giữ hai scene cùng lúc vượt mô hình ngân sách, scene manager không unload nhầm Bootstrap, streamer có hysteresis, UI tải/lỗi không cho người chơi vào vùng chưa sẵn, và có bằng chứng đo **peak/steady-state/transition hitch** trên Player. Các số liệu giả định không được ghi thành kết quả benchmark thực.

## 15. Sự cố thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Chạy ổn khi ở mỗi scene nhưng crash lúc chuyển | Peak giữ scene cũ + mới + staging vượt ngân sách. | Đo peak, thử unload-first hoặc chunk streaming. |
| UnloadSceneAsync xong mà memory không giảm như mong đợi | Asset còn được tham chiếu, Addressables handle, pools, allocator giữ reserve. | Memory Profiler retention graph, release đúng ownership, đo allocated vs reserved. |
| Scene load đạt 90% rồi đứng | `allowSceneActivation = false` đang giữ operation. | Lập kế hoạch activation, không giữ queue vô hạn. |
| Player vào vùng mới trước khi collider sẵn | Chỉ đợi scene load, chưa có GameplayReady/gate. | Ready handshake, chặn portal/input an toàn. |
| Player bị biến mất khi unload cell | Player root nằm trong scene cell hoặc đã Move sai scene. | Giữ player ở persistent scene và ownership rõ. |
| Camera/AudioListener trùng sau additive load | Scene mới và cũ đều active camera/audio. | Điều phối services và activation, chỉ một listener theo chính sách. |
| Mỗi lần qua cửa đều tải lại chunk | Không có hysteresis, tải/dỡ tại cùng một ngưỡng. | Load radius nhỏ hơn unload radius; thêm cooldown/priority nếu cần. |
| Addressables unload scene nhưng texture còn lại | Shared assets còn consumers/handles, static reference hoặc cache. | Inspect ref count/dependency, release đúng API, không double-release. |
| Sau chuyển scene xuất hiện frame spike | Awake/OnEnable, instantiate, shader upload hoặc unload unused assets. | CPU Timeline/GPU capture; chia setup/cleanup theo pha. |
| Mở lại scene thấy nhân vật ở sai vị trí | GameFlow chưa restore checkpoint sau load. | Load scene → spawn → apply state → GameplayReady. |
| GPU memory tăng dù texture size trên đĩa nhỏ | Texture giải nén, mips, render targets hoặc bundle duplicates. | Platform import/compression, Memory Profiler/GPU tools. |
| App chỉ crash trên mobile RAM thấp | OS/driver/budget thấp hơn giả định của Editor. | Profile trên máy yếu, theo dõi low-memory và peak process. |
| Loading UI “100%” nhưng màn chưa dùng được | Chỉ xem operation.progress, thiếu game binding/activation. | Dùng state theo pha và tín hiệu GameplayReady. |
| StopCoroutine nhưng scene vẫn được load | AsyncOperation engine không được hủy chỉ vì coroutine ngừng chờ. | Serial coordinator/generation và cleanup operation cũ. |
| Refresh/GC liên tục gây giật | Cleanup quá thường xuyên/ở thời điểm chiến đấu. | Gom việc vào thời điểm an toàn, đo CPU/p99. |

## 16. Tự kiểm tra kiến thức

1. Resident memory và peak memory khác nhau ở điểm nào khi chuyển hai scene?
2. Vì sao kích thước AssetBundle hoặc file `.unity` không phải lượng RAM thực khi load?
3. Với \(P=360\), \(O=420\), \(N=360\), \(T=100\), \(H=180\) MiB, PeakOverlap và PeakUnloadFirst là bao nhiêu?
4. Vì sao cộng trùng texture dùng chung giữa hai scene làm estimate sai?
5. `LoadSceneMode.Single` và `Additive` khác nhau về vòng đời các scene đã load thế nào?
6. `SetActiveScene` có tự chuyển GameObjects sang scene active mới không?
7. Vì sao `UnloadSceneAsync` hoàn thành không có nghĩa mọi tài nguyên GPU/allocator đã trả cho OS?
8. `allowSceneActivation = false` ảnh hưởng `progress`, `isDone` và hàng đợi operation như thế nào?
9. Tại sao cần một Bootstrap có LoadingOverlay và ErrorOverlay khi chọn unload-first?
10. Streaming sử dụng load radius 35 và unload radius 50 giúp chống lỗi gì?
11. Vì sao giới hạn tối đa 3 cell không đồng nghĩa với giới hạn bộ nhớ 3 × một số MB cố định?
12. Khi Addressables tạo prefab bằng `InstantiateAsync`, việc release khác gì so với `LoadAssetAsync` rồi Instantiate thủ công?
13. Có nên gọi `Resources.UnloadUnusedAssets()` hoặc `GC.Collect()` mỗi khi player ra khỏi một cell không?
14. `Application.lowMemory` có phải chỉ số chính xác “RAM còn 10 MiB” không?
15. Nếu resident sau tải giảm nhưng peak lúc chuyển tăng mạnh, bản dựng có chắc tốt hơn cho mobile không?
16. Tại sao các bản thử streaming phải đo cả loading time, frame spikes, peak memory và số lần tải lại vùng?

**Gợi ý tự đối chiếu:**

1. Resident là trạng thái ổn định; peak gồm nội dung cũ/mới, staging và các khoản giữ tạm trong chuyển đổi.
2. Texture/mesh/audio có representation giải nén, GPU upload, buffer và reference phụ thuộc khác kích thước file.
3. PeakOverlap **1.420 MiB**; PeakUnloadFirst **1.000 MiB** theo mô hình.
4. Shared assets có thể chỉ tồn tại một lần; bundle duplicate thì lại có thể thực sự nhân đôi. Cần audit dependencies.
5. Single thay scene theo quy tắc của chế độ Single; Additive giữ những scene đang load và thêm scene mới cho tới khi dỡ chủ động.
6. **Không.** SetActiveScene chọn scene active; GameObjects đã tồn tại ở scene khác vẫn thuộc scene đó.
7. Còn references, caches, Addressables handles, native/graphics allocations hoặc reserved memory chưa được thu hồi.
8. Progress có thể gần 0,9 và isDone false; queue async có thể bị block tới khi cho phép activate.
9. Vì có giai đoạn không có gameplay scene và cần đường lỗi/quay lại an toàn.
10. Hysteresis, tránh thrashing khi player đứng gần ranh giới vùng.
11. Cell có kích thước và dependency khác nhau, staging/overlap cũng thay đổi; cần budget theo MB đo được.
12. Mỗi đường có ownership khác: ReleaseInstance theo instance handle/cơ chế của Addressables, hoặc Destroy instance rồi Release asset handle khi hết consumer.
13. **Không mặc định.** Dọn theo vòng đời, chọn thời điểm an toàn và kiểm chứng chi phí bằng Profiler.
14. **Không.** Nó là tín hiệu áp lực bộ nhớ ở nền tảng hỗ trợ, cần policy và phép đo bổ sung.
15. **Không.** Peak có thể khiến ứng dụng bị OS kill dù steady-state thấp.
16. Vì một tối ưu memory có thể làm tải chậm, tạo hitch hoặc nạp lại liên tục; cần đánh đổi có bằng chứng.

**Kết luận:** streaming hiệu quả trong Unity không đơn giản là gọi `LoadSceneAsync` thay cho `LoadScene`. Nó yêu cầu **ngân sách đỉnh trong lúc chuyển**, **quyền sở hữu tài nguyên/handle**, **thứ tự load–activate–bind–unload**, và **giới hạn prefetch theo nhu cầu gameplay**. Hãy giữ Bootstrap nhỏ, dùng additive scenes/cells có hysteresis, chọn unload-first khi peak không cho phép overlap, giải phóng đúng reference rồi đo **peak memory, frame pacing và thời gian tải** trên Player của thiết bị đích trước khi chấp nhận thiết kế.
