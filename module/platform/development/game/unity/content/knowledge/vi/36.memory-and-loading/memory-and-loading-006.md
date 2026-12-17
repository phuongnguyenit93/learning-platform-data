# Giải phóng tài nguyên tải động theo vòng đời thực tế trong Unity

## 1. Vấn đề: đóng màn hình không có nghĩa tài nguyên đã rời bộ nhớ

Trong game Unity, người chơi mở **Inventory**, xem 30 icon vật phẩm, đóng menu, vào trận đánh có 20 Enemy rồi quay về thị trấn. Sau vài vòng chuyển scene, bộ nhớ tăng dần; một số texture vẫn còn dù UI đã bị ẩn, và đôi lúc prefab Enemy bị mất vật liệu sau khi trở về từ scene khác.

Hai lỗi trông đối lập nhưng thường cùng gốc:

- **Giữ quá lâu:** một đối tượng hoặc manager đã hết việc nhưng vẫn nắm handle, reference, object pool hoặc AssetBundle dependency.
- **Giải phóng quá sớm:** asset được release dù UI, clone từ prefab hoặc một hệ thống khác vẫn đang dùng nó.

Bài thuộc chương **Bộ nhớ và tải** của module **GAME_UNITY**. Mục tiêu là thiết kế **thời điểm giải phóng tài nguyên tải động theo vòng đời sử dụng thật**, kết nối scene, GameObject/prefab, C#/MonoBehaviour, UI, đồ họa, âm thanh và kiểm thử bộ nhớ trên thiết bị đích. Những nguyên tắc này không chỉ áp dụng cho Addressables mà còn hữu ích khi làm việc với Resources, AssetBundle, pool và những đối tượng tạo lúc chạy.

Sau bài học, bạn có thể:

- Vẽ quan hệ **asset → instance → consumer → owner → thời điểm kết thúc** trước khi gọi API giải phóng.
- Phân biệt `Destroy`, `Addressables.Release`, `ReleaseInstance` và `UnloadSceneAsync`; tránh dùng sai cặp.
- Quản lý load chưa xong, UI đóng giữa chừng, scene unload và callback bất đồng bộ đến muộn.
- Thiết kế vòng đời của **prefab pool** và những tài nguyên chia sẻ giữa các màn hình.
- Dùng **Addressables Profiler, Unity Profiler và Memory Profiler** để phân biệt reference count với mức sử dụng RAM thực.
- Viết mã mẫu với quyền sở hữu rõ, không double release và không để instance tồn tại sau khi owner hết hạn.

**Phiên bản:** Ví dụ dùng API Addressables trong Unity 6 với namespace `UnityEngine.AddressableAssets` và `UnityEngine.ResourceManagement.AsyncOperations`. Tùy phiên bản package, menu của Addressables Profiler/Event Viewer hoặc cách thống kê có thể khác; cần kiểm tra tài liệu đúng package trong project.

## 2. Bắt đầu từ ownership, không bắt đầu từ `Release()`

Một đối tượng hiển thị hình ảnh **không nhất thiết là đối tượng sở hữu asset**. Ví dụ cùng icon thanh kiếm được sử dụng tại Inventory, Shop và Quest Log. Nếu Inventory đóng và release handle chung mà Shop đang mượn, icon có thể bị unload sai thời điểm; nếu cả ba màn hình đều mở handle nhưng không ai release, dữ liệu bị giữ quá lâu.

```text
Định nghĩa / AssetBundle dependency
               ▲
               │ giữ thông qua một hoặc nhiều handle
   ┌───────────┴─────────────┐
   │                         │
InventoryScreenOwner     ShopSessionOwner
   │                         │
   ▼                         ▼
Image.sprite                Item icon view
   │                         │
   └────── chỉ mượn asset ────┘

Khi một owner kết thúc:
  → ngừng consumer dùng asset
  → hủy instance nếu có
  → Release đúng các handle mà owner đã tạo/acquire
  → kiểm chứng dependencies còn owner khác hay không
```

**Quy tắc một dòng:** *Ai tạo/acquire quyền sở hữu thì người đó phải kết thúc quyền ấy, và chỉ sau khi các consumer thuộc quyền sở hữu đó đã ngừng sử dụng tài nguyên.*

### 2.1. Bốn vòng đời cần phân biệt

| Scope/owner | Khi bắt đầu | Khi được phép giải phóng | Ví dụ |
| --- | --- | --- | --- |
| **UI view** | Màn chi tiết item mở | View thực sự đóng, không còn ai dùng sprite do view sở hữu | Portrait của NPC hiện trong hộp thoại |
| **UI/menu session** | Vào hệ thống Inventory/Shop | Thoát cả session, mọi row không còn mượn cache | Icon catalog dùng bởi hàng trăm row |
| **Scene/level** | Vào Arena | Thoát Arena và mọi object từ asset đã được dọn | Enemy, âm thanh level, VFX prefabs |
| **Game session/app** | New Game, đăng nhập hay mở game | Kết thúc session/application theo thiết kế | Player avatar, UI font/atlas dùng liên tục |

`MonoBehaviour.OnDisable` là một **sự kiện kỹ thuật**, không tự định nghĩa hết scope nghiệp vụ: nó có thể xảy ra khi UI ẩn, GameObject tạm tắt để pooling, chuyển scene hoặc component ngừng chạy. Nếu pool dùng `SetActive(false)` cho Enemy, **đừng release prefab asset mỗi lần Enemy bị disable**; pool vẫn sở hữu và có thể bật lại instance đó.

### 2.2. Một bảng ownership trước khi lập trình

| Tài nguyên | Owner chính | Consumer | Sự kiện đóng scope | Hành động |
| --- | --- | --- | --- | --- |
| NPC portrait Sprite | DialogueView | `Image` | Dialogue view rời scene/tắt thật | Clear sprite, release handle |
| Item icons chia sẻ | InventorySession | `ListView` rows | Thoát Inventory session | Unbind rows, release cache sau cùng |
| Guard prefab | ArenaWavePool | 20 clones | Kết thúc Arena/pool | Destroy clones, sau đó Release prefab handle |
| Guard từ `InstantiateAsync` | ArenaSpawnOwner | Từng instance | Despawn hoặc owner đóng | `ReleaseInstance` từng handle |
| Arena scene Addressables | LevelCoordinator | Scene và GameObjects | Chuyển level | `UnloadSceneAsync` cho scene handle |
| BGM xuyên scene | AudioSession | AudioSource | Đổi soundtrack hoặc thoát session | Stop/clear clip, Release clip handle đúng owner |

