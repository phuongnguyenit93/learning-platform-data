# Thiết kế tải trước, cache và tải theo nhu cầu trong Unity

Trong một game hành động, kẻ địch phổ thông xuất hiện ngay khi vào màn; boss chỉ xuất hiện sau khi người chơi mở cổng; hiệu ứng và âm thanh được sử dụng lặp lại nhiều lần. Nếu **tải mọi tài nguyên ngay lúc khởi động**, màn loading dài và bộ nhớ tăng. Nếu **chỉ tải lúc người chơi gặp nội dung**, cú xuất hiện đầu tiên có thể chậm hoặc giật hình. Nếu **cache mãi không giải phóng**, thiết bị có thể thiếu RAM và game bị hệ điều hành đóng.

Bài thuộc chương **Tải và quản lý tài nguyên** của **GAME_UNITY**. Ta thiết kế ba chính sách phối hợp: **preload** (nạp sớm trước thời điểm sử dụng), **load on demand** (chỉ nạp khi có nhu cầu) và **cache có vòng đời** (tái sử dụng tài nguyên đã tải rồi giải phóng đúng thời điểm). Ví dụ áp dụng cho prefab GameObject, Scene, âm thanh và texture trong quy trình phát triển Unity bằng C#/MonoBehaviour, đồng thời đặt tiêu chí kiểm tra bộ nhớ và thời gian tải trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thời điểm **tải**, **khởi tạo instance**, **giữ trong cache** và **giải phóng asset/dependency**.
2. Chọn nhóm tài nguyên để preload, giữ cache theo màn, hoặc chỉ tải theo nhu cầu dựa trên xác suất dùng, độ trễ và ngân sách RAM.
3. Dùng **Addressables** với `LoadAssetAsync<T>`, `AsyncOperationHandle<T>`, `InstantiateAsync` và các phương thức release tương ứng.
4. Thiết kế cache theo **key + trạng thái load + owner/lifetime**, tránh phát lệnh load trùng khi nhiều hệ cùng yêu cầu một asset.
5. Phân biệt **cache bộ nhớ runtime** với **cache AssetBundle tải từ mạng xuống ổ đĩa**.
6. Tính ngân sách peak memory và xử lý tình huống tải thất bại, scene unload, người dùng hủy thao tác hoặc nội dung remote chưa có sẵn.
7. Tự kiểm tra một Scene có preload enemy, boss tải khi vào khu vực và dọn cache khi rời màn.

## 2. Ba chiến lược không thay thế nhau

| Chiến lược | Thời điểm | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| **Tải trước (preload)** | Khi vào màn, ở loading screen hoặc trước một encounter | Giảm độ trễ lần dùng đầu; chuẩn bị phụ thuộc trước khi hiệu ứng bắt đầu | RAM cao hơn, tải nội dung có thể không dùng |
| **Tải theo nhu cầu (on demand)** | Khi người chơi thực sự mở màn hình, chọn vật phẩm, tới boss | Không trả chi phí cho nội dung hiếm gặp | Lần đầu có thể chậm; cần loading/fallback |
| **Cache runtime** | Giữ kết quả đã tải để tái sử dụng | Không phải load/decode lại cho các lần dùng liên tiếp | Giữ asset và dependency quá lâu |
| **Cache download** | Giữ AssetBundle đã tải trên thiết bị | Giảm tải mạng ở lần sau | Vẫn phải **nạp asset vào RAM** khi sử dụng |

Một asset có thể áp dụng **nhiều chiến lược ở các giai đoạn khác nhau**. Chẳng hạn boss ban đầu tải theo nhu cầu khi người chơi gần cổng, sau đó được cache trong suốt trận đánh. Không nên chia tất cả asset thành ba thư mục cố định “Preload/Cache/OnDemand” rồi coi chiến lược đó là bất biến.

### Ví dụ quyết định cho một màn chơi

| Nhóm nội dung | Chính sách gợi ý | Phạm vi giữ |
| --- | --- | --- |
| UI/HUD luôn hiển thị | Preload trước khi mở gameplay | Trong lúc HUD/màn cần dùng |
| Prefab lính canh xuất hiện liên tục | Preload một lần, tạo nhiều instance | Trong Scene hoặc giai đoạn chiến đấu |
| Boss chưa chắc người chơi chạm tới | Nạp khi tiếp cận cổng; có màn báo chờ nếu cần | Từ lúc chuẩn bị tới khi rời trận |
| Thẻ thông tin vật phẩm hiếm | Load khi mở chi tiết, có placeholder | Trong lúc UI/asset còn được sử dụng |
| Nhạc nền cả màn | Preload/stream theo chiến lược audio | Khi âm thanh đang phát hoặc sẽ phát ngay |
| Gói nội dung remote lớn | Hỏi quyền download và tải dependencies khi thuận tiện | Disk cache; RAM chỉ khi thực sự sử dụng |

## 3. Một vòng đời asset gồm nhiều giai đoạn

~~~text
Asset nguồn và import settings
          |
          v
Build Addressables content/catalog + bundles
          |
          v
Resolve key / AssetReference / dependencies
          |
          v
Download (nếu remote và chưa có cache)
          |
          v
