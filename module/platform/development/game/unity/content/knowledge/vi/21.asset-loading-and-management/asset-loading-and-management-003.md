# Tải asset, prefab và scene bất đồng bộ

## Mục tiêu học tập

Một game Unity không nên buộc người chơi chờ màn hình đứng hình mỗi khi mở cửa hàng, tạo một boss hoặc sang màn mới. **Tải bất đồng bộ (asynchronous loading)** cho phép yêu cầu dữ liệu trong khi game tiếp tục xử lý những công việc khác. Tuy nhiên, tải xong không đồng nghĩa mọi tài nguyên đã có mặt trong scene, và thao tác đã hủy ở mức giao diện cũng không nhất thiết đã dừng ở tầng engine.

Bài thuộc chương **Tải và quản lý tài nguyên** của module **GAME_UNITY**. Nội dung nối việc tổ chức scene, prefab và GameObject với C#/MonoBehaviour, hình ảnh, âm thanh, vật lý, vòng đời dữ liệu và đo hiệu năng trên thiết bị đích.

Sau bài này, bạn có thể:

1. Phân biệt **đọc/nạp asset**, **Instantiate prefab**, **nạp scene** và **kích hoạt scene**.
2. Chọn `Resources.LoadAsync`, `SceneManager.LoadSceneAsync` hay **Addressables** đúng mục đích.
3. Quản lý `AsyncOperation`, `ResourceRequest` và `AsyncOperationHandle<T>`; không dùng kết quả trước khi sẵn sàng.
4. Ghép từng lời gọi **Load/Instantiate** với đúng cơ chế **Release/Unload/Destroy** để không rò rỉ tài nguyên.
5. Chặn request trùng và bỏ **kết quả cũ đến muộn** khi đổi scene, tắt UI hoặc Player bị hủy.
6. Hiển thị tiến độ trung thực, xử lý lỗi và kiểm thử ở build mục tiêu bằng Profiler.

**Ý chính:** bất đồng bộ giải quyết *thời điểm chờ tải*, không tự động giải quyết *ai sở hữu kết quả*, *ai được phép dùng nó* hoặc *khi nào bộ nhớ được giải phóng*.

---

## 1. Bốn thao tác khác nhau trong pipeline tải tài nguyên

Xét một nút "Chọn nhân vật Goblin" trong màn chọn nhân vật:

~~~mermaid
flowchart LR
    A["Yêu cầu Goblin"] --> B["Đọc prefab và phụ thuộc<br/>Texture/Material/Audio"]
    B --> C["Asset đã sẵn sàng"]
    C --> D["Instantiate GameObject"]
    D --> E["Bind Animator/UI/Camera"]
    E --> F["Cho phép gameplay"]
    F --> G["Despawn / Release"]
~~~

- **Load asset:** lấy asset và những dependency cần thiết vào trạng thái có thể sử dụng, ví dụ prefab `GameObject`, `Sprite`, `AudioClip`. **Load prefab asset chưa tạo nhân vật trong Hierarchy.**
- **Instantiate:** tạo GameObject instance từ prefab, chạy các callback vòng đời tương ứng. Tạo instance vẫn có phần việc trên **main thread**, ngay cả khi bước nạp dependency diễn ra bất đồng bộ.
- **Load scene:** yêu cầu nạp dữ liệu scene; với chế độ `Single` thường thay scene hiện tại, còn `Additive` giữ các scene đã mở.
- **Activate/Ready:** cho scene mới bắt đầu hoạt động, dựng nhân vật/camera/UI và mở input. `AsyncOperation.isDone` của scene load không bảo đảm **các hệ thống gameplay riêng** của bạn đã hoàn tất bước khởi tạo bất đồng bộ sau đó.

Ví dụ bảng tình trạng:

| Mốc | Có prefab asset? | Có instance trong scene? | Player có thể chơi? |
| --- | --- | --- | --- |
| Yêu cầu tải | Chưa chắc | Chưa | Không |
| Load prefab thành công | Có | Chưa | Không |
| Instantiate hoàn tất | Có | Có | Chưa chắc: cần bind UI, camera, input |
| Gameplay Ready | Có | Có | Có, nếu validation qua |
| Hủy instance, release asset | Có thể dỡ khi hết tham chiếu | Không | Không |

Không gọi `Instantiate(handle.Result)` khi load chưa thành công. Cũng không chỉ kiểm tra `handle.IsDone` mà bỏ qua **`Status == Succeeded`** và `Result != null`.

## 2. Chọn API theo kiến trúc dự án

| Cơ chế | Dùng để làm gì? | Kết quả | Quản lý vòng đời |
| --- | --- | --- | --- |
| **Tham chiếu trực tiếp qua Inspector** | Asset nhỏ, biết trước, gắn vào prefab/scene. | Asset đã được serialize qua dependency. | Unity quản lý cùng scene/asset; không cần API tải riêng. |
| `Resources.LoadAsync<T>(path)` | Asset nằm trong folder `Resources`; demo hoặc tập nội dung nhỏ. | `ResourceRequest`, sau đó `request.asset`. | Quản lý instance, cân nhắc dỡ asset không còn tham chiếu; không có Addressables handle. |
| `SceneManager.LoadSceneAsync(name, mode)` | Scene thuộc danh sách build/scene được Unity định vị theo cấu hình. | `AsyncOperation`. | `UnloadSceneAsync` cho Additive; `Single` thay scene cũ. |
| `Addressables.LoadAssetAsync<T>(key)` | Nạp asset bằng address/AssetReference, có dependencies và có thể dùng nội dung local/remote. | `AsyncOperationHandle<T>` đến asset. | Gọi `Addressables.Release(handle)` khi **mọi người dùng đã xong**. |
| `Addressables.InstantiateAsync(key)` | Nạp prefab và tạo GameObject instance. | `AsyncOperationHandle<GameObject>`. | `Addressables.ReleaseInstance(handle/instance)` đúng ownership. |
| `Addressables.LoadSceneAsync(key, mode)` | Scene được cấu hình Addressable. | `AsyncOperationHandle<SceneInstance>`. | `Addressables.UnloadSceneAsync(handle/sceneInstance)`. |