Nếu một GameObject `DontDestroyOnLoad` vẫn dùng texture/audio từ một scene sắp unload, nó cần **ownership độc lập** giữ asset sống; chỉ chuyển GameObject sang scene khác **không tự làm tăng ref count Addressables**.

## 3. Cặp API phải phù hợp đúng loại tài nguyên

| Cách tạo/tải | Quyền sở hữu được tạo | Cách kết thúc phù hợp | Lỗi thường gặp |
| --- | --- | --- | --- |
| `Addressables.LoadAssetAsync<T>` | Một reference/operation handle của asset | `Addressables.Release(handle)` | Chỉ clear field C# mà không release |
| `Addressables.LoadAssetsAsync<T>` | Handle giữ tập kết quả và dependencies | `Addressables.Release(handle)` | Quên release cả khi một phần load thất bại |
| `Addressables.InstantiateAsync` | Handle cho **một instance** được Addressables tạo | `Addressables.ReleaseInstance(handle)` | Dùng mỗi `Destroy(go)` rồi không giải phóng handle |
| `Addressables.LoadSceneAsync` | Scene load handle và dependency scope | `Addressables.UnloadSceneAsync(...)` theo policy | Release asset lẻ nhưng scene vẫn loaded |
| `Object.Instantiate(loadedPrefab)` | Unity clone, **không tăng** Addressables ref count | `Destroy(clone)`; giữ prefab load handle cho đến khi hết clones | Release prefab handle khi clone còn sống |
| `Resources.Load<T>` | Asset thuộc quản lý của Resources/Unity | Theo loại asset: `Resources.UnloadAsset` hoặc `UnloadUnusedAssets` khi phù hợp | Gọi `Addressables.Release` lên asset không phải Addressable |
| `AssetBundle.LoadAsset` | Asset từ bundle có lifetime gắn bundle | Quản lý ownership và `AssetBundle.Unload` có chủ đích | Unload bundle khi clone còn dùng dependency |

**Đừng dùng “có reference C#” làm tiêu chí duy nhất.** Một handle Addressables là `struct`, có thể bị copy vào nhiều biến, nhưng **copy struct không làm tăng reference count**. Chỉ acquire/load hợp lệ hoặc API giữ quyền được thiết kế cho chuyện đó mới tạo thêm ownership.

### 3.1. `Release` không nhất thiết giải phóng RAM ngay

Addressables dùng **reference count** cho asset và dependency (thường là AssetBundle). Khi count về 0, asset **đủ điều kiện** được giải phóng; việc dỡ khỏi bộ nhớ còn phụ thuộc các asset khác trong bundle, engine lifetime, tài nguyên dùng chung và thời điểm unload. Hai ảnh cùng nằm trong một AssetBundle có thể giữ bundle sống dù một ảnh đã được release.

Giả sử hai owner cùng tải icon `ui/wood`:

| Sự kiện | Số ownership được biểu diễn | Điều chắc chắn biết |
| --- | ---: | --- |
| Inventory mở một handle | 1 | Asset và dependencies đang được yêu cầu |
| Shop mở thêm một handle | 2 | Có thêm một quyền sử dụng |
| Inventory đóng, release đúng một handle | 1 | Shop vẫn có quyền dùng icon |
| Shop đóng, release handle cuối | 0 | Asset đủ điều kiện unload; **RAM chưa chắc giảm ngay** |

Số đếm trên là **mô hình logic minh họa**; công cụ Addressables Profiler còn hiển thị hoạt động phụ thuộc, preload và bundle chung. Nếu kết quả memory không giảm đúng bằng kích thước texture ước tính, **không kết luận ngay có leak**.

### 3.2. `ReleaseInstance` khác `Destroy`

`Addressables.InstantiateAsync` tạo instance và theo dõi reference của dependency. Muốn giải phóng theo đúng API, dùng `Addressables.ReleaseInstance` bằng **handle** hoặc GameObject nếu đã bật cơ chế theo dõi tương ứng. Với `trackHandle: false`, phải **giữ handle** để release; truyền GameObject vào `ReleaseInstance(go)` có thể không thành công.

Ngược lại, GameObject clone bằng `Object.Instantiate` từ một prefab đã `LoadAssetAsync` **không thuộc cơ chế InstantiateAsync**, vì vậy `ReleaseInstance(clone)` không phải đường hủy đúng. Hãy `Destroy(clone)` và giữ asset load handle cho đến khi mọi clone đã không còn sử dụng tài nguyên.

## 4. Chọn đúng thời điểm theo **vòng đời thực**, không chỉ theo callback

### 4.1. Khi mở/đóng màn UI

Giả sử menu Inventory dùng icon từ một catalog:

- Mở UI lần đầu: session owner tải **những icon cần thiết** hoặc một catalog cache có giới hạn.
- Khi cuộn `ListView`, một row có thể được **unbind/rebind** liên tục. Nếu icon thuộc cache của session, row chỉ mượn Sprite và **không tự release cache handle** mỗi lần cuộn.
- Khi đóng một popup chi tiết riêng được thiết kế sở hữu portrait, clear `Image.sprite` rồi release handle của **popup đó**.
- Khi thoát toàn bộ session, bảo đảm không còn row, tooltip, animation hoặc load callback cần icon; sau đó release các handle do session nắm.

**Một panel `CanvasGroup.alpha = 0` không kích hoạt `OnDisable`.** Nếu policy của bạn là “đóng popup thì release”, cần gọi `Close()` từ UI controller hoặc thật sự disable GameObject chứa owner. Đừng xây giả định cleanup dựa trên việc thay alpha.

### 4.2. Khi ra khỏi một level

Quy trình teardown chủ động:

1. **Ngừng phát lệnh mới**: AI/spawner và UI không tạo thêm request.
2. **Hủy hoặc chờ xử lý request còn pending** theo hợp đồng; các callback đến muộn không được spawn object vào scene mới.
3. **Despawn/Destroy hoặc ReleaseInstance** những GameObject được tạo trong level.
4. **Ngừng consumer** của clip, sprite, material và texture (clear component reference khi phù hợp).
5. **Release các load handle** thuộc owner, sau khi các consumer/clone cần thiết đã ngừng dùng.
6. **Unload scene Addressables** hoặc `SceneManager.UnloadSceneAsync` theo hệ thống đã dùng; chuyển ownership của đối tượng sống xuyên scene sang session owner nếu có.
7. Đo **memory và reference counts** sau khi teardown ổn định; đừng gọi `GC.Collect` hay `Resources.UnloadUnusedAssets` liên tục để che một owner bị quên.