Load asset vào RAM (AsyncOperationHandle)
          |
          +----> Cache scope nắm handle
          |
          v
Instantiate prefab / gán Sprite / phát AudioClip
          |
          v
Không còn consumer/instance sử dụng
          |
          v
Destroy instance, bỏ reference, Release handle
          |
          v
Asset và bundle đủ điều kiện unload khi ref count = 0
~~~

**Download không đồng nghĩa load asset vào RAM.** Một bundle có sẵn trong cache đĩa vẫn có thể cần mở bundle, nạp texture/mesh/audio, giải mã hoặc tạo GPU resource khi lần đầu được sử dụng. Tương tự, sau `Addressables.Release`, bộ nhớ không phải lúc nào cũng giảm ngay: có thể còn **reference khác hoặc bundle dependency** đang được giữ; hệ thống giải phóng theo ref count và vòng đời thực tế.

### 3.1. Chọn công cụ

| Công cụ/cách tải | Phù hợp khi | Cảnh báo |
| --- | --- | --- |
| Tham chiếu trực tiếp trong Scene/Prefab | Asset nhỏ và luôn cần cùng đối tượng | Phụ thuộc trực tiếp có thể khiến nội dung được nạp sớm theo Scene |
| `Resources.Load` / `Resources.LoadAsync` | Dự án nhỏ, công cụ hoặc nội dung có phạm vi hạn chế | Dễ khó quản lý nội dung trong Resources khi dự án lớn; không tự có hệ bundle remote/ref count như Addressables |
| **Addressables** | Load theo key/reference, bundle dependencies, nội dung local/remote và release có kiểm soát | Phải cân đối từng load/release và kiểm tra group/build configuration |
| `SceneManager.LoadSceneAsync` | Scene được đưa vào cấu hình build theo cách truyền thống | Không tự quản lý vòng đời các asset Addressables bạn tải riêng |
| `Addressables.LoadSceneAsync` | Scene được đánh dấu Addressable và cần quản lý qua Addressables | Cần lưu handle/kết quả và unload đúng phương thức |

Với game có nhiều prefab, nhân vật, camera, âm thanh và Scene như GAME_UNITY, ví dụ dưới đây dùng **Addressables package**. Tên API/Inspector có thể khác theo phiên bản Unity và Addressables, vì vậy kiểm tra phiên bản package đang dùng trước khi đưa code vào sản phẩm.

## 4. Thiết lập Addressables và tên key rõ ràng

1. Cài package **Addressables** qua Package Manager nếu dự án chưa có.
2. Mở cửa sổ **Addressables Groups**, tạo hoặc kiểm tra settings và group.
3. Đánh dấu prefab `GuardEnemy.prefab`, `BossEnemy.prefab` là Addressable và đặt address ổn định, ví dụ `prefabs/enemy-guard` và `prefabs/enemy-boss`.
4. Gán asset vào group phù hợp với chiến lược phát hành: local với nội dung luôn có sẵn, remote với nội dung dự kiến tải sau. **Remote group cần cấu hình build/load paths và host nội dung**, không phải chỉ bấm “Remote” trong tên group.
5. Build Addressables content khi cần và kiểm tra build/player load được asset. Chạy Play Mode với chế độ mô phỏng/built content phù hợp để phát hiện vấn đề thực về bundle, không chỉ chế độ dùng Asset Database.

**Key cần ổn định:** string address dễ minh họa nhưng cũng dễ gõ sai; trong sản phẩm, `AssetReferenceGameObject` hoặc một catalog định danh được quản lý sẽ giảm lỗi. Không dùng `GameObject.name` sau instantiate làm key cache: clone có thể mang tên khác hoặc nhiều prefab trùng tên.

**Không tổ chức bundle một cách tùy tiện:** hai prefab có texture/shader chung có thể cùng giữ dependencies. Chia asset vào bundle quá nhỏ làm tăng số bundle và overhead; gom mọi asset vào một bundle quá lớn khiến load một món nhỏ kéo theo nhiều dữ liệu không cần. Dùng Build Layout Report và công cụ phân tích nội dung theo phiên bản để kiểm tra phụ thuộc trùng lặp, không chỉ đếm số address.

## 5. Ref count và quyền sở hữu: phần dễ sai nhất

Giả sử gọi:

~~~csharp
AsyncOperationHandle<GameObject> handle =
    Addressables.LoadAssetAsync<GameObject>(
        "prefabs/enemy-guard");

yield return handle;

if (handle.Status == AsyncOperationStatus.Succeeded)
{
    GameObject instance = Object.Instantiate(handle.Result);
}

// Chỉ release sau khi không còn instance/consumer dựa vào asset.
Addressables.Release(handle);
~~~

Đoạn trên minh họa cách gọi API trong một **coroutine đã có** `using UnityEngine.AddressableAssets`, `using UnityEngine.ResourceManagement.AsyncOperations` và `using UnityEngine`. **Không nên copy nguyên thứ tự Destroy/Release như một routine spawn hoàn chỉnh**: nếu instance vẫn còn sống khi `Release(handle)` được gọi, Addressables **không biết** instance do `Object.Instantiate` tự tạo đang dùng prefab và dependencies.