**Addressables không phải tên mới của `Resources`:** nó quản lý address, dependency, reference count, AssetBundle và có thể có catalog/nội dung từ xa. Phải cài package và cấu hình nhóm/địa chỉ trước khi chạy.

**Async không bảo đảm mọi frame đều rẻ:** tạo prefab lớn, gọi `Awake/OnEnable`, tạo mesh/collider, shader upload, scene activation và GC có thể tạo spike. Đo trên thiết bị thực trước khi khẳng định đã giải quyết giật hình.

## 3. Một hợp đồng vòng đời cho mỗi request

Trước khi viết mã, xác định:

- **Owner:** component, scene hay service nào yêu cầu tài nguyên?
- **Key:** asset address, AssetReference hoặc scene identifier nào?
- **Trạng thái:** `Idle → Loading → Loaded/Ready → Releasing → Idle`, có nhánh `Failed`.
- **Người dùng:** ai đang giữ prefab, texture, AudioClip, instance hoặc scene?
- **Hủy kết quả cũ:** nếu người dùng đóng UI hoặc chuyển scene khi tải chưa xong thì ai dọn?
- **Cleanup:** ai gọi `Destroy`, `ReleaseInstance`, `Release` hay `UnloadSceneAsync`, và bao nhiêu lần?

~~~mermaid
flowchart TD
    Start["Start request"] --> Load["Loading"]
    Load --> Check{"Còn cần kết quả?"}
    Check -- Không --> Late["Hoàn tất rồi release<br/>không dùng kết quả cũ"]
    Check -- Có --> Success{"Load thành công?"}
    Success -- Không --> Error["Log lỗi / fallback"]
    Success -- Có --> Ready["Bind / Instantiate / Ready"]
    Ready --> End["Đóng UI / unload / despawn"]
    End --> Release["Cleanup đúng ownership"]
~~~

**Một yêu cầu tải đã gửi đi thường không thể được "hủy tức thì" chỉ bằng ngừng coroutine hoặc hủy một `CancellationToken`.** Phải có chính sách bỏ kết quả đến muộn và cân bằng handle tài nguyên khi operation thật sự kết thúc. Với operation có API hủy riêng, hãy theo tài liệu API cụ thể thay vì suy luận từ `async/await` nói chung.

---

## 4. Ví dụ cơ bản: tải prefab trong Resources

Giả sử file nằm tại:

~~~text
Assets/Resources/Enemies/Goblin.prefab
~~~

Đường dẫn tương ứng trong API là `"Enemies/Goblin"`, **không có phần mở rộng `.prefab`** và không bao gồm `Assets/Resources/`.

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class ResourceGoblinPreview : MonoBehaviour
{
    [SerializeField] private Transform previewAnchor;

    private Coroutine loading;
    private GameObject preview;

    public void Show()
    {
        if (loading != null || preview != null)
            return;

        loading = StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        ResourceRequest request =
            Resources.LoadAsync<GameObject>("Enemies/Goblin");

        yield return request; // Chờ operation hoàn tất.

        GameObject prefab = request.asset as GameObject;

        if (prefab == null)
        {
            Debug.LogError("Không tìm thấy prefab Resources/Enemies/Goblin");
            loading = null;
            yield break;
        }

        Transform parent = previewAnchor != null
            ? previewAnchor : transform;

        preview = Instantiate(prefab, parent);
        loading = null;
    }

    public void Hide()
    {
        if (loading != null)
        {
            StopCoroutine(loading);
            loading = null;
        }

        if (preview != null)
            Destroy(preview);

        preview = null;
    }

    private void OnDisable()
    {
        Hide();
    }
}
~~~

**Đọc đúng ví dụ:**

1. Coroutine `yield return request` không làm `LoadAsync` thành lệnh đồng bộ; logic khác trong game vẫn có thể chạy.
2. `ResourceRequest.asset` có thể là `null` nếu path/type sai; phải kiểm tra.
3. `Instantiate` tạo **instance mới**; không được xem prefab asset và instance là một đối tượng.
4. `StopCoroutine` ở `Hide` **không bảo đảm engine dừng nạp Resources**. Ví dụ không có handle Addressables cần release; khi asset không còn được tham chiếu, Unity có thể dỡ thông qua cơ chế dọn unused assets.
5. `Resources.UnloadUnusedAssets()` có thể tốn thời gian và gây hitch; không gọi mỗi lần mở/đóng preview. API `Resources.UnloadAsset` không phải cách hủy một prefab GameObject instance.
6. Với sản phẩm nội dung lớn, dùng Resources bừa bãi có thể làm tăng tập tài nguyên đóng gói và hạn chế khả năng tổ chức nội dung động. Khi cần streaming/remote catalog và ownership chặt chẽ, ưu tiên đánh giá Addressables.

**Giới hạn của ví dụ:** `Resources.LoadAsync` không cung cấp cơ chế ref-count handle như Addressables. Demo đủ cho một preview đơn giản; nếu nhiều màn cùng sở hữu texture/audio trong Resources, cần một chính sách cache và dọn unused assets riêng.