**Đừng giả định mọi thứ kết thúc đồng thời:** Unity `Destroy(go)` trong Play Mode thường được thực thi ở cuối chu kỳ frame phù hợp, không ngay tại câu lệnh gọi; nếu phá clone rồi lập tức release dependency trong cùng frame, bạn cần xét thứ tự và lifecycle thực. Với pool tự quản, nên dùng một giai đoạn cleanup có kiểm soát trước khi release asset load handle.

### 4.3. Khi giữ pool cho màn kế tiếp

Một pool được giữ qua hai màn liên tiếp có thể hợp lý nếu cả hai dùng cùng prefab và lần chuyển nhanh. Nếu level A kết thúc rồi level B lập tức cần cùng bundle, release hết rồi load lại sẽ tạo **asset churn**: unload/load liên tục, CPU/IO spike, upload texture và tăng thời gian chờ. Hãy đặt pool/cache ở **session owner** có ngân sách và thời điểm flush rõ, thay vì “giữ mãi mọi thứ cho chắc”.

## 5. Bài toán async: đóng view trước khi tải xong

Giả sử người chơi mở portrait NPC rồi đóng ngay sau **50 ms**, trong khi tải asset mất **300 ms**:

```text
t =   0 ms: View mở → LoadAssetAsync<Sprite>
t =  50 ms: View đóng → ngừng dùng sprite
t = 300 ms: Operation hoàn tất (có thể vẫn chạy)

Điều kiện đúng:
  - View đã đóng không được nhận sprite rồi tự bật lại.
  - Handle thuộc view phải được Release đúng một lần.
  - Không dùng Result từ handle đã Release.
  - Không giả định Release đã hủy network/download ngay lập tức.
```

Addressables operation **không có cơ chế cancel tổng quát** tương đương `CancellationToken.Cancel()` của ứng dụng. `Addressables.Release(handle)` khi op còn pending giảm quyền sở hữu và cho Addressables dọn khi điều kiện cho phép, nhưng **không bảo đảm dừng tải tức thời**. Với kết quả đến muộn, UI cần kiểm tra active scope/generation và không lấy dữ liệu từ handle không còn hợp lệ.

Đừng dùng `WaitForCompletion` ngay trong luồng UI để “tránh race”: nó có thể làm khựng main thread và một số nền tảng/workflow (ví dụ WebGL) có hạn chế. Dùng coroutine hoặc `Completed` callback và giữ quy tắc ownership rõ.

## 6. C# ví dụ 1 — portrait tự release khi scope UI thực sự đóng

**Mục đích:** một popup chi tiết NPC sở hữu **một Sprite Addressables**. Khi popup được enable, load Sprite; khi popup disable, clear UI, unsubscribe callback và release handle, kể cả load chưa xong.

Tạo file `ScopedPortraitView.cs` trong dự án đã cài **Addressables** và **uGUI**:

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

namespace MiniRunner.MemoryLoading
{
    public sealed class ScopedPortraitView : MonoBehaviour
    {
        [SerializeField] private AssetReferenceSprite _portraitReference;
        [SerializeField] private Image _portraitImage;

        private AsyncOperationHandle<Sprite> _handle;
        private bool _ownsHandle;

        private void OnEnable()
        {
            if (_portraitImage != null)
                _portraitImage.sprite = null;

            if (_portraitImage == null ||
                _portraitReference == null ||
                !_portraitReference.RuntimeKeyIsValid())
            {
                Debug.LogWarning(
                    "Thiếu portrait Image hoặc Addressables reference.",
                    this);
                return;
            }

            // Load bằng Addressables trực tiếp, mỗi lượt UI mở
            // có đúng một handle do view sở hữu.
            _handle = Addressables.LoadAssetAsync<Sprite>(
                _portraitReference);
            _ownsHandle = true;
            _handle.Completed += OnPortraitLoaded;
        }

        private void OnPortraitLoaded(
            AsyncOperationHandle<Sprite> completed)
        {
            if (!_ownsHandle || !_handle.Equals(completed))
                return;

            if (completed.Status != AsyncOperationStatus.Succeeded ||
                completed.Result == null)
            {
                Debug.LogWarning("Không tải được NPC portrait.", this);
                ReleaseOwnedHandle();
                return;
            }

            if (isActiveAndEnabled && _portraitImage != null)
                _portraitImage.sprite = completed.Result;
        }

        private void OnDisable()
        {
            // View kết thúc quyền dùng Sprite ở đây.
            if (_portraitImage != null)
                _portraitImage.sprite = null;
            ReleaseOwnedHandle();
        }