Các nguyên tắc sở hữu:

- Mỗi lần gọi `LoadAssetAsync` thường tạo **một quyền nắm giữ cần được Release**, kể cả khi Addressables tái sử dụng nội bộ tác vụ và assets.
- Nhiều request cùng key trong **cache ứng dụng** nên dùng chung một **handle do cache sở hữu**, thay vì mỗi caller tự load/release không thống nhất.
- `AsyncOperationHandle` có thể giữ asset và bundle dependencies trong hệ Addressables; đặt tham chiếu C# thành `null` **không tự giảm ref count**.
- `Addressables.Release(handle)` được gọi **một lần cho mỗi quyền nắm giữ của cache** khi thật sự không còn consumer.
- Với prefab clone tạo bằng `Object.Instantiate`, phải **Destroy các clone rồi mới release handle gốc** sau khi Unity hoàn tất destruction.
- Nếu dùng `Addressables.InstantiateAsync`, đối tượng được theo dõi qua cơ chế Addressables. Khi xong, dùng `Addressables.ReleaseInstance` (truyền instance hoặc handle đúng cách) thay vì chỉ `Object.Destroy`.

### 5.1. So sánh hai cách instantiate

| Cách | Tạo instance | Dọn instance | Khi nào dùng |
| --- | --- | --- | --- |
| `Addressables.InstantiateAsync` | Addressables load và tạo instance | `Addressables.ReleaseInstance` theo quy tắc handle tracking | Spawn không quá dày, muốn Addressables sở hữu vòng đời instance |
| `LoadAssetAsync<GameObject>` rồi `Object.Instantiate` | Load prefab một lần, tạo clone đồng bộ theo nhu cầu | `Object.Destroy` cho clone; giữ/release **handle prefab** theo scope | Spawn nhiều clone cùng prefab, object pooling, muốn chủ động cache |

Không gọi `ReleaseInstance` cho một clone tạo từ `Object.Instantiate` và coi là đã xử lý xong ref count. Ngược lại, nếu dùng `InstantiateAsync` với `trackHandle = false`, cần lưu **handle instance** để release đúng; không chỉ giữ GameObject.

## 6. Ví dụ C#: cache prefab theo một màn chơi

Ta xây `ScopedPrefabCache` làm **owner** của những handle được nạp. Cache sống trong phạm vi một màn/encounter, không là singleton tồn tại vĩnh viễn. Một key chỉ được `LoadAssetAsync` **một lần** trong cache, kể cả khi nhiều caller yêu cầu trong lúc load.

### 6.1. ScopedPrefabCache

Tạo file **`ScopedPrefabCache.cs`** trên một GameObject `LevelAssetScope`:

~~~csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class ScopedPrefabCache : MonoBehaviour
{
    private readonly Dictionary<string, AsyncOperationHandle<GameObject>>
        loaded = new Dictionary<string, AsyncOperationHandle<GameObject>>();

    private readonly HashSet<GameObject> spawned =
        new HashSet<GameObject>();

    private bool closing;
    private bool released;

    // Preload: gọi trước lúc cần prefab. Request trùng key
    // sẽ cùng chờ một handle, không tạo thêm LoadAssetAsync.
    public void Preload(string key, Action<bool> onReady)
    {
        if (closing || string.IsNullOrWhiteSpace(key))
        {
            onReady?.Invoke(false);
            return;
        }

        StartCoroutine(LoadRoutine(key, onReady));
    }

    private IEnumerator LoadRoutine(string key, Action<bool> onReady)
    {
        if (!loaded.TryGetValue(key, out var handle))
        {
            handle = Addressables.LoadAssetAsync<GameObject>(key);
            loaded.Add(key, handle);
        }

        // Hoạt động cả khi handle đã hoàn tất hoặc đang tải.
        yield return handle;

        bool succeeded = !closing &&
            handle.IsValid() &&
            handle.Status == AsyncOperationStatus.Succeeded &&
            handle.Result != null;

        if (!succeeded && !closing)
        {
            Debug.LogWarning("Không tải được prefab: " + key, this);
        }

        onReady?.Invoke(succeeded);
    }

    public void Spawn(
        string key,
        Vector3 position,
        Quaternion rotation,
        Action<GameObject> onSpawned)
    {
        if (closing || string.IsNullOrWhiteSpace(key))
        {
            onSpawned?.Invoke(null);
            return;
        }

        StartCoroutine(SpawnRoutine(
            key, position, rotation, onSpawned));
    }

    private IEnumerator SpawnRoutine(
        string key,
        Vector3 position,
        Quaternion rotation,
        Action<GameObject> onSpawned)
    {
        bool ok = false;
        yield return LoadRoutine(key, value => ok = value);

        if (!ok || closing ||
            !loaded.TryGetValue(key, out var handle) ||
            !handle.IsValid() ||
            handle.Status != AsyncOperationStatus.Succeeded)
        {
            onSpawned?.Invoke(null);
            yield break;
        }

        // Clone đồng bộ từ prefab đã được cache.
        GameObject instance = Instantiate(
            handle.Result, position, rotation);

        spawned.Add(instance);
        onSpawned?.Invoke(instance);
    }

    public void Despawn(GameObject instance)
    {
        if (instance != null && spawned.Remove(instance))
        {
            Destroy(instance);
        }
    }

    // Gọi tại ranh giới kết thúc encounter/màn.
    // Sau CloseScope không tái sử dụng component này.
    public void CloseScope()
    {
        if (!closing)
        {
            StartCoroutine(CloseRoutine());
        }
    }

    private IEnumerator CloseRoutine()
    {
        closing = true; // Chặn request mới.

        // Chờ các tác vụ load đang dùng handle hoàn tất.
        while (HasPendingLoads())
        {
            yield return null;
        }

        foreach (GameObject instance in spawned)
        {
            if (instance != null) Destroy(instance);
        }

        spawned.Clear();

        // Cho Destroy có cơ hội hoàn tất trước khi Release.
        yield return null;

        ReleaseAllHandles();
        released = true;
    }

    private bool HasPendingLoads()
    {
        foreach (var handle in loaded.Values)
        {
            if (handle.IsValid() && !handle.IsDone)
            {
                return true;
            }
        }

        return false;
    }

    private void ReleaseAllHandles()
    {
        foreach (var handle in loaded.Values)
        {
            if (handle.IsValid())
            {
                Addressables.Release(handle);
            }
        }

        loaded.Clear();
    }

    private void OnDestroy()
    {
        if (released) return;

        // Fallback khi Scene bị unload bất ngờ.
        // Quy trình bình thường nên gọi CloseScope trước.
        closing = true;
        foreach (GameObject instance in spawned)
        {
            if (instance != null) Destroy(instance);
        }

        spawned.Clear();
        ReleaseAllHandles();
        released = true;
    }
}
~~~