## 5. Addressables: LoadAssetAsync khác InstantiateAsync như thế nào?

Với prefab được đánh dấu **Addressable** có address `"Enemies/Goblin"`:

~~~csharp
// A: Chỉ nạp prefab asset vào bộ nhớ.
AsyncOperationHandle<GameObject> assetHandle =
    Addressables.LoadAssetAsync<GameObject>("Enemies/Goblin");

// B: Nạp và tạo một GameObject instance.
AsyncOperationHandle<GameObject> instanceHandle =
    Addressables.InstantiateAsync("Enemies/Goblin");
~~~

Hai dòng trên là **minh họa hai lựa chọn độc lập**, không phải mã khuyên gọi cả A và B cho cùng một lần tạo prefab.

### 5.1. Chọn theo số lượng instance và vòng đời

**`LoadAssetAsync + Object.Instantiate`:**

- Có thể nạp prefab **một lần**, rồi `Instantiate` nhiều bản sao khi cần.
- Giữ `assetHandle` cho tới khi **mọi bản sao đang sử dụng dependency của prefab đã bị hủy**.
- Khi xong: `Destroy` các clone và `Addressables.Release(assetHandle)` đúng một lần.
- **Không release prefab handle ngay sau Instantiate** nếu các bản sao vẫn đang dùng mesh/material/sprite từ asset đó; khi dependency bị dỡ, các instance có thể mất asset phụ thuộc.

**`Addressables.InstantiateAsync`:**

- Mỗi lời gọi có thể mang một handle riêng cho **instance**.
- Khi không dùng nữa, gọi `Addressables.ReleaseInstance(instanceHandle)`; với cấu hình track handle mặc định, có thể dùng overload theo instance phù hợp, nhưng giữ handle giúp ownership rõ ràng.
- Không chỉ `Destroy(instance)` rồi quên giải phóng quan hệ Addressables; ngược lại, không `ReleaseInstance` cùng handle hai lần.
- Phù hợp spawn/despawn ít lần hoặc khi muốn Addressables tự quản lý vòng đời instance/dependency theo từng handle.

**Giải thích reference count:** Addressables tăng ref-count khi tải; khi release, nó giảm ref-count. Đếm về 0 làm asset/bundle **đủ điều kiện được dỡ**, nhưng không bảo đảm toàn bộ bộ nhớ được trả ngay. Cùng một bundle có nhiều asset còn sống sẽ ảnh hưởng lúc giải phóng thực tế.