        private void ReleaseOwnedHandle()
        {
            if (!_ownsHandle) return;

            _ownsHandle = false;
            _handle.Completed -= OnPortraitLoaded;
            if (_handle.IsValid())
                Addressables.Release(_handle);
        }
    }
}
```

### 6.1. Lắp vào scene

1. Trong **Addressables Groups**, đánh dấu sprite portrait là Addressable.
2. Trong Canvas, tạo `NpcPortraitPopup` có `Image` và gắn `ScopedPortraitView` vào GameObject quản lý popup.
3. Kéo `Image` vào `_portraitImage` và Sprite addressable vào `_portraitReference`.
4. Mở popup bằng `gameObject.SetActive(true)`; đóng bằng `SetActive(false)` để thật sự kích hoạt `OnDisable`.
5. Mở/đóng nhanh trong lúc đang tải; popup **không được tự xuất hiện lại** hoặc gán Sprite sau khi đã đóng.
6. Thử asset lỗi/thiếu, đóng trước khi load xong và mở lại liên tục; so Addressables handle count trong Profiler.

**Vì sao không dùng trực tiếp `_portraitReference.LoadAssetAsync<Sprite>()` nhiều lần?** `AssetReference` có API tiện lợi nhưng một số workflow có hạn chế gọi lại một load operation trên cùng AssetReference trước khi release asset; ví dụ chủ động dùng `Addressables.LoadAssetAsync<Sprite>(reference)` và giữ operation handle riêng cho **từng quyền sở hữu**. Không tạo một handle rồi release lặp ở nhiều nơi.

### 6.2. Giới hạn của ví dụ

- Mẫu phù hợp **view sở hữu riêng Sprite**. Nếu cùng icon dùng bởi hàng trăm inventory rows, **đừng load/release tại mỗi row bind**; dùng cache cấp menu/session để tránh churn.
- `OnDisable` chỉ được coi là **kết thúc scope** vì ta quy định popup bị tắt thật khi đóng. Nếu view chỉ bị ẩn bằng alpha hay chuyển tab nhưng vẫn cần giữ ảnh, hãy thay bằng `Open/Close` explicit theo state UI.
- Khi call `Addressables.Release` lúc pending, operation có thể vẫn tiếp tục trong background; handle không được đọc sau release, callback đã được tháo ra.
- Nếu một owner khác cũng tải cùng asset bằng handle riêng, việc view release **không được phá** quyền sở hữu của owner kia.
- Texture có thể vẫn hiển thị trong Memory Profiler sau release vì bundle chung, cache/engine và tài nguyên khác còn tham chiếu; đừng gọi `Resources.UnloadUnusedAssets` sau mỗi lần đóng popup.

## 7. C# ví dụ 2 — owner cấp level dọn instance kể cả load hoàn tất muộn

**Mục đích:** một Arena tạo từng Guard bằng `Addressables.InstantiateAsync`. Mỗi instance có một **operation handle**. Khi Arena kết thúc, ngừng spawn mới; instance hoàn tất thì release ngay cả khi yêu cầu đã phát từ trước. Script này **không** dùng `Destroy(go)` để thay cho `ReleaseInstance(handle)`.

Tạo file `AddressableArenaSpawnOwner.cs`:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

namespace MiniRunner.MemoryLoading
{
    public sealed class AddressableArenaSpawnOwner : MonoBehaviour
    {
        [SerializeField] private AssetReferenceGameObject _guardPrefab;
        [SerializeField] private Transform _instanceRoot;

        private readonly List<AsyncOperationHandle<GameObject>> _pending =
            new List<AsyncOperationHandle<GameObject>>();
        private readonly List<AsyncOperationHandle<GameObject>> _living =
            new List<AsyncOperationHandle<GameObject>>();

        private bool _closing;

        // Level controller gọi khi game logic quyết định spawn.
        public void SpawnGuard(Vector3 worldPosition)
        {
            if (_closing || !isActiveAndEnabled ||
                _guardPrefab == null ||
                !_guardPrefab.RuntimeKeyIsValid())
                return;

            // trackHandle:false: PHẢI release bằng handle,
            // không dùng ReleaseInstance(gameObject).
            AsyncOperationHandle<GameObject> request =
                Addressables.InstantiateAsync(
                    _guardPrefab,
                    worldPosition,
                    Quaternion.identity,
                    _instanceRoot,
                    trackHandle: false);

            _pending.Add(request);
            request.Completed += OnGuardCreated;
        }

        private void OnGuardCreated(
            AsyncOperationHandle<GameObject> completed)
        {
            completed.Completed -= OnGuardCreated;
            _pending.Remove(completed);

            if (completed.Status != AsyncOperationStatus.Succeeded ||
                completed.Result == null)
            {
                // Failed operation cũng phải giải phóng handle metadata.
                if (completed.IsValid())
                    Addressables.Release(completed);
                return;
            }

            // Arena đóng trong lúc load: đừng thêm Guard vào scene mới.
            if (_closing)
            {
                if (completed.IsValid())
                    Addressables.ReleaseInstance(completed);
                return;
            }

            _living.Add(completed);
        }

        public void CloseArena()
        {
            if (_closing) return;
            _closing = true;

            // Các instance đã hoàn tất được dọn ngay.
            foreach (AsyncOperationHandle<GameObject> handle in _living)
            {
                if (handle.IsValid())
                    Addressables.ReleaseInstance(handle);
            }
            _living.Clear();

            // KHÔNG quên các request đang pending:
            // Completed vẫn được đăng ký và sẽ ReleaseInstance
            // nếu request thành công, hoặc Release nếu thất bại.
        }

        private void OnDestroy()
        {
            // Teardown dự phòng nếu level controller quên gọi.
            CloseArena();
        }
    }
}
```

### 7.1. Phân biệt hai thời điểm

| Thời điểm CloseArena | Ví dụ | Chính sách |
| --- | --- | --- |
| Guard đã load và có instance | 8 handle thành công | `ReleaseInstance` cả 8; list active được xóa |
| Guard còn đang load | 4 request | Để callback xử lý sau completion; không spawn dùng lâu |
| Guard load thất bại | 1 trong 4 pending | `Release` failed operation handle |
| Guard thành công **sau CloseArena** | 3 trong 4 pending | `ReleaseInstance` ngay trong callback; không thêm vào `_living` |

Với mẫu này, **CloseArena không chờ mọi pending operation kết thúc**. Trên một bản game đang tiếp tục chạy, managed delegate của callback vẫn tồn tại để thu hồi result khi hoàn tất; việc giữ callback là có chủ đích, **không được bỏ callback rồi bỏ quên handle**. Nếu ứng dụng thoát hẳn, không thể bảo đảm callback tiếp tục chạy; OS và hệ thống shutdown sẽ thu hồi tài nguyên process.

**Quan trọng về lifetime:** Script chỉ dùng `OnDestroy` làm fallback; để đóng Arena khi chuyển level, **level coordinator nên gọi `CloseArena()` trước khi unload scene** và ngừng hệ thống tạo lệnh spawn. Tạm `SetActive(false)` component vì Pause **không nên** tự quyết định release cả Arena nếu owner thực vẫn còn tồn tại. Nếu muốn cancel toàn bộ pending request ngay, dùng policy release pending handle và detach callback **đúng một lần**, nhưng khi đó không được đọc Result nữa; giải phóng handle không bảo đảm tải bị hủy tức thời.

### 7.2. Tại sao giữ handle thay vì chỉ GameObject?

Trong ví dụ, `trackHandle:false` yêu cầu truyền **handle** vào `ReleaseInstance`. Không gọi `Destroy(completed.Result)` riêng để tránh Addressables vẫn giữ dependency reference count. Nếu project dùng `trackHandle:true` (mặc định), có thể release bằng GameObject theo API, nhưng vẫn nên ghi owner/instance state rõ để không bị hủy hai lần.

Nếu game có **object pooling**, gọi `SetActive(false)` chỉ đưa Guard về pool, **không** nên `ReleaseInstance` ngay. Khi pool cấp Arena đóng, giải phóng toàn bộ instance bằng phương thức phù hợp. Đừng gắn `OnDisable → ReleaseInstance` trên từng Enemy đang dùng pool.

## 8. Trường hợp thứ ba: load một prefab rồi tạo pool bằng `Object.Instantiate`

Khi game tạo hàng trăm projectile từ cùng prefab, `Addressables.InstantiateAsync` cho từng instance có overhead và quản lý nhiều handle. Một phương án hợp lý khác là:

1. **Pool owner** gọi `Addressables.LoadAssetAsync<GameObject>(prefabKey)` **một lần** và giữ đúng một handle cho đến khi pool kết thúc.
2. Chờ op thành công; `Instantiate(loadedPrefab)` tạo một số clone cho pool. Các clone dùng material/mesh/texture từ prefab nhưng **không tự tăng ref count Addressables**.
3. Trong gameplay, bật/tắt clone bằng `SetActive`; đây là trạng thái **đang dùng/đang rảnh**, không phải quyền sở hữu asset.
4. Khi thật sự **hủy pool**, ngừng spawn, trả/hủy mọi active/inactive clone, chờ việc destroy có hiệu lực phù hợp với vòng đời.
5. **Sau cùng** gọi `Addressables.Release(prefabHandle)` đúng một lần, rồi xóa references do pool nắm.

```text
Pool lifetime:

LoadAssetAsync(PFB_Projectile) ───────► prefab handle (owner=pool)
        │
        ├── Object.Instantiate → Clone A ──┐
        ├── Object.Instantiate → Clone B ──┤
        └── Object.Instantiate → Clone C ──┘
                 │                       │
                 └── SetActive(false)    │ clones vẫn tồn tại
                                         │
Đóng pool:
  Stop spawns → Destroy A/B/C → complete destruction
                                      ↓
                                Release(prefab handle)
```

**Không giải phóng prefab load handle khi còn clone:** Addressables không biết các clone tạo qua `Object.Instantiate`, nên bundle/texture có thể bị unload dù các clone vẫn tham chiếu material. Lỗi thường xuất hiện muộn, chẳng hạn material hồng hoặc texture biến mất ở lần quay lại scene.

**Pool rỗng cũng có thể vẫn giữ bộ nhớ:** một pool có **20 inactive clones** vẫn giữ component, mesh, texture/material reference và các tài nguyên phụ thuộc. Dùng profiler để quyết định **giữ ấm**, **thu nhỏ** hay **hủy hẳn pool** khi kết thúc level. Đừng tự coi “inactive” là “unloaded”.

### 8.1. Pool theo cấp level hay cấp session?

| Chính sách | Khi hợp lý | Đánh đổi |
| --- | --- | --- |
| **Level-owned** | Projectile/boss chỉ dùng trong Arena | RAM thấp hơn ngoài Arena, phải preload lại khi quay lại |
| **Session-owned** | Đạn/VFX dùng xuyên nhiều level, chuyển nhanh | Giữ memory dài hơn, tránh asset churn |
| **Shared cache có giới hạn** | Nhiều hệ thống mượn cùng assets | Cần lease/ref-count riêng và chiến lược eviction |

Một cache chỉ phát `Sprite`/prefab cho consumer **không được release khi consumer đầu tiên đóng** nếu consumer thứ hai còn dùng. Có thể làm hợp đồng `Acquire(key) → Lease` và `lease.Dispose()` tăng/giảm số người mượn; khi count bằng 0 mới cân nhắc release Addressables handle của cache. **Không tự “giả lập” ref-count bằng cách copy AsyncOperationHandle struct**.

## 9. Scene, audio, UI và tài nguyên xuyên scene

### 9.1. Scene Addressables

Với scene tải bằng `Addressables.LoadSceneAsync`, owner giữ scene load handle; khi không còn cần scene đó, dùng `Addressables.UnloadSceneAsync` theo overload và `autoReleaseHandle` được chọn. Đừng tự vừa **UnloadSceneAsync với auto-release** rồi **Release lại handle cũ** vì dễ double-release.

Đối với scene được tải bằng `SceneManager.LoadSceneAsync`, dùng `SceneManager.UnloadSceneAsync` để hủy scene; điều này **không tự giải phóng mọi asset tải riêng bằng Addressables** do các hệ thống khác giữ. Một scene đã unload không chứng minh toàn bộ AudioClip, Sprite hoặc prefab dependencies từ các owner khác đã được release.

**Single vs Additive:** Nếu chuyển scene kiểu Single, Unity có thêm các bước quản lý tài nguyên không còn dùng; nếu additive, các scene/asset khác vẫn sống theo owner riêng. Cần ghi đường tải/unload thực trong tài liệu kiến trúc, không trộn hai API mà bỏ quên handle.

### 9.2. AudioClip tải động

Khi AudioSource đang phát một AudioClip Addressable, hãy định nghĩa **AudioSession owner** giữ handle clip qua thời gian phát. Trước khi release, kết thúc hoặc chuyển phát theo thiết kế, clear reference ở AudioSource nếu cần:

```text
AudioSession:
  LoadAssetAsync<AudioClip>
  → AudioSource.clip = loadedClip
  → Play
  → Stop / chuyển clip
  → AudioSource.clip = null
  → Release(audioClipHandle)
```

Một AudioSource chuyển sang `DontDestroyOnLoad` vẫn tiếp tục dùng clip sau khi scene cấp trước đã rời đi; **AudioSession owner** phải đủ dài hoặc chuyển quyền sở hữu hợp lệ trước khi scene unload.

### 9.3. UI Toolkit ListView và icon đến muộn

`ListView` ảo hóa **VisualElement**, một row có thể được bind sang item mới khi cuộn. Nếu mỗi row tự load icon:

- `bindItem` tăng **generation** và bắt đầu load cho ID hiện tại.
- Khi `unbindItem`, ngừng dùng icon cũ và release đúng handle thuộc row/lease.
- Khi callback hoàn tất, chỉ áp result nếu **item ID + generation** còn trùng; không gán icon Gỗ cho dòng Đá.
- Nếu cùng icon xuất hiện hàng trăm lần, ưu tiên **cache cấp menu** có owner/lease rõ hơn là tải lại mỗi lần row recycle.

Việc tái sử dụng row **không tự giải phóng texture** và cũng không đảm bảo Sprite còn sống sau khi một cache bị release. Vòng đời UI element, asset handle và phần tử gameplay phải được thiết kế riêng.

## 10. Bộ nhớ thật: thứ gì có thể vẫn còn sau `Release`?

### 10.1. Nhóm bộ nhớ khác nhau

| Nhóm | Ví dụ | Công cụ quan sát | Hiểu đúng |
| --- | --- | --- | --- |
| **Managed** | C# list, delegates, closure, DTO | Profiler/Memory Profiler | GC xử lý đối tượng managed đủ điều kiện, không tự release Addressables handle |
| **Native Unity objects** | Texture2D, Mesh, AudioClip, AnimationClip | Memory Profiler native object views | Native lifetime khác với managed wrapper |
| **GPU resources** | Texture upload, RenderTexture, graphics buffers | Memory Profiler + platform GPU tools | GPU resident memory có thể khác kích thước file trên đĩa |
| **AssetBundle/dependencies** | Bundle chứa texture, material, prefab | Addressables Profiler, bundle layout | Một asset còn dùng có thể giữ cả bundle sống |
| **Cache tải xuống** | Bundles đã tải qua mạng | Cơ chế Caching/Addressables/OS | Cache **trên đĩa** không tương đương RAM |
| **Object pool** | Inactive enemy/projectile | Hierarchy, Profiler/Memory Profiler | Inactive clone vẫn sống và dùng bộ nhớ |