**Giải thích các quyết định:**

1. `loaded` là **cache của một scope**: giá trị là handle, không chỉ GameObject. Cache nắm giữ đúng một quyền load cho mỗi key, và không giải phóng khi caller đầu tiên kết thúc.
2. `LoadRoutine` được dùng cho cả preload lẫn spawn. Nếu hai yêu cầu cùng key tới trong một khoảng ngắn, cả hai chờ **cùng handle**.
3. Khi load thất bại, handle vẫn nằm trong dictionary đến lúc đóng scope. Vì vậy lần gọi lại trong cùng scope **không tự thử tải lại**. Trong sản phẩm, nếu muốn Retry sau mất mạng, phải thiết kế trạng thái lỗi và chỉ release/xóa handle thất bại khi **không còn người đang chờ**, rồi bắt đầu request mới.
4. `SpawnRoutine` tạo clone sau khi handle thành công. `spawned` lưu tất cả clone do cache tạo để quản lý thời điểm hủy. Với pooling, thay `Instantiate/Destroy` bằng pool nhưng vẫn cần giữ handle prefab cho đến khi pool được dọn.
5. `CloseRoutine` **chặn request mới**, đợi load đang chạy xong, hủy các clone do scope quản lý, qua một frame rồi mới `Release` handles. Cách này bảo vệ nguyên tắc không release prefab khi clone vẫn dùng dependencies.
6. `OnDestroy` là đường dọn khẩn cấp khi Scene unload; nó không thay thế quy trình CloseScope có thứ tự. Một game có nhiều hệ đang giữ clone/handle phải phối hợp các owner trước khi hủy scope.

**Phạm vi giới hạn:** Đây là ví dụ giáo dục cho **prefab được cache trong một màn**. Nó không có timeout, retry nhiều lần, ưu tiên tải, huỷ mạng, hạn mức số tác vụ song song hay quản lý consumer bên ngoài. Nếu gameplay tự hủy clone mà không gọi `Despawn`, cache vẫn có thể giữ tham chiếu Unity đã bị hủy đến lúc CloseScope; nên thống nhất owner hoặc đăng ký callback despawn khi làm hệ pooling hoàn chỉnh.

### 6.2. Dùng cache trong một Scene

Tạo file **`LevelAssetFlow.cs`** trên GameObject điều phối màn:

~~~csharp
using UnityEngine;

public sealed class LevelAssetFlow : MonoBehaviour
{
    [SerializeField] private ScopedPrefabCache cache;
    [SerializeField] private Transform guardSpawn;
    [SerializeField] private Transform bossSpawn;

    private const string GuardKey = "prefabs/enemy-guard";
    private const string BossKey = "prefabs/enemy-boss";

    private void Start()
    {
        if (cache == null) return;

        // Địch phổ thông thường có mặt ngay khi bắt đầu màn.
        cache.Preload(GuardKey, ready =>
        {
            if (!ready || guardSpawn == null) return;

            cache.Spawn(
                GuardKey,
                guardSpawn.position,
                guardSpawn.rotation,
                instance =>
                {
                    if (instance == null)
                    {
                        Debug.LogWarning("Không spawn được guard.");
                    }
                });
        });
    }

    // Gọi từ trigger khu vực gần cổng boss.
    public void PrepareBoss()
    {
        if (cache == null) return;

        cache.Preload(BossKey, ready =>
        {
            if (ready)
            {
                Debug.Log("Boss prefab đã sẵn sàng.");
                // Có thể bật nút mở cổng hoặc chuyển trạng thái UI.
            }
        });
    }