Nguồn: [Addressables Memory management 1.21](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/MemoryManagement.html), [Loading assets and instantiation](https://docs.unity.cn/Packages/com.unity.addressables%401.19/manual/LoadingAddressableAssets.html).

### 5.2. C# hoàn chỉnh: InstantiateAsync an toàn khi đóng UI giữa lúc tải

Tạo `AddressableEnemyPreview.cs`. Script dùng callback `Completed` để **dọn kết quả đến muộn**, không ngừng chờ bằng cách bỏ quên handle:

~~~csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressableEnemyPreview : MonoBehaviour
{
    [SerializeField] private string prefabAddress = "Enemies/Goblin";

    private int generation;
    private bool loading;
    private bool hasInstance;
    private AsyncOperationHandle<GameObject> instanceHandle;

    public void Show()
    {
        if (loading || hasInstance ||
            string.IsNullOrWhiteSpace(prefabAddress))
            return;

        loading = true;

        // Mỗi yêu cầu mới có một thế hệ riêng.
        int myGeneration = ++generation;

        var operation = Addressables.InstantiateAsync(
            prefabAddress, transform);

        operation.Completed += completed =>
        {
            bool stillWanted =
                this != null &&
                isActiveAndEnabled &&
                myGeneration == generation;

            if (stillWanted)
                loading = false;

            if (completed.Status != AsyncOperationStatus.Succeeded ||
                completed.Result == null)
            {
                // Failed operation cũng phải được xử lý/release.
                if (completed.IsValid())
                    Addressables.Release(completed);

                if (stillWanted)
                    Debug.LogError(
                        $"Không tạo được prefab: {prefabAddress}", this);

                return;
            }

            if (!stillWanted)
            {
                // Có thể Instantiate đã xảy ra ở tầng Addressables.
                // Đóng UI không tự hủy operation đã hoàn tất.
                Addressables.ReleaseInstance(completed);
                return;
            }

            instanceHandle = completed;
            hasInstance = true;
        };
    }

    public void Hide()
    {
        generation++;       // Vô hiệu hóa callback cũ.
        loading = false;

        if (hasInstance)
        {
            if (instanceHandle.IsValid())
                Addressables.ReleaseInstance(instanceHandle);

            hasInstance = false;
        }
    }

    private void OnDisable()
    {
        Hide();
    }
}
~~~

**Vì sao không dùng `StopCoroutine` ở đây?**

- Mỗi lời gọi `InstantiateAsync` tạo operation/handle. Nếu UI đóng trước khi hoàn tất, callback vẫn có thể được gọi sau đó.
- `generation` bảo đảm request cũ không được chấp nhận nếu người dùng đã đóng UI hoặc mở một yêu cầu mới.
- Nếu tải thành công nhưng kết quả đã lỗi thời, `ReleaseInstance(completed)` dọn instance mà Addressables vừa tạo.
- Nếu thất bại, `Addressables.Release(completed)` giải phóng operation handle theo ownership của lời gọi.
- Nếu đang hiển thị bình thường, `Hide` gọi `ReleaseInstance` đúng một lần. Không gọi thêm `Addressables.Release(instanceHandle)` cho cùng lần tạo instance.

**Giới hạn cần ghi nhớ:** ngay cả khi kết quả không còn cần, `InstantiateAsync` có thể đã tạo GameObject và chạy `Awake/OnEnable` trước callback `Completed`. Nếu việc tạo ra đã có **tác dụng gameplay không thể đảo ngược** (đăng ký damage, phát âm thanh, gửi sự kiện nhiệm vụ), nên tải **prefab asset trước** bằng `LoadAssetAsync`, kiểm tra request còn hợp lệ **rồi mới `Object.Instantiate`**. Cách này giúp tránh side effect của kết quả cũ, nhưng bắt buộc giữ asset handle cho tới khi toàn bộ instance đã bị dọn.

**Điều kiện sử dụng:** project đã cài Addressables và khai báo address `Enemies/Goblin`. Script trên giả định một preview thuộc một component; không tự tạo các object pool hoặc quản lý nhân vật persistent qua scene.

### 5.3. Một ví dụ quản lý LoadAssetAsync

~~~csharp
// Đoạn minh họa bên trong owner có biến
// AsyncOperationHandle<GameObject> prefabHandle
// và GameObject spawnedPlayer.

// 1. Tải asset (bằng coroutine/callback và kiểm tra Status).
prefabHandle =
    Addressables.LoadAssetAsync<GameObject>("Players/Hero");

// 2. Sau khi handle thành công VÀ request còn hợp lệ:
spawnedPlayer = Instantiate(prefabHandle.Result);

// 3. Khi không còn instance nào dùng prefab/dependencies:
Destroy(spawnedPlayer);
spawnedPlayer = null;
Addressables.Release(prefabHandle);
~~~

**Đây là đoạn mô tả vòng đời, không phải method tự chạy hoàn chỉnh.** Phải đợi hoàn tất và kiểm tra trạng thái ở bước 2; ghi lại biến đếm người dùng nếu nhiều instance cùng chia sẻ một handle; không release handle khi vẫn còn clone phụ thuộc.

---

## 6. Nạp scene với SceneManager.LoadSceneAsync

`SceneManager.LoadSceneAsync` là lựa chọn tốt cho scene được cấu hình trong **Build Profiles / Scene List** (hoặc danh sách scene tương ứng của phiên bản Editor đang dùng) và không cần cơ chế Addressables.

### 6.1. Ví dụ: bộ điều phối scene persistent

Tạo `BuildSceneLoader.cs` trên một root GameObject sống qua màn:

~~~csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class BuildSceneLoader : MonoBehaviour
{
    public static BuildSceneLoader Instance { get; private set; }

    public bool IsLoading { get; private set; }
    public float LoadProgress { get; private set; }

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public void EnterScene(string sceneName)
    {
        if (IsLoading || string.IsNullOrWhiteSpace(sceneName))
            return;

        StartCoroutine(LoadRoutine(sceneName));
    }

    private IEnumerator LoadRoutine(string sceneName)
    {
        IsLoading = true;
        LoadProgress = 0f;

        AsyncOperation operation = null;
        try
        {
            operation = SceneManager.LoadSceneAsync(
                sceneName, LoadSceneMode.Single);
        }
        catch (Exception error)
        {
            Debug.LogException(error, this);
        }

        if (operation == null)
        {
            IsLoading = false;
            yield break;
        }

        while (!operation.isDone)
        {
            // Trước activation, scene progress thường tới 0.9.
            // Đây KHÔNG phải phần trăm gameplay Ready.
            LoadProgress = Mathf.Clamp01(operation.progress / 0.9f);
            yield return null;
        }

        LoadProgress = 1f;
        IsLoading = false;
        // Nếu Player/UI tải riêng: tiếp tục chờ Ready
        // thông qua scene controller/spawner, không mở input
        // chỉ vì isDone đã true.
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
~~~

**Cấu hình:** đưa `MainMenu` và `Forest` vào Scene List; đặt `BuildSceneLoader` ở scene bootstrap, một root duy nhất; từ UI gọi `BuildSceneLoader.Instance.EnterScene("Forest")`. Việc giữ coordinator qua scene giúp coroutine không bị dừng do GameObject của scene cũ bị hủy.

**Giới hạn:** nếu `SceneManager.LoadSceneAsync` đã bắt đầu, bạn không có cơ chế "Undo" tức thì tương đương hủy một coroutine. Trong game thật, cần state transition và fallback khi người dùng đổi ý, cùng chính sách xử lý request mới sau khi load hiện tại hoàn tất. Không cho hai nút khởi chạy hai thao tác `Single` đồng thời.

### 6.2. allowSceneActivation và hiện progress

Có thể dùng `operation.allowSceneActivation = false` để giữ scene ở trạng thái đã chuẩn bị nhưng **chưa kích hoạt**:

~~~csharp
AsyncOperation operation =
    SceneManager.LoadSceneAsync("Forest", LoadSceneMode.Single);

operation.allowSceneActivation = false;

while (operation.progress < 0.9f)
{
    // Progress trước activation, KHÔNG phải % gameplay ready.
    yield return null;
}

// Đợi fade/loading UI sẵn sàng; phải có đường thoát rõ.
operation.allowSceneActivation = true;
yield return operation;
~~~

Với `allowSceneActivation == false`, tiến độ thường dừng ở khoảng `0.9` và `isDone` vẫn false. Quan trọng hơn, **hàng đợi AsyncOperation có thể bị chặn**, nên những thao tác unload/load khác cũng có thể chờ tới khi bạn cho phép kích hoạt. Không giữ false vô thời hạn hoặc dùng nó như cơ chế hủy load. Nếu phát hiện lỗi trong màn loading, cần một chính sách **đưa operation tới trạng thái kết thúc hợp lệ** và xử lý scene sau đó.

Tài liệu: [AsyncOperation.allowSceneActivation](https://docs.unity3d.com/ScriptReference/AsyncOperation-allowSceneActivation.html).

### 6.3. Single so với Additive

| Mode | Hành vi | Trường hợp dùng |
| --- | --- | --- |
| `LoadSceneMode.Single` | Thay các scene thông thường đang hoạt động, trừ object persistent. | Menu → màn chơi, đổi level hoàn chỉnh. |
| `LoadSceneMode.Additive` | Thêm scene mới nhưng giữ các scene đã mở. | World streaming, chia UI/Lighting/Gameplay thành nhiều scene. |

Khi dùng Additive:

- Chọn **active scene** bằng `SceneManager.SetActiveScene(scene)` nếu cần đối tượng `Instantiate` không chỉ định scene được tạo vào đúng scene đó; scene mới load additive không tự bảo đảm là active scene.
- Theo dõi `Scene` cụ thể để unload, tránh trùng tên và nhầm scene.
- Không tạo hai camera/AudioListener hoạt động ngoài chủ đích; UI và physics có thể tiếp tục ở scene cũ.
- `SceneManager.UnloadSceneAsync` dỡ các **GameObject của scene**, nhưng tài liệu Unity ghi nó **không tự giải phóng mọi asset memory**. `Resources.UnloadUnusedAssets` là thao tác có thể tốn thời gian: lên lịch có kiểm soát, không gọi sau mỗi bước di chuyển trên map.

---

## 7. Nạp scene bằng Addressables

Một scene được đánh dấu **Addressable** có thể load bằng address, cùng cơ chế handle và dependency với những asset khác. Cơ chế và trách nhiệm unload **khác** với lời gọi `SceneManager.LoadSceneAsync` thuần.

### 7.1. Ví dụ scene Additive có handle riêng

Tạo `AddressableSceneMount.cs`, đặt trên một root object persistent do Bootstrap sở hữu:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.ResourceManagement.ResourceProviders;
using UnityEngine.SceneManagement;

public sealed class AddressableSceneMount : MonoBehaviour
{
    [SerializeField] private string sceneAddress = "Levels/Dungeon";

    private bool busy;
    private bool hasScene;
    private AsyncOperationHandle<SceneInstance> sceneHandle;

    private void Awake()
    {
        // Demo: chỉ một instance, root object.
        DontDestroyOnLoad(gameObject);
    }

    public void Open()
    {
        if (!busy && !hasScene)
            StartCoroutine(OpenRoutine());
    }

    private IEnumerator OpenRoutine()
    {
        busy = true;

        var operation = Addressables.LoadSceneAsync(
            sceneAddress, LoadSceneMode.Additive,
            activateOnLoad: true);

        yield return operation;

        if (operation.Status == AsyncOperationStatus.Succeeded)
        {
            sceneHandle = operation;
            hasScene = true;

            // Khi cần: kiểm tra operation.Result.Scene
            // và SetActiveScene theo quy tắc gameplay.
        }
        else
        {
            Debug.LogError($"Load scene lỗi: {sceneAddress}", this);
            if (operation.IsValid())
                Addressables.Release(operation);
        }

        busy = false;
    }

    public void Close()
    {
        if (hasScene && !busy)
            StartCoroutine(CloseRoutine());
    }

    private IEnumerator CloseRoutine()
    {
        busy = true;
        hasScene = false;

        // Mặc định autoReleaseHandle = true.
        var unloading = Addressables.UnloadSceneAsync(sceneHandle);
        yield return unloading;

        // KHÔNG Addressables.Release(sceneHandle) thêm lần nữa.
        busy = false;
    }
}
~~~

**Điều kiện:** scene đã được gán một address `Levels/Dungeon`; có một Bootstrap scene/root còn sống để gọi `Open/Close`. Nếu dùng từ nhiều scene khác nhau, bổ sung guard singleton và quy tắc ownership; **không** gắn script trên object sắp bị unload rồi kỳ vọng coroutine unload vẫn chạy.

Nếu cần scene Additive trở thành active scene, sau khi load thành công có thể gọi `SceneManager.SetActiveScene(operation.Result.Scene)` với kiểm tra Scene hợp lệ/đã loaded; **trước khi unload scene đó**, chọn lại active scene còn tồn tại. Không giả định LoadSceneAsync Additive tự đổi active scene.

**Lifecycle đúng:** lời gọi `Addressables.LoadSceneAsync` tạo handle; `Addressables.UnloadSceneAsync(sceneHandle)` dùng handle để unload/release scene. Với overload mặc định `autoReleaseHandle = true`, không release thêm handle load. Nếu dùng `SceneReleaseMode` hoặc các overload mới trong Addressables 2.x/3.x, kiểm tra tài liệu đúng phiên bản để quyết định ownership khi một scene bị dỡ bởi thao tác `Single`.

### 7.2. Scene chưa được kích hoạt

`Addressables.LoadSceneAsync(key, mode, activateOnLoad:false)` cho phép trì hoãn activation; kết quả `SceneInstance` có phương thức `ActivateAsync()` sau khi phần nạp cần thiết hoàn thành. **Chưa được activate thì không thể coi scene đã sẵn sàng để gắn Player hoặc unload như scene bình thường.** Hãy thiết kế đường đi chắc chắn tới activation hoặc phương án xử lý loading bị hủy theo phiên bản package, tránh giữ operation treo và chặn hàng đợi scene.

## 8. Tiến độ tải, nội dung từ xa và trải nghiệm người chơi

### 8.1. Không đồng nhất mọi phần trăm

| Chỉ số | Diễn giải đúng |
| --- | --- |
| `AsyncOperation.progress` của SceneManager | Tiến độ của operation Unity; chưa nói Player/UI đã Ready. |
| `AsyncOperationHandle.PercentComplete` | Phần trăm tiến độ các phần việc trong operation Addressables; không nhất thiết bằng **tỷ lệ byte download**. |
| `handle.GetDownloadStatus()` | Thông tin tiến độ download phụ thuộc operation, thích hợp hơn để diễn giải dữ liệu tải. |
| `Addressables.GetDownloadSizeAsync(key)` | Ước tính dung lượng cần tải trước khi tải nội dung từ xa; phải release handle của chính phép đo này. |
| Game Ready | Điều kiện nghiệp vụ: scene đã activate, actor/UI/camera đã bind, input được bật. |

Ví dụ UI nên thông báo **"Đang tải nội dung" → "Đang chuẩn bị màn chơi" → "Sẵn sàng"** theo state thực tế, thay vì kéo progress bar lên 100% rồi để người chơi đứng ở màn chờ vài giây không giải thích.

### 8.2. Tải nội dung từ xa khác tải local

Khi Addressables tải từ máy chủ, cần tính thêm:

- Mất mạng, server/CDN trả lỗi, timeout, retry và cache.
- Catalog/content update và phiên bản asset tương thích với code/scene hiện hành.
- Dung lượng tải, bộ nhớ lưu cache, chế độ dữ liệu di động và quyền người dùng.
- Retry có **backoff**, giới hạn số lần và fallback; không vòng lặp vô hạn tạo nhiều handle.
- Đường đi tải local và remote đều phải kiểm thử trong **build**, không chỉ ở Play Mode với AssetDatabase.

`Addressables.DownloadDependenciesAsync` có thể dùng để tải dependency trước; handle download và handle kiểm tra kích thước phải được quản lý/release theo tài liệu phiên bản. Không release một asset handle đang được instance/scene dùng chỉ vì thanh progress đã đầy.

## 9. Hủy theo vòng đời và kết quả đến muộn

Những tình huống thường gặp:

1. Người dùng nhấn **Show Preview A**, rồi chuyển qua B trong lúc A chưa hoàn thành.
2. Người chơi vào cửa Dungeon, nhưng bấm quay lại Menu trước khi Dungeon activate.
3. Asset load xong sau khi `MonoBehaviour` yêu cầu đã bị `Destroy`.
4. Player respawn thành instance mới; một request cũ trả về prefab/effect gắn với Player cũ.
5. Scene Additive unload ngay trong lúc một request tải asset của scene đó vẫn chạy.

**Mẫu xử lý:** mỗi yêu cầu có `generation/version`, khi hủy thì tăng version; callback đến muộn không được tiếp tục gameplay, mà phải **release handle** và dọn kết quả. Đây chính là mục đích của `generation` trong `AddressableEnemyPreview`.

Các lưu ý quan trọng:

- `CancellationToken` hay `StopCoroutine` thường hủy **phần chờ của mã gọi**, không đồng nghĩa mọi native load hoặc tải dependency đã bị dừng.
- Không dùng kết quả cũ chỉ vì `handle.Status == Succeeded`; còn phải kiểm tra **owner/scene còn tồn tại, request còn hợp lệ, đúng Player generation**.
- Không gọi Unity API trên worker thread một cách tùy tiện; các bước `Instantiate`, `SceneManager` và cập nhật `GameObject` cần tuân thủ quy tắc main thread của Unity.
- `async void` không phù hợp với công việc cần theo dõi lỗi/lifecycle (ngoại lệ hợp lý là handler theo yêu cầu API); nếu dùng `Task`/`Awaitable`, phải có chủ thể quan sát lỗi và áp dụng hủy đúng vòng đời.
- Nếu tạo các callback bằng `operation.Completed += ...`, không để chúng dùng `this.transform` sau khi component đã bị hủy. Kiểm tra owner hợp lệ và giữ quyền cleanup handle trong callback.
- Với object pool, `OnDisable` không hủy instance: phải reset request generation và hủy/chuyển quyền các tác vụ không còn phù hợp.

## 10. Đo hiệu năng và bộ nhớ trên thiết bị đích

### Các chỉ số cần theo dõi

| Chỉ số | Đo ở đâu | Điều cần phân biệt |
| --- | --- | --- |
| **Load latency** | Timestamp từ lúc request tới khi handle/isDone hoàn tất. | Không gồm mọi bước spawn/bind gameplay nếu đo chỉ operation. |
| **Ready latency** | Từ request tới lúc UI/camera/input đã Ready. | Chỉ số người chơi thực sự cảm nhận ở màn loading. |
| **Main-thread spike** | Unity Profiler CPU Timeline/Hierarchy. | `Instantiate`, `Awake/OnEnable`, scene activation, GC, upload dữ liệu. |
| **GPU/texture memory** | Unity Profiler/Memory Profiler trên thiết bị. | Tài nguyên giữ bởi scene/handle/dependency khác nhau. |
| **Addressables ref count** | Addressables Event Viewer/Profiler tùy package. | Release handle không có nghĩa toàn bundle đã unload. |
| **Download bytes/time** | Download status và network logs. | Phân biệt tải từ cache/local với tải mới từ mạng. |
| **Frame time p95** | Profiler build trên Android/iOS/PC mục tiêu. | Không chỉ nhìn FPS trung bình trong Editor. |

Thực hiện nhiều chu trình **Load → Show → Hide/Unload → Load lại**; nếu sau 5–10 vòng Memory Profiler thấy số instance, texture, bundle hoặc handle liên tục tăng, điều tra ownership. Đừng kết luận rò rỉ chỉ vì bộ nhớ không giảm lập tức sau `Release`: allocator/cache và AssetBundle dependencies có thể giữ bộ nhớ đến khi đủ điều kiện dỡ.

**Các phương án tối ưu:** preload khi người chơi còn ở hành lang; chia cảnh/nhóm địa chỉ theo vùng; tránh spawn đồng thời hàng trăm prefab; giảm chi phí `Awake` và `OnEnable`; sử dụng pooling có chính sách giữ handle; giới hạn concurrency/download; đặt ngân sách texture/audio theo thiết bị. Bất kỳ tối ưu nào cũng phải được đo **trước/sau trên cùng cấu hình build**.

## 11. Lỗi phổ biến và cách gỡ

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| Prefab load xong nhưng không thấy NPC | Chỉ gọi `LoadAssetAsync`, chưa `Instantiate`. | Kiểm tra Hierarchy, phân biệt asset và instance. |
| Đôi lúc `NullReferenceException` sau tải | Dùng result trước khi hoàn tất, hoặc request thất bại. | Kiểm tra `IsDone/Status/Result` và callback. |
| Mỗi lần mở UI có thêm một clone | Không `ReleaseInstance`/Destroy đúng ownership. | Đếm instance, test Show/Hide liên tiếp. |
| Material/sprite biến mất khi NPC vẫn sống | `Release(assetHandle)` quá sớm khi clone còn sử dụng dependency. | Giữ handle cho tới sau khi mọi clone bị dọn. |
| Đóng UI mà Goblin vẫn xuất hiện muộn | Callback tải thành công sau khi owner bỏ yêu cầu. | Request generation, kiểm tra owner, release stale handle. |
| Bấm cổng hai lần dẫn đến hai scene transition | Thiếu guard `IsLoading`. | Chặn request trùng, log state transition. |
| Loading bar đứng ở 90% mãi | `allowSceneActivation == false` không bao giờ được bật lại. | Kiểm tra điều kiện activation và AsyncOperation queue. |
| Scene Additive có hai camera hoặc AudioListener | Scene cũ chưa đổi owner/disable. | Kiểm tra loaded scenes và camera/AudioListener active. |
| Unload scene nhưng bộ nhớ không giảm | Asset vẫn có handle/reference, hoặc chưa unload unused assets. | Memory Profiler, Addressables ref-count, phụ thuộc bundle. |
| Chạy trong Editor tốt nhưng build lỗi | Addressables groups/catalog chưa build đúng, address khác case, scene chưa có trong list. | Build content đúng profile, thử clean install và log trên device. |
| Load scene từ xa thất bại | Network, cache, catalog, URL/CORS tuỳ platform. | Log lỗi operation, retry/backoff, fallback. |
| Spike vẫn xảy ra dù dùng Async | `Instantiate` và activation xử lý trên main thread. | CPU Profiler, chia bước spawn hoặc giảm chi phí prefab. |

---

## 12. Bài thực hành: cửa vào Dungeon và preview quái vật

### Tình huống

Game Unity có `MainMenu`, `Forest` và `Dungeon`. Người chơi ở Forest mở một bảng xem trước quái Goblin trước khi đi qua cổng Dungeon.

Dữ kiện bài tập:

- `Enemies/Goblin` là address của một **prefab Addressable** có Sprite/Material và Animator.
- `Levels/Dungeon` là address của **scene Addressable**.
- `Forest` có Bootstrap persistent với loading UI.
- Dungeon được tải bằng **Additive**, camera và Player thuộc gameplay scene cần được bind đúng sau activation.
- Người chơi có thể đóng preview sau **0,2 giây** dù prefab còn đang tải.
- Người chơi có thể bấm cổng **hai lần liên tiếp**, hoặc bấm quay về MainMenu khi tải scene chưa xong.
- Giả định mục tiêu **60 FPS**: ngân sách frame lý tưởng khoảng `16,67 ms`. Không có số đo CPU/ram/network thực tế được cung cấp.
- Kiểm tra trên **PC** và ít nhất một **thiết bị Android** nếu có.

### Yêu cầu

1. Vẽ sơ đồ phân biệt **prefab asset**, instance `Goblin(Clone)`, scene load operation, scene activation và trạng thái Ready.
2. Cấu hình Addressables group/address cho prefab và scene; đảm bảo build có content phù hợp.
3. Dùng `AddressableEnemyPreview` để Show/Hide, kiểm tra đóng UI khi tải chưa xong **không giữ clone/handle** sau khi callback hoàn tất.
4. Thử cách `LoadAssetAsync + Object.Instantiate` với **5 bản sao Goblin**. Giải thích khi nào được release prefab asset handle và điều gì xảy ra nếu release quá sớm.
5. Dùng `AddressableSceneMount` để nạp Dungeon Additive rồi unload bằng đúng `sceneHandle`; kiểm tra số lượng camera và AudioListener.
6. Thêm state `Idle → Loading → Ready → Unloading` vào menu/cổng; không cho hai request load trùng.
7. Thử quay Menu khi loading: phải có chính sách hoàn tất activation/unload hoặc bỏ kết quả đến muộn theo API, không để scene/handle treo.
8. Ghi thời gian **request → Loaded**, **request → gameplay Ready** và CPU p95 frame time; tách phần download bytes khỏi phần init scene.
9. Chạy 10 vòng Show/Hide preview và 5 vòng Open/Close Dungeon; tìm số clone, handle, memory có tăng bất thường không.
10. Chạy trên build device, tạo lỗi address sai và mất mạng giả lập khi phù hợp; kiểm tra fallback, log và khả năng phục hồi.

### Gợi ý tự đối chiếu

- **`LoadAssetAsync`** không tự instantiate; muốn NPC xuất hiện trong scene phải tạo instance.
- **`InstantiateAsync`** nên được ghép với **`ReleaseInstance`**, còn `LoadAssetAsync` với `Release` sau khi không còn bản sao phụ thuộc.
- Request cũ trả về sau khi Hide bị coi là stale; chỉ release, không hiển thị Goblin.
- Với scene Addressable Additive, dùng `Addressables.UnloadSceneAsync`, không release handle nạp scene thêm lần nữa khi đã tự động release.
- Scene Loaded không đồng nghĩa Player/camera/UI đã Ready; cần mốc binding riêng.
- Thời gian tải, frame time và memory là **kết quả đo trên build**, không được tự đặt giá trị rồi coi như benchmark.
- Test lỗi, double-click, scene unload, respawn, mất mạng và object pooling có ý nghĩa ngang với test thành công.

## 13. Checklist trước khi phát hành

- [ ] Chọn API theo kiến trúc thực tế: direct reference, Resources, SceneManager hoặc Addressables.
- [ ] Asset path/address/scene key tồn tại, đúng type và có trong cấu hình build/content.
- [ ] Không truy cập result khi operation chưa thành công; lỗi có thông báo/fallback hợp lệ.
- [ ] Tách load asset khỏi instantiate và tách scene load khỏi gameplay Ready.
- [ ] Mỗi load/instantiate có owner và cleanup tương ứng, không release handle hai lần.
- [ ] Không giữ asset handle thiếu chủ sở hữu hoặc release khi instance còn dùng dependency.
- [ ] UI đóng/scene unload/Player bị hủy được xử lý bằng generation/cancel và **dọn kết quả cũ**.
- [ ] Không giữ `allowSceneActivation = false` vô hạn, không làm nghẽn hàng đợi thao tác scene.
- [ ] Kiểm tra scene Additive: active scene, camera, AudioListener, Player và trách nhiệm unload.
- [ ] Download progress, load progress và gameplay Ready được phân biệt trong UI.
- [ ] Memory Profiler, Addressables ref-count, CPU/GPU/GC được thử qua nhiều vòng.
- [ ] Đã kiểm thử trên bản build thiết bị mục tiêu, cả local/cache/remote khi có.

## 14. Kết luận

Tải bất đồng bộ trong Unity là một **giao thức vòng đời**, không phải chỉ một lời gọi có hậu tố `Async`. Muốn kết quả ổn định, hãy ghi rõ **ai yêu cầu → khi nào hoàn thành → ai đang dùng → khi nào được giải phóng**. `Resources.LoadAsync` và `SceneManager.LoadSceneAsync` hữu ích cho trường hợp đơn giản; Addressables bổ sung quản lý address, dependencies và handle phù hợp với hệ thống nội dung lớn. Nhưng chính code gameplay vẫn phải tránh kết quả đến muộn, quản lý instance và chuẩn bị scene trước khi cho phép người chơi tương tác.

## Tài liệu tham khảo chính thức

1. Unity, [Resources.LoadAsync – Unity 6 API](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityengine/resources/loadasync): ResourceRequest, đường dẫn trong folder Resources.
2. Unity, [SceneManager.LoadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadSceneAsync.html): nạp scene bất đồng bộ.
3. Unity, [AsyncOperation.allowSceneActivation](https://docs.unity3d.com/ScriptReference/AsyncOperation-allowSceneActivation.html): ngưỡng 0,9 và ảnh hưởng hàng đợi khi trì hoãn activation.
4. Unity, [SceneManager.UnloadSceneAsync – Unity 6](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/scenemanagement/scenemanager/unloadsceneasync): dỡ scene không tự giải phóng mọi asset.
5. Unity Addressables 1.21, [Asynchronous loading](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/load-assets-asynchronous.html): coroutine, callback, Task và timing.
6. Unity Addressables 1.21, [AsyncOperationHandle](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/AddressableAssetsAsyncOperationHandle.html): completion/status/ownership.
7. Unity Addressables 1.21, [Memory Management](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/MemoryManagement.html): reference count, release và bundle dependencies.
8. Unity Addressables, [Instantiate vs LoadAssetAsync](https://docs.unity.cn/Packages/com.unity.addressables%401.19/manual/LoadingAddressableAssets.html): quy tắc giữ asset handles khi còn clone.
9. Unity Addressables 2.9, [UnloadSceneAsync API](https://docs.unity.cn/Packages/com.unity.addressables%402.9/api/UnityEngine.AddressableAssets.Addressables.UnloadSceneAsync.html): scene handle, SceneInstance, autoReleaseHandle.
10. Unity Addressables 2.3, [LoadSceneAsync API](https://docs.unity.cn/Packages/com.unity.addressables%402.3/api/UnityEngine.AddressableAssets.Addressables.LoadSceneAsync.html): load mode, activation và releaseMode.
11. Unity, [Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU, memory, GC và frame time trên device.

> Đối chiếu API/overload với **đúng phiên bản Unity Editor và Addressables package** trong dự án. Các code mẫu minh họa nguyên tắc vận hành và cần test biên dịch, scene/asset configuration, race conditions và hiệu năng trên nền tảng mục tiêu. Content QA học thuật thuộc STEP 6.