Ví dụ **texture 1024 × 1024 RGBA32 chưa nén** cần khoảng:

\[
1024 \times 1024 \times 4
= 4\,194\,304\ \text{byte}
= 4\ \text{MiB},
\]

**chưa tính mipmaps, alignment, bản sao CPU-readable hoặc overhead khác**. Nếu texture có toàn bộ mip chain chuẩn, tổng dữ liệu mip xấp xỉ **1,33 lần** level gốc (khoảng **5,33 MiB** trong mô hình này). Nhưng texture trên thiết bị thường dùng định dạng nén GPU; **không lấy phép tính RGBA32 làm số RAM thật** nếu import format là ASTC/ETC2/BCn hoặc engine có quy tắc riêng.

### 10.2. Vì sao bộ nhớ không giảm ngay?

- **Reference count chưa về 0:** một menu, pool, audio source hoặc scene khác vẫn sở hữu asset/dependencies.
- **Bundle còn có asset khác đang dùng:** asset release rồi nhưng không thể unload bundle thành từng phần theo cơ chế thông thường.
- **Consumer Unity vẫn còn:** clone, Image, material instance hoặc cache vẫn tham chiếu.
- **Engine/allocator giữ vùng đã cấp phát:** heap reserved không nhất thiết giảm ngay dù memory used giảm.
- **Đang có async operation:** release có thể phải chờ operation hoàn thành/teardown thực tế.
- **Asset churn/đường tải không phù hợp:** dữ liệu vừa unload lại được tải, làm memory/time biến động giữa các lần đo.

**Không gọi `GC.Collect()` để “release texture”**: nó không thay thế `Addressables.Release`/`ReleaseInstance`. `Resources.UnloadUnusedAssets()` có thể giúp dọn một số tài nguyên không còn tham chiếu, nhưng là thao tác **nặng**, có thể gây frame hitch; chỉ cân nhắc ở loading screen hoặc thời điểm được đo/cho phép. Nó không sửa được ownership sai nếu tài nguyên vẫn còn người dùng.

## 11. Quy trình đo và phân biệt leak, cache hợp lệ, churn

### 11.1. Công cụ

| Công cụ | Câu hỏi trả lời | Giới hạn |
| --- | --- | --- |
| **Addressables Profiler module** (package mới) / **Event Viewer** (package cũ) | Asset/bundle nào có count đang giữ, operation nào load/release? | Count/operation **không phải** dung lượng RAM đúng theo byte |
| **Unity Profiler → Memory** | Used/reserved, managed/native memory và xu hướng theo thời gian | Tổng memory có thể không giảm ngay do allocator |
| **Memory Profiler package** | Native/managed objects nào còn sống, diff snapshot trước/sau | Chụp snapshot có overhead và có thể ảnh hưởng trạng thái |
| **CPU Profiler/Timeline** | Spike khi load/unload, Instantiate/Destroy, GC và `UnloadUnusedAssets` | Development Build có overhead |
| **Profiler trên thiết bị thật** | Memory pressure và hiệu năng trên GPU/OS đích | Không suy từ Editor/Simulator sang mọi thiết bị |

Mở **Memory Profiler** qua công cụ Window của Unity sau khi cài package tương ứng; chụp snapshot **A/B ở cùng mốc vòng đời**. Dùng **Addressables Profiler** để tìm count không về mức mong đợi, sau đó Memory Profiler để xem cái gì thực sự còn sống. Nếu phát hiện tăng bộ nhớ nhưng count của Addressables đã về 0, điều tra bundle dependencies, engine retention, object clones và allocator, **không tự kết luận Addressables có bug**.

### 11.2. Kịch bản đo có thể lặp lại

Trong scene thử `MemoryLoadingLab`, chạy **10 vòng**:

```text
Mốc A: MainMenu — snapshot baseline
   │
   ▼
Mở NPC Popup, xem portrait, đóng
   │
   ▼
Vào Arena, spawn 20 Guard, đánh 10 giây
   │
   ▼
CloseArena / chuyển scene / dọn UI và pool
   │
   ▼
Mốc B: Quay lại MainMenu, chờ trạng thái ổn định
   │
   └── Lặp 10 vòng; so B1/B5/B10 với baseline A
```

**Điều kiện cố định:** cùng build, Unity/Addressables versions, quality, thiết bị, scene, mức cache/warm state và số spawn. Đo CPU load/unload spike và memory count riêng. Khi thao tác unload cần vài frame để hoàn tất, chờ **điều kiện teardown thực**, không chọn thời gian chờ tùy ý nhỏ hơn thời gian operation.

### 11.3. Cách đọc kết quả

| Quan sát | Có thể là | Cần kiểm tra |
| --- | --- | --- |
| Handle count tăng **mỗi lần** mở popup | Quên Release, callback ownership không đóng | UI owner OnDisable/Close, failed/pending paths |
| Count về 0 nhưng RAM vẫn cao | Bundle còn tài nguyên khác, cache/allocator | Bundle refs, retained Texture/Mesh/AudioClip |
| Count giảm, sau đó tăng ngay | Asset churn giữa hai scene/menu | Shared cache/session scope |
| Actor biến mất nhưng texture vẫn được giữ | Pool còn clone inactive hoặc material/session còn dùng | Hierarchy pool, Memory Profiler refs |
| RAM tăng và không ổn định sau 10 vòng | Có thể leak hoặc cache tăng đến giới hạn | So snapshots, object instance count, references |
| RAM lên một mức rồi ổn định | Có thể cache/warm-up hợp lệ | Cache capacity và mục tiêu RAM của thiết bị |

**Memory leak phải chứng minh bằng lifetime**, không chỉ một con số tổng. Nếu tất cả owner đã đóng mà một tập `GameObject`/`Texture2D` còn liên tục tăng qua các vòng tương đương, đó là dấu hiệu mạnh cần truy ngược references. Nếu memory tăng lần đầu rồi ổn định ở các lượt sau, cần xem có phải cache chủ động hay không.

## 12. Bài thực hành: xác minh teardown trong MiniRunner