    // Chỉ gọi khi người chơi bắt đầu encounter.
    public void SpawnBoss()
    {
        if (cache == null || bossSpawn == null) return;

        cache.Spawn(
            BossKey,
            bossSpawn.position,
            bossSpawn.rotation,
            instance =>
            {
                if (instance == null)
                {
                    // UI có thể thông báo tải thất bại/cho phép Retry.
                    Debug.LogWarning("Boss chưa sẵn sàng.");
                }
            });
    }

    // Sau khi mọi consumer đã kết thúc, chuẩn bị rời màn.
    public void EndLevel()
    {
        cache?.CloseScope();
    }
}
~~~

`PrepareBoss()` thể hiện **preload theo dự báo nhu cầu**: người chơi gần cổng mới chuẩn bị boss. Nếu họ bỏ đi, scope vẫn giữ prefab đến khi đóng. Khi phát hành, có thể thêm **TTL hoặc cơ chế eviction** khi cache vượt ngân sách; ví dụ không làm điều này để tránh release prefab trong khi còn clone sống.

`SpawnBoss()` luôn có nhánh tải theo nhu cầu, nên vẫn hoạt động nếu quên gọi `PrepareBoss()`; đổi lại phải chờ tải xong trước khi callback nhận instance. Trong game thực, hãy giữ cổng đóng/màn loading cho tới khi callback thành công, không giả định `Spawn` hoàn tất ngay trong cùng frame.

## 7. Tải theo nhu cầu và cache policy trong game lớn

Cache cần có **phạm vi sở hữu và điều kiện eviction**, không chỉ một dictionary toàn cục:

| Phạm vi | Tài nguyên phù hợp | Khi nào giải phóng |
| --- | --- | --- |
| Một popup UI | Icon/portrait lớn chỉ dùng khi xem chi tiết | Sau khi popup đóng và UI không còn giữ tham chiếu |
| Một encounter | Prefab boss và hiệu ứng đặc biệt | Sau khi trận đấu kết thúc và instance/pool được dọn |
| Một Scene | Kẻ địch phổ biến, âm thanh nền, môi trường | Sau khi Scene/consumer đã hoàn tất và rời màn |
| Cả phiên ứng dụng | Một số UI nền, font dùng thường xuyên | Khi shutdown hoặc khi thiết kế cho phép giảm cache |

**Giữ handle không phải là object pooling.** Cache asset tránh phải load prefab/texture lại; pooling tránh phải `Instantiate/Destroy` GameObject liên tục. Một trò chơi có nhiều đạn có thể cần **cả hai**: cache prefab và duy trì pool đạn. Khi pool còn object đang giữ Renderer/AudioClip, handle tương ứng vẫn phải có chủ sở hữu.

### 7.1. Quy tắc chống load trùng và thất bại

Trong một cache production, mỗi key thường cần state:

~~~text
Unloaded
   |
   v  Request(key)
Loading  ----- failure -----> Failed
   |                             |
   | success                     '-- Retry có backoff khi hợp lệ
   v
Ready (resident)
   |
   +---- Acquire/Use -> Consumers
   |
   v  Không còn consumer + eviction policy
Releasing -> Unloaded
~~~

Không cho hai request đồng thời tạo hai tác vụ tải riêng chỉ vì cả hai thấy key “chưa Ready”: trạng thái **Loading phải được ghi lại ngay khi bắt đầu request**. Đồng thời, không release một handle khi còn caller chờ nó. Nếu người chơi rời UI giữa chừng, **bỏ qua kết quả/callback** là chính sách thường dễ thực hiện hơn cố xem `StopCoroutine` là đã hủy một tác vụ Addressables đang tải.

**Cancellation không có nghĩa tải lập tức dừng:** một số thao tác đã gửi tới subsystem hoặc mạng có thể tiếp tục; sau khi kết thúc, owner phải release kết quả dù caller không còn quan tâm. Điều khiển bằng token/generation ID và xác minh callback còn thuộc đúng màn/popup sẽ tránh spawn nhầm vào Scene mới.

### 7.2. Khi nào nên giữ lại và khi nào nên thải cache?

| Tín hiệu | Quyết định thường hợp lý |
| --- | --- |
| Asset được dùng liên tục trong vài giây | Cache để tránh nạp đi nạp lại |
| Asset lớn, dùng đúng một lần trong cả màn | Load khi cần, release sau khi consumer xong |
| Sắp vào khu vực có nhiều hiệu ứng cùng loại | Preload trước khi mở cổng, có loading feedback |
| Sắp rời Scene | Giải phóng các handle thuộc Scene sau khi dọn consumer |
| Gần memory budget | Thải asset ít khả năng dùng lại, nhưng chỉ khi không còn consumer |
| Thiết bị có ít RAM hoặc dễ bị hệ điều hành đóng | Giảm lượng preload và cache lâu, thử trên máy cấu hình thấp |

Một chính sách LRU thuần “lâu không dùng thì release” **không đủ** nếu LRU không biết object còn đang sử dụng asset. Production cache thường kết hợp **last-used + ref count/leases + pinned assets + budget**.