**Bối cảnh:** Một game action Unity 6 URP dùng Addressables. Menu hiển thị portrait, Arena tạo Guard và VFX, Inventory dùng icon cache. Player đi từ MainMenu → Inventory → Arena → MainMenu trong các lượt kiểm thử.

### 12.1. Chuẩn bị

1. Cài và cấu hình Addressables, đánh dấu `NPC_Portrait` và `PFB_Guard` là Addressable, build content đúng profile.
2. Tạo popup có `ScopedPortraitView`; bảo đảm **đóng popup bằng SetActive(false)** trong lab.
3. Tạo `ArenaSpawnOwner`, gắn `AddressableArenaSpawnOwner` và AssetReferenceGameObject tới Guard prefab.
4. Scene coordinator gọi `SpawnGuard` 20 lần theo kịch bản có mốc rõ, sau đó gọi `CloseArena()` trước khi unload Arena.
5. Thử thêm một **pool projectile dùng prefab đã LoadAssetAsync**; thực hiện Destroy tất cả clones **trước** Release prefab handle.
6. Mở Profiler/Memory Profiler và module Addressables theo package thực tế; ghi Build ID, platform, quality và trạng thái cache.
7. Chạy 10 vòng, mỗi vòng có popup mở/đóng nhanh, Arena spawn/despawn và tải scene. Ghi count/used memory sau khi cleanup ổn định.

### 12.2. Ma trận kiểm thử

| Ca | Tình huống | Kết quả đúng |
| --- | --- | --- |
| A | Mở popup portrait rồi đóng sau khi load thành công | Clear Image, release đúng một handle |
| B | Mở popup và đóng **trước khi load xong** | Không áp Sprite muộn; quyền sở hữu vẫn được release |
| C | Mở/đóng popup 10 lần | Không tăng mãi các handle owned bởi popup |
| D | Popup ẩn bằng CanvasGroup.alpha nhưng GameObject active | `OnDisable` không chạy; controller phải gọi Close rõ nếu muốn giải phóng |
| E | Spawn 20 Guard bằng InstantiateAsync | Mỗi instance thành công có handle tương ứng |
| F | CloseArena khi tất cả Guard đã xong | `ReleaseInstance` mỗi successful handle |
| G | CloseArena khi 5 spawn còn pending | Callback đến muộn release thành công/thất bại đúng cách |
| H | Spawn thất bại do key/cấu hình | Operation handle failed cũng được release |
| I | Destroy Guard trực tiếp rồi quên ReleaseInstance | Phát hiện handle/dependency còn giữ; sửa theo owner |
| J | Pool có 20 inactive clones | Bộ nhớ không nhất thiết giảm; pool vẫn còn sống |
| K | Destroy clones rồi Release prefab handle | Không còn owner của prefab, bundle eligible unload |
| L | Hai màn cùng dùng icon `ui/wood` | Đóng màn đầu không làm hỏng màn còn lại |
| M | Đổi scene Single/Additive | Scene handle/asset load riêng được release theo đúng API |
| N | Sau 10 vòng return MainMenu | Tài nguyên level không tăng không giới hạn; phân biệt cache |
| O | Addressables count về 0 nhưng memory vẫn cao | Kiểm tra bundle dependencies và Memory Profiler |
| P | So 2 profile: release liên tục vs session cache | Ghi trade-off RAM giữ lâu và spike tải lại |

### 12.3. Điều kiện PASS cần đo được

Một bài thực hành được coi là đạt khi:

- Không có **double release, InvalidOperationHandle, missing material** sau nhiều vòng.
- Mọi path **success, failed, disabled, pending, scene unload** đều có owner rõ và cleanup tương ứng.
- Handle count của các asset **level-only** quay về mức baseline theo scope, sau khi các operation thực sự kết thúc.
- Memory của object/bundle được giải thích bằng snapshot/ref graph; không chỉ dùng “RAM phải giảm ngay X MiB” làm tiêu chí.
- Không mất Sprite/Material/AudioClip ở consumer vẫn còn quyền dùng.
- Lựa chọn flush/cache giảm hitch hoặc memory theo **mục tiêu thiết bị**, không gây khựng ở thời điểm combat.

## 13. Bài tập tính toán và tự đối chiếu

### Đề bài

1. Inventory và Shop cùng tải icon `ui/wood` bằng **hai handle độc lập**. Inventory đóng và release một handle; Shop vẫn mở. Có bao nhiêu quyền sở hữu còn lại? Có được kết luận texture đã unload khỏi RAM không?
2. Một pool dùng `LoadAssetAsync<GameObject>` một lần, tạo **30 clone** bằng `Object.Instantiate`. Sau khi 10 clone `SetActive(false)`, có bao nhiêu clone vẫn tồn tại? `Addressables` có tự tính thêm 30 ref-count cho clones không? Khi nào release prefab handle?
3. Arena gọi `InstantiateAsync` **24 lần**, trong đó **4 load thất bại**, 20 thành công. Sau CloseArena, cần dọn bao nhiêu successful instance handles và bao nhiêu failed handles? Vì sao `Destroy(go)` một mình không đủ?
4. Một texture 1024×1024 RGBA32 chưa nén, không mipmap cần bao nhiêu MiB? Nếu 32 texture cùng kích thước được giữ, tổng dung lượng texel lý thuyết là bao nhiêu? Có thể lấy số này làm GPU memory thật trên điện thoại ASTC không?
5. Popup đóng ở `t=50 ms`, load hoàn tất ở `t=300 ms`. Callback nào có nguy cơ ghi dữ liệu vào UI đã đóng và vì sao việc release không đồng nghĩa mạng bị cancel tức thời?
6. Tại sao cùng một asset `wood` được release xong nhưng vẫn nằm trong Memory Profiler nếu một asset `stone` cùng AssetBundle còn được dùng?
7. Mười vòng chuyển Arena cho các mốc memory **B1=450 MiB**, **B5=475 MiB**, **B10=476 MiB** sau cleanup ổn định. Đây có chắc là leak không? Bạn sẽ kiểm tra những số liệu nào để phân biệt cache hợp lệ với leak?
8. Game có một shared UI font atlas sử dụng xuyên tất cả scene. Nên đặt owner ở `DialogueView`, `ArenaLevel` hay `GameSession`? Vì sao?

### Tự đối chiếu