## 8. Remote content: tải trước dependencies không có nghĩa giữ RAM

Addressables hỗ trợ nội dung remote qua catalog/bundle đã cấu hình. Có thể **download trước dependencies** vào cache tải xuống để người chơi khỏi chờ mạng đúng lúc gặp boss.

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class RemoteContentWarmup : MonoBehaviour
{
    // Ví dụ label/address của gói nội dung đã được build/host.
    [SerializeField] private string contentKey = "boss-content";

    public IEnumerator DownloadAfterConsent()
    {
        var sizeHandle = Addressables.GetDownloadSizeAsync(contentKey);
        yield return sizeHandle;

        bool sizeOk =
            sizeHandle.Status == AsyncOperationStatus.Succeeded;
        long bytes = sizeOk ? sizeHandle.Result : -1;
        Addressables.Release(sizeHandle);

        if (!sizeOk)
        {
            Debug.LogWarning("Không lấy được dung lượng tải.");
            yield break;
        }

        // Với ứng dụng thực, HIỂN THỊ dung lượng và hỏi đồng ý
        // của người dùng trước khi gọi phần download bên dưới.
        Debug.Log("Cần tải thêm " + bytes + " byte.");

        var download = Addressables.DownloadDependenciesAsync(
            contentKey, false);
        yield return download;

        bool success =
            download.Status == AsyncOperationStatus.Succeeded;
        Addressables.Release(download);

        Debug.Log(
            success ? "Đã tải dependencies." : "Tải nội dung thất bại.");
    }
}
~~~

**Chú ý về API:** khi gọi `GetDownloadSizeAsync` cần release **handle truy vấn kích thước**; `DownloadDependenciesAsync` cũng có handle phải release nếu không chọn chế độ tự release. Ví dụ cố ý gọi sau một phương thức tên `DownloadAfterConsent` nhưng **chưa cài UI xin phép thực sự**: trong dự án cần tách hỏi quyền, đo bộ nhớ trống/mạng và chỉ chạy coroutine download khi đã được đồng ý.

`GetDownloadSizeAsync` thường trả **0** khi các dependencies cần thiết đã được cache tải xuống trong điều kiện hỗ trợ tương ứng, nhưng kết quả còn phụ thuộc platform và catalog/bundle hiện tại. **0 byte tải xuống không có nghĩa prefab đang nằm trong RAM**. Sau khi download, vẫn có thể cần `LoadAssetAsync` để nạp asset và tạo instance.

**Không lạm dụng xóa cache đĩa:** `Addressables.ClearDependencyCacheAsync` dùng để dọn bundles cache liên quan đến key khi phù hợp; xóa cache vô cớ khiến lần chơi sau phải tải lại qua mạng. Cập nhật remote content còn cần catalog, versioning, CDN, offline fallback và chiến lược pin content cho một phiên chơi; không xử lý bằng cách luôn clear cache mỗi lần khởi động.

## 9. Tính ngân sách peak memory trước khi preload

Một dự án không nên chọn preload chỉ bằng cảm giác “máy thử thấy ổn”. Dùng ước tính đơn giản:

\[
M_{\mathrm{peak}} =
M_{\mathrm{baseline}} +
M_{\mathrm{resident\ cache}} +
M_{\mathrm{transition}} +
M_{\mathrm{reserve}}
\]

Trong đó:

- `baseline`: hệ đang chạy (Scene, UI, player, hệ thống nền) trước preload.
- `resident cache`: chi phí tài nguyên dự định giữ thêm.
- `transition`: đỉnh bộ nhớ bổ sung trong lúc tải/giải nén/chuyển cảnh, trước khi asset cũ rời RAM.
- `reserve`: khoảng dự phòng cho biến động thiết bị và những hệ khác.

Ví dụ trên một mục tiêu thử nghiệm với ngân sách **256 MiB**:

| Hạng mục | MiB |
| --- | ---: |
| Baseline của Scene | 140 |
| Cache địch phổ thông và UI | 48 |
| Peak tạm khi chuyển encounter | 36 |
| Reserve | 24 |
| **Dự đoán đỉnh** | **248** |

Theo ước tính, còn **8 MiB** dự phòng dưới mốc 256. Nếu preload thêm boss nặng **24 MiB** mà mọi thành phần khác không đổi, đỉnh thành **272 MiB**, vượt ngân sách **16 MiB**. Phương án có thể là chuyển boss sang load theo nhu cầu sau khi giải phóng 24 MiB asset không dùng, hoặc cắt/stream nội dung. Không suy diễn 248 MiB là chắc chắn an toàn: số baseline/peak phải được **đo trên máy thật**, có thể gồm memory native/GPU và fragmentation.

### 9.1. Hàm tính ngân sách test được

Tạo file **`AssetMemoryBudget.cs`**:

~~~csharp
using System;

public static class AssetMemoryBudget
{
    // Đơn vị đầu vào và kết quả: MiB; chỉ là ước lượng kế hoạch.
    public static long EstimatePeakMiB(
        long baseline,
        long residentCache,
        long transitionPeak,
        long reserve)
    {
        if (baseline < 0 || residentCache < 0 ||
            transitionPeak < 0 || reserve < 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(baseline), "Bộ nhớ không thể âm.");
        }

        return checked(
            baseline + residentCache + transitionPeak + reserve);
    }

    public static bool Fits(
        long budgetMiB,
        long estimatedPeakMiB)
    {
        return budgetMiB >= 0 &&
               estimatedPeakMiB >= 0 &&
               estimatedPeakMiB <= budgetMiB;
    }
}
~~~

NUnit test trong **EditMode Test Assembly**:

~~~csharp
using NUnit.Framework;

public sealed class AssetMemoryBudgetTests
{
    [Test]
    public void PreloadPlan_FitsTargetButExtraBossDoesNot()
    {
        long original = AssetMemoryBudget.EstimatePeakMiB(
            140, 48, 36, 24);
        long withBoss = AssetMemoryBudget.EstimatePeakMiB(
            140, 72, 36, 24);

        Assert.AreEqual(248, original);
        Assert.IsTrue(AssetMemoryBudget.Fits(256, original));
        Assert.AreEqual(272, withBoss);
        Assert.IsFalse(AssetMemoryBudget.Fits(256, withBoss));
    }

    [Test]
    public void NegativeInput_IsRejected()
    {
        Assert.Throws<System.ArgumentOutOfRangeException>(() =>
            AssetMemoryBudget.EstimatePeakMiB(
                140, -1, 36, 24));
    }
}
~~~

Test xác minh phép cộng và chính sách budget, **không đo memory Unity**. AssetBundle dependencies, texture GPU, streaming buffers, AudioClip, native allocations và GC đều có thể làm bộ nhớ thực khác ước lượng.

## 10. Đo và debug vòng đời tải trong build

| Cần đo | Nơi quan sát | Câu hỏi |
| --- | --- | --- |
| Thời gian load lần đầu | Profiler, timestamp quanh operation; Event Viewer nếu có | Key nào gây đợi lâu nhất? |
| Số lần load theo key | Log có kiểm soát, cache counters | Hai caller có tạo hai handle không cần thiết? |
| Trạng thái Addressables ref count | Addressables Event Viewer/profiler theo phiên bản | Có handle nào không được release? |
| Bộ nhớ asset/bundle | Memory Profiler và báo cáo build | Giải phóng scope có giảm resident memory sau khi không còn dependency? |
| Peak khi chuyển cảnh | Memory Profiler/công cụ thiết bị | Scene cũ và Scene mới có cùng nằm trong RAM tại đỉnh không? |
| Frame time và GC Alloc | Unity Profiler trên bản build | Instantiate nhiều clone có gây spike? |
| Remote download | Dung lượng mạng, cache, tỷ lệ lỗi, thời gian chờ | Nội dung đã cache đĩa chưa, có fallback offline không? |

**Không dùng `Resources.UnloadUnusedAssets` như cách chữa mọi lần spike**. Việc unload tài nguyên không dùng có thể tốn thời gian, gây giật và không thay thế thiết kế handle ownership; chỉ cân nhắc tại thời điểm chuyển màn hoặc loading có kế hoạch. Một asset chưa biến mất khỏi biểu đồ RAM ngay sau Release không nhất thiết là leak — còn phải xét bundle dependencies, object references và thời điểm engine thực sự dọn.

### 10.1. Những lỗi dễ xảy ra

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Lần đầu hiện boss bị khựng hình | Chưa preload, decode/upload/Instantiate xảy ra cùng lúc | Chuẩn bị trước cổng, chia công việc, profile chi tiết |
| RAM tăng sau mỗi lượt chơi lại | Handle load không release, pool không dọn hoặc cache scope quá dài | Mirror load/release, owner rõ và kiểm tra Memory Profiler |
| Prefab clone bị thiếu texture sau khi unload | Release handle prefab khi clone tự instantiate vẫn sống | Destroy/hoàn tất clone trước rồi release handle |
| Nhiều hệ cùng gọi một key gây quá nhiều load | Cache không ghi state Loading từ khi bắt đầu | Coalesce request bằng một handle đang chạy |
| Người chơi đóng popup nhưng asset vẫn giữ | UI bị hủy mà cache không release theo scope | Lifecycle UI phải trả lease/close scope |
| Load thất bại và nhấn Retry vẫn thất bại ngay | Cache giữ handle failed, không có chính sách retry | Có trạng thái Failed và cơ chế release rồi request lại khi an toàn |
| Load xong vẫn spawn vào Scene đã rời | Callback cũ không kiểm tra scope/generation | Kiểm tra owner còn active, đóng scope và bỏ kết quả stale |
| Đã download remote mà vẫn tải chậm lúc mở | Disk cache khác RAM, còn decode/dependency/instance | Đo riêng download, load asset và instantiate |
| Xóa cache đĩa rồi game phải tải lại nhiều lần | ClearDependencyCache quá thường xuyên | Chỉ clear theo chính sách cập nhật/dung lượng hợp lệ |
| Loading hiển thị 100% rồi vẫn chờ | Phân biệt download progress và giai đoạn activation/instantiate | Thiết kế UI theo các phase, không gán % giả định |
| Trong Editor ổn nhưng máy mobile hết RAM | Editor khác player build, texture/audio import và GPU khác | Đo đúng build target trên thiết bị tối thiểu |