- **Bài 1:** còn **một quyền sở hữu** do Shop giữ. Không được giải phóng icon đang dùng bởi Shop; cũng không suy RAM chỉ từ một lần `Release`.
- **Bài 2:** vẫn có **30 clone**, gồm 20 active và 10 inactive. `Object.Instantiate` không tự tăng Addressables ref-count. Destroy cả 30 clone (kể cả inactive), chờ teardown phù hợp, **sau đó Release** handle gốc của pool.
- **Bài 3:** **20 success** dùng `ReleaseInstance(handle)`, **4 failed operation** dùng `Addressables.Release(handle)`. `Destroy(go)` chỉ tác động Unity GameObject, không thay quyền sở hữu Addressables đã được tạo.
- **Bài 4:** `1024×1024×4 = 4.194.304 bytes = 4 MiB`; 32 texture → **128 MiB** chưa tính mipmaps/overhead. Trên ASTC/GPU compression con số memory thực khác, cần xem import format và Profiler.
- **Bài 5:** callback `Completed` có thể tới sau popup đóng và gán Sprite sai nếu không unsubscribe/kiểm tra scope. Release giảm ownership nhưng không bảo đảm dừng operation đang chạy hoặc request mạng ngay lập tức.
- **Bài 6:** bundle chứa cả `wood` và `stone` vẫn được giữ bởi `stone`; reference count wood bằng 0 không đồng nghĩa bundle đã unload.
- **Bài 7:** **chưa chắc leak**; memory tăng rồi gần ổn định ở B5/B10 có thể do cache/warm-up. Kiểm tra memory snapshots/diff, số native objects, Addressables handles, bundles và số clone sau mỗi vòng; tăng không giới hạn với cùng tải đáng nghi hơn.
- **Bài 8:** owner phù hợp là **GameSession** (hoặc UI session xuyên scene), vì atlas được mượn ở nhiều scene. Nếu DialogueView release handle cuối khi HUD vẫn cần font, giao diện có thể mất tài nguyên.

## 14. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân phổ biến | Cách khắc phục |
| --- | --- | --- |
| Icon mất sau khi đóng màn khác | Shared handle bị release bởi một consumer | Mỗi owner có handle/lease riêng, release đúng scope |
| Memory tăng sau mỗi lần mở popup | Quên release handle, đặc biệt path failed/pending | Pair load/release, đọc count theo scope |
| Popup ẩn nhưng texture vẫn sống | `CanvasGroup.alpha=0` không đóng owner | Gọi Close rõ hoặc disable view thật |
| Material hồng sau khi rời Arena | Release prefab handle dù clone từ `Object.Instantiate` còn sống | Destroy clones trước, giữ handle đến cuối pool |
| `ReleaseInstance(go)` trả false | Clone không do Addressables tạo hoặc `trackHandle=false` | Dùng đúng instance handle / API đã tạo |
| Destroy Enemy nhưng bundle vẫn tăng count | Chỉ Destroy, không ReleaseInstance | Quản lý handle từ InstantiateAsync |
| Callback tải xong sau khi scene đã unload | Async operation sống lâu hơn owner | Đánh dấu closing/generation, release kết quả muộn |
| Double release / invalid handle | Hai đối tượng cùng nhận trách nhiệm release một handle | Một owner, state flag, cleanup idempotent |
| Inactive pool giữ RAM lâu | SetActive(false) chỉ ẩn object | Shrink/destroy pool khi scope thật kết thúc |
| RAM không giảm ngay sau Release | Bundle chung, native/allocator/caches khác | Addressables Profiler + Memory Profiler diff |
| GC.Collect không giảm texture memory | GC không sở hữu Addressables/native texture | Release đúng API, điều tra references |
| UnloadUnusedAssets gây hitch trong combat | Gọi thao tác dọn nặng sai thời điểm | Lên lịch ở loading screen, đo CPU/memory |
| Đóng/mở màn liên tục gây spike | Asset churn load/unload chung dependencies | Cache cấp menu/session với capacity rõ |
| Chuyển scene nhưng giữ handle không rõ owner | Singleton/static ref từ scene cũ | Ownership ledger, teardown và rebind |
| AudioClip mất khi nhạc còn phát | Scene owner release clip dù AudioSession cần | Chuyển clip ownership sang session |
| Memory Editor khác thiết bị thật | Editor giữ nhiều asset/import cache | Profile player build trên thiết bị đích |

## 15. Tổng kết và tài liệu Unity chính thức

**Giải phóng tài nguyên đúng là một bài toán về quyền sở hữu và vòng đời, không phải gọi một API dọn RAM càng sớm càng tốt.** Một quy trình có thể áp dụng trong dự án:

1. Vẽ **scope owner** của mọi tài nguyên động: view, menu session, level, pool, audio session hay game session.
2. Ghi rõ **cặp acquire/release**: `LoadAssetAsync→Release`, `InstantiateAsync→ReleaseInstance`, `LoadSceneAsync→UnloadSceneAsync`.
3. Ngừng consumer và hủy instance đúng cách **trước** khi release dependencies của clone/pool.
4. Xử lý **load pending, callback muộn, failure và scene transition**; release đúng một lần, không giả định operation tự cancel.
5. Tách **cache giữ ấm có chủ đích** khỏi handle leak; đừng release và nạp lại asset liên tục nếu cùng session vẫn cần nó.
6. Dùng **Addressables Profiler** để theo ownership count và **Memory Profiler trên device** để thấy native/managed memory thực; kiểm tra qua nhiều vòng đời lặp lại.

### Tài liệu Unity chính thức

- [Unity Addressables — Memory management overview](https://docs.unity.cn/Packages/com.unity.addressables@2.3/manual/MemoryManagement.html)
- [Unity Addressables — Unload Addressable assets](https://docs.unity.cn/Packages/com.unity.addressables@2.2/manual/UnloadingAddressableAssets.html)
- [Unity Addressables — Async operation handles](https://docs.unity.cn/Packages/com.unity.addressables@2.0/manual/AddressableAssetsAsyncOperationHandle.html)
- [Unity Addressables — Wait for asynchronous loads](https://docs.unity.cn/Packages/com.unity.addressables@3.0/manual/AddressableAssetsAsyncOperationHandle.html)
- [Unity Addressables — Addressables.InstantiateAsync](https://docs.unity.cn/Packages/com.unity.addressables@1.18/api/UnityEngine.AddressableAssets.Addressables.InstantiateAsync.html)
- [Unity Memory Profiler package](https://docs.unity3d.com/Manual/com.unity.memoryprofiler.html)
- [Unity — Memory Profiler manual](https://docs.unity3d.com/Packages/com.unity.memoryprofiler@1.1/manual/index.html)
- [Unity — Resources.UnloadUnusedAssets](https://docs.unity3d.com/ScriptReference/Resources.UnloadUnusedAssets.html)
- [Unity — SceneManager.UnloadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.UnloadSceneAsync.html)