## 11. Bài thực hành: tải trước Guard, tải Boss khi cần và dọn scope

### Dữ liệu

Tạo một Scene `ForestArena` với prefab `GuardEnemy`, `BossEnemy` và hai Transform spawn. Cả hai prefab được đánh dấu Addressable có key tương ứng `prefabs/enemy-guard` và `prefabs/enemy-boss`. Thêm GameObject `LevelAssetScope` có `ScopedPrefabCache`; thêm `LevelAssetFlow` vào một GameObject khác và gán các tham chiếu.

Các điều kiện của bài:

- Guard xuất hiện sớm, nên **preload ở đầu màn**.
- Boss chỉ cần khi người chơi tiến vào cổng, nên **preload gần cổng**, spawn khi mở cổng.
- Scope chỉ release handle sau khi clone/consumer thuộc scope được dọn.
- Có màn/nhãn hiển thị trạng thái loading nếu prefab chưa sẵn sàng; không giả định mọi asset đã load trong một frame.

### Các bước

1. Mở Play Mode với chế độ Addressables phù hợp. Xác nhận `Start` gọi preload Guard, sau khi hoàn thành mới spawn Guard.
2. Gọi `PrepareBoss()` tại một trigger gần cổng, sau đó `SpawnBoss()` khi người chơi vào phòng boss. Kiểm tra boss chỉ xuất hiện **sau khi load thành công**.
3. Gọi `SpawnBoss()` mà chưa gọi `PrepareBoss()`. Theo dõi đường load **on demand** và độ trễ so với lượt đã preload.
4. Thử bấm mở cổng hai lần rất nhanh. Dùng log hoặc Event Viewer xem cache có phát sinh **hai lần `LoadAssetAsync` cho cùng key** hay không.
5. Thử dùng `Despawn` dọn clone do cache tạo; sau đó gọi `EndLevel()` và xác nhận cache release các handle. Không gọi `Spawn` sau khi scope đã đóng.
6. Thử nhập sai một address để quan sát nhánh lỗi. Sau đó sửa key và chạy lại scope mới; thảo luận chính sách retry khi key tồn tại nhưng mạng tạm mất.
7. Dùng Memory Profiler so sánh trước preload, sau preload và sau đóng scope trên **build thiết bị đích**. Không kết luận leak chỉ vì RAM không giảm ngay một frame.
8. Chạy `AssetMemoryBudgetTests` và tính phương án preload thêm boss theo dữ liệu 256 MiB ở mục 9.

### Câu hỏi tự đối chiếu

| Câu hỏi | Kết quả |
| --- | --- |
| Guard được tải lúc nào? | Khi khởi động scope ở đầu màn; spawn sau callback thành công. |
| Nếu Boss được preload trước khi mở cổng? | `SpawnBoss` dùng lại handle đã lưu, không yêu cầu một load mới cho cùng key. |
| Nếu Boss chưa preload? | `SpawnBoss` tải theo nhu cầu rồi mới instantiate. |
| Hai request Boss cùng key trong khi load? | Cùng chờ một handle do dictionary giữ (theo ví dụ). |
| Có thể release handle ngay khi prefab clone vừa Instantiate không? | **Không** trong kiến trúc manual Instantiate này, vì clone còn dùng dependencies. |
| Tải dependencies remote xuống cache có nạp sẵn boss vào RAM không? | **Không**; load asset là giai đoạn khác. |
| Peak budget ban đầu? | **248 MiB**, nhỏ hơn ngân sách 256 MiB, còn 8 MiB theo ước tính. |
| Thêm 24 MiB boss vào cache lúc peak? | **272 MiB**, vượt ngân sách 16 MiB. |
| Khi nào được clear scope? | Sau khi logic gameplay ngừng dùng object và clone/pool đã được dọn. |

**Gợi ý mở rộng:** thay GameObject boss bằng một popup UI chứa Sprite Addressable và đóng popup khi người dùng nhấn Back. Hãy thiết kế **consumer lease**: UI giữ quyền dùng Sprite cho đến khi bỏ liên kết `Image.sprite` và release đúng handle. Nhờ vậy, một người chơi mở/đóng popup nhiều lần sẽ không làm mất texture khi vẫn còn UI khác đang dùng nó.

## 12. Kết luận thiết kế

**Preload để giảm độ trễ ở thời điểm cần, load on demand để không trả giá cho nội dung không dùng, và cache theo scope để tái sử dụng mà không giữ RAM vô hạn.** Trong Addressables, handle là bằng chứng của **quyền sở hữu tài nguyên**: mỗi load cần release tương ứng, nhưng phải dọn consumer/instance trước khi thả quyền nắm giữ. Phân biệt cache RAM với bundle cache tải xuống, gộp các request trùng key, định nghĩa rõ các trạng thái Loading/Ready/Failed/Releasing và đo peak memory/frame time trên build chạy ở thiết bị mục tiêu. Đây là nền tảng để quản lý prefab, âm thanh, hình ảnh và Scene có khả năng mở rộng, ổn định khi phát hành game Unity.
