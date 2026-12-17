# Quản lý handle, tham chiếu và thời điểm giải phóng tài nguyên trong Unity

## 1. Bài toán: tải được chưa đồng nghĩa quản lý đúng

Trong game Unity, một màn chơi có thể tải prefab quái, icon vật phẩm, âm thanh và texture qua **Addressables**. Khi chuyển scene, bạn xóa hết GameObject nhưng bộ nhớ vẫn tăng dần; hoặc ngược lại, một texture đang hiển thị bỗng mất khi bạn gọi `Release` quá sớm. Cùng một lỗi có thể chỉ xuất hiện sau nhiều lần mở menu, respawn hoặc tải lại level trên điện thoại bộ nhớ thấp.

Trong chương **Tải và quản lý tài nguyên** của module **GAME_UNITY**, bài này tập trung vào **vòng đời sở hữu tài nguyên** chứ không chỉ cú pháp tải bất đồng bộ: ai giữ `AsyncOperationHandle`, khi nào kết quả được phép sử dụng, ai có quyền giải phóng và thời điểm nào thực sự an toàn.

Sau bài học, bạn có thể:

- Phân biệt **asset**, **instance GameObject**, **operation handle**, **dependency** và **AssetBundle**.
- Hiểu cơ chế **reference counting** của Addressables và giới hạn của việc đo bộ nhớ bằng số tham chiếu.
- Đối ứng đúng `LoadAssetAsync` → `Release`, `InstantiateAsync` → `ReleaseInstance`, `LoadSceneAsync` → `UnloadSceneAsync`.
- Xử lý tải thành công, thất bại, màn hình đóng khi còn tải và callback đến sau khi owner không còn cần asset.
- Giữ tài nguyên trong suốt thời gian các instance vẫn sử dụng nó, tránh nhả handle khi prefab/texture còn được hiển thị.
- Thiết kế ownership theo phạm vi UI, object pool, level và session; kiểm tra bằng Profiler và công cụ chẩn đoán Addressables.

**Phạm vi:** Bài sử dụng **Unity Addressables** (namespace `UnityEngine.AddressableAssets` và `UnityEngine.ResourceManagement.AsyncOperations`). API được minh họa theo các phiên bản Addressables phổ biến 1.21/2.x; tùy phiên bản Unity, một vài tên menu hay tính năng profiling có thể khác. Các ví dụ giả định project đã cài package Addressables và đã tạo Addressables content build thích hợp.

## 2. Năm khái niệm phải tách riêng

| Khái niệm | Là gì? | Ví dụ |
| --- | --- | --- |
| **Asset** | Dữ liệu gốc được Unity nạp vào bộ nhớ | `Sprite`, `AudioClip`, `GameObject` prefab, `Material` |
| **Instance** | Bản thể được tạo ra từ một prefab hoặc đối tượng runtime | Một `Enemy(Clone)` đang tồn tại trong scene |
| **AsyncOperationHandle<T>** | Struct mô tả một lượt thao tác tải/tạo; có trạng thái, kết quả và quyền `Release` | `AsyncOperationHandle<Sprite>` |
| **Reference count** | Số quyền tham chiếu Addressables còn giữ đối với operation/asset/dependency | Hai owner đang dùng cùng texture |
| **AssetBundle / dependency** | Gói dữ liệu và asset phụ thuộc được tải kèm hoặc chia sẻ | Prefab phụ thuộc material → texture → shader |

Một `AsyncOperationHandle<GameObject>` từ `LoadAssetAsync<GameObject>` chỉ cung cấp **prefab asset**; chưa tự tạo Enemy trong scene. Ngược lại, `Addressables.InstantiateAsync` vừa tải dependency cần thiết vừa tạo **một GameObject instance** và trả handle cho lượt tạo đó.

```text
          UI Menu ── LoadAssetAsync<Sprite> ──► Handle A ──┐
                                                          │
       Inventory ── LoadAssetAsync<Sprite> ──► Handle B ──┤
                                                          ▼
                                                Asset Sprite dùng chung
                                                          │
                                                Texture / AssetBundle

             EnemySpawner ── InstantiateAsync ──► Handle C
                                                      │
                                             Enemy(Clone) trong scene
                                                      │
                                            Prefab và dependency
```

**Hai owner có thể giữ hai handle độc lập tới cùng một asset**. Khi một owner nhả handle của mình, owner kia vẫn phải giữ quyền sử dụng cho tới khi nó ngừng dùng asset. Không coi việc hai handle có cùng `Result` là bằng chứng có thể bỏ qua một lần `Release`.

## 3. Quy tắc đối xứng: tải bằng gì, giải phóng bằng gì?

| Thao tác tạo quyền sở hữu | Khi đã hoàn thành | Cách kết thúc vòng đời |
| --- | --- | --- |
| `Addressables.LoadAssetAsync<T>(key)` | Có handle chứa asset `Result` | `Addressables.Release(handle)` |
| `Addressables.LoadAssetsAsync<T>(...)` | Một handle quản lý kết quả nhiều asset | `Addressables.Release(groupHandle)` theo chính sách operation |
| `Addressables.InstantiateAsync(key)` | Có instance GameObject | `Addressables.ReleaseInstance(instanceHandle)` hoặc instance nếu tracking phù hợp |
| `Addressables.LoadSceneAsync(key, ...)` | SceneInstance do Addressables quản lý | `Addressables.UnloadSceneAsync(...)`, không thay bằng `Destroy` một GameObject |
| `Addressables.DownloadDependenciesAsync(...)` | Operation chuẩn bị/cached dependencies | Giải phóng **operation handle** theo quy định của overload/`autoReleaseHandle` |
| `Object.Instantiate(prefabLoaded)` | Bản sao Unity thông thường, **không được Addressables theo dõi là instance** | `Object.Destroy(clone)`; chỉ nhả **prefab load handle sau khi mọi clone dùng nó đã hết** |

**Không hoán đổi `Release` và `ReleaseInstance`.** Khi nhận instance trực tiếp từ `InstantiateAsync`, dùng `ReleaseInstance` để kết thúc vòng đời instance và tham chiếu Addressables. Với bản sao tạo bằng `Object.Instantiate` từ prefab đã load, dùng `Destroy` cho bản sao và `Release` cho handle nạp prefab **sau cùng**.

**Lưu ý `trackHandle`:** `InstantiateAsync` có tham số `trackHandle`. Nếu đặt `false`, hệ thống không giữ mapping đầy đủ để bạn `ReleaseInstance(GameObject)` bằng instance; **phải giữ handle của lần instantiate** và giải phóng bằng chính handle đó. Các ví dụ trong bài dùng mặc định `trackHandle = true` nhưng vẫn lưu handle, thuận tiện cho audit.

## 4. Reference counting không phải đồng hồ đo RAM

Khi gọi `LoadAssetAsync` hai lần với cùng address:

```csharp
var first  = Addressables.LoadAssetAsync<Sprite>("ui/coin");
var second = Addressables.LoadAssetAsync<Sprite>("ui/coin");

// Sau khi cả hai hoàn tất và còn hiệu lực:
// Có hai quyền tham chiếu Addressables tới nội dung được tải.

Addressables.Release(first);   // Còn owner thứ hai sử dụng.
Addressables.Release(second);  // Không owner nào trong ví dụ còn giữ.
```

Ví dụ minh họa quan hệ **2 lượt load → 2 lần release**; không nên gọi `Release` trước khi bên dùng còn cần `Result`. Không đọc `first.Result` sau khi `first` đã được release: handle không còn hợp lệ. Dùng `handle.IsValid()` để kiểm tra trước khi thao tác, nhưng **`IsValid() = true` không chứng minh `Status = Succeeded`**.

### 4.1. Tại sao release rồi bộ nhớ chưa giảm?

Addressables quản lý cả **dependency** và **AssetBundle**:

1. Nhả một handle làm giảm reference count tương ứng; khi đếm về 0, asset **có thể được dỡ**.
2. Nếu texture còn được các asset/instance khác tham chiếu, dependency vẫn cần tồn tại.
3. Nếu AssetBundle còn chứa asset khác đang được dùng, dữ liệu trong bundle chưa chắc có thể được giải phóng riêng từng phần.
4. Unity, bộ nhớ đồ họa, cache tải xuống và GC có thời điểm thu hồi khác nhau; Profiler hiển thị RAM không nhất thiết giảm ngay trong frame gọi `Release`.

Đừng suy luận “`Release` không hoạt động” chỉ vì bộ nhớ của tiến trình chưa giảm tức thời. Cần xem **handle/reference count, dependency, số instance thực tế và bộ nhớ thực** kết hợp. Unity gọi hiện tượng giải phóng rồi tải lại cùng bundle liên tục là **asset churn**; nó gây tải đĩa/mạng và khựng hình dù không rò rỉ.

### 4.2. Phân biệt ba trạng thái một handle

| Điều kiện | Ý nghĩa | Việc nên làm |
| --- | --- | --- |
| `!handle.IsDone` | Operation chưa hoàn thành | Tiếp tục chờ; không dùng `Result` như asset đã sẵn sàng |
| `IsDone && Status == Succeeded` | Operation hoàn tất thành công | Dùng `Result` trong khi vẫn **giữ quyền sở hữu** |
| `IsDone && Status == Failed` | Operation lỗi | Log/hiển thị fallback; **vẫn release handle** |

`IsValid()` kiểm tra handle còn liên kết tới một operation hợp lệ, không phải kiểm tra tệp còn trên disk hay asset đã tải thành công. Sau `Release`, không truy cập `Status` hoặc `Result` qua handle cũ để quyết định gameplay.

## 5. Quy tắc owner: ai tải thì ai chịu trách nhiệm nhả

Một hợp đồng dễ kiểm toán là **mỗi yêu cầu tải có đúng một owner giữ handle và một đường cleanup tương ứng**. UI có thể được bật/tắt nhiều lần; level có thể unload; network request có thể trả kết quả khi màn hình đã đóng. Cần định nghĩa lifetime trước khi viết code.

| Phạm vi owner | Ví dụ | Lúc acquire | Lúc release |
| --- | --- | --- | --- |
| **Một menu** | Icon, ảnh splash, giao diện chi tiết vật phẩm | Menu hiển thị hoặc preload ngay trước đó | Menu đóng/disable và không còn dùng asset |
| **Một scene/level** | Vật liệu địa hình, VFX riêng level, enemy prefab | Level bắt đầu load | Sau khi mọi object của level đã dỡ |
| **Object pool** | Prefab đạn và effect tạo nhiều clone | Khởi tạo pool | Sau khi pool trả/hủy hết clone |
| **Session** | Shared UI atlas, nhạc nền xuyên scene | Bootstrap/session start | Session kết thúc hoặc resource manager shutdown |
| **Một spawn** | Enemy dùng `InstantiateAsync` | Lúc tạo Enemy | Despawn/Enemy bị hủy bằng `ReleaseInstance` |

**Không nhả theo thói quen cứ đổi scene là Release tất cả.** Nếu HUD, icon hoặc pool sống xuyên nhiều scene, owner của chúng phải sống đủ lâu; ngược lại, nếu asset chỉ thuộc level cũ, giữ handle ở một singleton toàn session không có chính sách release sẽ tạo tồn đọng.

### 5.1. Sổ sở hữu tài nguyên

Trong dự án lớn, có thể lập bảng cho nhóm:

| Key | Kiểu asset | Owner | Ai đang dùng | Cleanup |
| --- | --- | --- | --- | --- |
| `ui/hero_portrait` | Sprite | `HeroPortraitView` | UI Image | `OnDisable` |
| `enemy/guard` | Prefab instance | `GuardSpawner` | Guard đang sống | `Despawn` / `OnDestroy` |
| `fx/hit` | Prefab pool | `VfxPool` | Pool và object active | Hủy hết clone → Release prefab |
| `scene/dungeon` | Scene | `LevelFlow` | Level hiện tại | `UnloadSceneAsync` |

Bảng này hữu ích hơn việc gọi chung “AssetManager” mà không biết ai đã tạo bao nhiêu handle.

## 6. Ví dụ 1: Sprite trong UI và vòng đời OnEnable/OnDisable

Trong Addressables Groups, đánh dấu một **Sprite** có address `ui/hero_portrait`. Tạo một Canvas với `Image` (uGUI) và gắn script sau lên GameObject được bật/tắt cùng màn hình.

### 6.1. AddressablePortraitView.cs

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

namespace MiniRunner.Assets
{
    public sealed class AddressablePortraitView : MonoBehaviour
    {
        [SerializeField] private Image _image;
        [SerializeField] private string _address = "ui/hero_portrait";

        private AsyncOperationHandle<Sprite> _handle;
        private bool _ownsHandle;

        private void OnEnable()
        {
            if (_image == null || string.IsNullOrEmpty(_address))
            {
                Debug.LogWarning("Thiếu Image hoặc address.", this);
                return;
            }

            _handle = Addressables.LoadAssetAsync<Sprite>(_address);
            _ownsHandle = true;
            _handle.Completed += HandleCompleted;
        }

        private void HandleCompleted(AsyncOperationHandle<Sprite> completed)
        {
            // Phòng callback cũ hoặc một operation không còn sở hữu.
            if (!_ownsHandle || !completed.IsValid() ||
                !completed.Equals(_handle))
            {
                return;
            }

            if (completed.Status != AsyncOperationStatus.Succeeded ||
                completed.Result == null)
            {
                Debug.LogWarning(
                    "Không tải được portrait: " + _address, this);
                ReleaseOwnedHandle();
                return;
            }

            if (_image != null && isActiveAndEnabled)
            {
                _image.sprite = completed.Result;
            }
        }

        private void OnDisable()
        {
            if (_image != null)
            {
                _image.sprite = null; // Gỡ tham chiếu của UI trước.
            }

            ReleaseOwnedHandle();
        }

        private void ReleaseOwnedHandle()
        {
            if (!_ownsHandle) return;
            _ownsHandle = false;

            if (_handle.IsValid())
            {
                _handle.Completed -= HandleCompleted;
                Addressables.Release(_handle);
            }

            _handle = default;
        }
    }
}
```

**Cách hoạt động:** Mỗi `OnEnable` bắt đầu một lượt load và **giữ handle** trong suốt lúc UI hiển thị. `Completed` chỉ dùng `Result` khi operation thành công. `OnDisable` **gỡ Sprite khỏi Image trước**, hủy đăng ký callback và release handle **đúng một lần**, kể cả khi load chưa xong. Trong các phiên bản Addressables hỗ trợ workflow này, release trong lúc load có nghĩa **không còn cần kết quả**, không phải nút “hủy tải mạng ngay lập tức”.

**Nếu muốn giữ icon nóng khi menu đóng mở liên tục**, không nên acquire/release ở mọi lần `OnEnable/OnDisable` như mẫu này. Hãy chuyển ownership sang một **session cache/level scope** và chỉ để UI mượn asset khi cache còn sống, tránh tải rồi dỡ liên tục.

**Nếu hai màn hình cùng dùng portrait**, mỗi màn hình có thể giữ handle riêng. Không release handle của màn hình A để “dọn chung” khi màn hình B đang dùng, và không để màn hình B giữ `Sprite` của A sau khi A đã release nếu B không có lease của chính mình.

## 7. Ví dụ 2: InstantiateAsync và dọn đúng từng instance

Với prefab enemy, `Addressables.InstantiateAsync` quản lý cả lượt tạo instance và dependency. Mỗi lần spawn trả **một handle riêng**, ngay cả khi cùng tham chiếu một prefab.

Tạo prefab `PFB_Guard`, đánh dấu Addressable. Gắn script sau lên một GameObject `GuardSpawner`. Ví dụ giữ mọi handle đến khi despawn hoặc manager bị hủy; nếu một operation **chưa hoàn tất** khi manager biến mất, callback sẽ nhận kết quả và giải phóng ngay khi hoàn tất.

### 7.1. AddressableGuardSpawner.cs

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

namespace MiniRunner.Assets
{
    public sealed class AddressableGuardSpawner : MonoBehaviour
    {
        [SerializeField] private AssetReferenceGameObject _guardPrefab;

        private readonly List<AsyncOperationHandle<GameObject>> _owned =
            new List<AsyncOperationHandle<GameObject>>();
        private bool _shuttingDown;

        public void Spawn()
        {
            if (_shuttingDown || _guardPrefab == null ||
                !_guardPrefab.RuntimeKeyIsValid())
            {
                return;
            }

            // Không parent vào manager: pending spawn có thể hoàn tất
            // sau khi manager bị hủy; callback sẽ dọn instance đó.
            var handle = Addressables.InstantiateAsync(
                _guardPrefab, transform.position,
                Quaternion.identity);

            _owned.Add(handle);
            handle.Completed += OnSpawnCompleted;
        }

        private void OnSpawnCompleted(
            AsyncOperationHandle<GameObject> completed)
        {
            if (!_owned.Contains(completed)) return;

            if (_shuttingDown ||
                completed.Status != AsyncOperationStatus.Succeeded ||
                completed.Result == null)
            {
                ReleaseOwned(completed);
                return;
            }

            // Guard đã được tạo. Giữ handle cho tới khi Despawn
            // hoặc manager kết thúc, không Release ở đây.
        }

        public void Despawn(GameObject guard)
        {
            if (guard == null) return;

            for (int i = 0; i < _owned.Count; i++)
            {
                var handle = _owned[i];
                if (!handle.IsValid() || !handle.IsDone ||
                    handle.Status != AsyncOperationStatus.Succeeded)
                {
                    continue;
                }

                if (handle.Result == guard)
                {
                    ReleaseOwned(handle);
                    return;
                }
            }
        }

        private void OnDestroy()
        {
            _shuttingDown = true;

            // Tác vụ đã xong: release ngay.
            // Tác vụ còn chờ: giữ callback; sau khi complete
            // OnSpawnCompleted sẽ tự release, không tạo guard bị bỏ quên.
            for (int i = _owned.Count - 1; i >= 0; i--)
            {
                var handle = _owned[i];
                if (handle.IsValid() && handle.IsDone)
                {
                    ReleaseOwned(handle);
                }
            }
        }

        private void ReleaseOwned(
            AsyncOperationHandle<GameObject> handle)
        {
            if (!_owned.Remove(handle) || !handle.IsValid())
            {
                return;
            }

            handle.Completed -= OnSpawnCompleted;

            if (handle.Status == AsyncOperationStatus.Succeeded &&
                handle.Result != null)
            {
                // ReleaseInstance giải phóng instance VÀ ref tương ứng.
                Addressables.ReleaseInstance(handle);
            }
            else
            {
                // Operation thất bại vẫn có handle cần release.
                Addressables.Release(handle);
            }
        }
    }
}
```

**Điểm chủ ý của mẫu:**

1. `Spawn` giữ handle ngay khi gọi `InstantiateAsync`; không nhầm kết quả `AsyncOperationHandle` với `GameObject` đã sẵn sàng.
2. Khi thành công, không `ReleaseInstance` ngay trong callback vì Guard **vẫn đang sống**.
3. `Despawn` tìm đúng handle của GameObject cần dọn. Đừng dùng `Destroy(guard)` **thay cho** việc giải phóng handle do Addressables sở hữu.
4. Khi manager bị hủy giữa lúc tải, callback vẫn có thể đến sau; cờ `_shuttingDown` bảo đảm instance được release thay vì tồn tại mồ côi.
5. Đường lỗi cũng `Addressables.Release` handle, không giả định operation thất bại đã tự giải phóng toàn bộ dữ liệu handle.

**Giới hạn:** Demo dành cho số lượng Guard vừa phải. Với hàng trăm instance, nên dùng dictionary/map theo instance, giới hạn số yêu cầu tải đồng thời và theo dõi trạng thái đang spawn. Không có lệnh “cancel thật sự” trong mẫu: operation đang chờ vẫn cần được **kết thúc vòng đời**, dù người chơi đã chuyển scene. Không tự hủy Guard từ một script khác mà không báo owner; `Despawn` hoặc một cơ chế thông báo owner phải là đường cleanup thống nhất.

## 8. LoadAssetAsync rồi Instantiate: tối ưu với object pooling

Đối với hàng trăm viên đạn dùng cùng prefab, tạo mỗi viên bằng `Addressables.InstantiateAsync` có thể có overhead theo từng request. Một hướng thay thế là **tải prefab một lần**, giữ handle trong suốt vòng đời pool, rồi tạo clone bằng `Object.Instantiate`.

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressableBulletPoolDemo : MonoBehaviour
{
    [SerializeField] private string _address = "projectiles/bullet";

    private AsyncOperationHandle<GameObject> _prefabHandle;
    private bool _hasHandle;
    private GameObject _firstBullet;

    private IEnumerator Start()
    {
        _prefabHandle =
            Addressables.LoadAssetAsync<GameObject>(_address);
        _hasHandle = true;

        if (!_prefabHandle.IsDone)
            yield return _prefabHandle;

        if (!_hasHandle || !_prefabHandle.IsValid())
            yield break;

        if (_prefabHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Addressables.Release(_prefabHandle);
            _hasHandle = false;
            yield break;
        }

        _firstBullet = Instantiate(
            _prefabHandle.Result, transform);
        _firstBullet.SetActive(false);
    }

    private void OnDestroy()
    {
        if (_firstBullet != null)
        {
            Destroy(_firstBullet);
            _firstBullet = null;
        }

        if (_hasHandle && _prefabHandle.IsValid())
        {
            Addressables.Release(_prefabHandle);
            _hasHandle = false;
        }
    }
}
```

Mẫu chỉ tạo **một viên** để giải thích lifetime; pool production có danh sách nhiều viên, cấp phát trước, trả về pool và dọn toàn bộ instance trước khi nhả prefab. Vì clone do `Object.Instantiate` tạo ra **không tăng reference count Addressables**, nhả handle nạp prefab trong lúc clone vẫn đang dùng material/texture có thể khiến nội dung phụ thuộc bị dỡ **không đúng thời điểm**.

**Quy tắc pool:** Quyền sở hữu `prefabHandle` thuộc **pool**, không thuộc từng viên đạn. Thứ tự shutdown: **ngừng spawn → trả/hủy hết clone → release prefab handle**. Nếu pool tồn tại xuyên scene, không release nó chỉ vì một scene phụ đã unload.

## 9. Bất đồng bộ: handle, callback và yêu cầu đã lỗi thời

Một request bắt đầu khi người chơi mở menu A nhưng có thể kết thúc **sau khi** họ đã đóng menu và mở menu B. Nếu callback lấy `Result` rồi gán vào UI cũ mà không xét lifetime, bạn sẽ gặp MissingReferenceException hoặc rò rỉ handle.

### 9.1. Tình huống race thường gặp

```text
Frame 10 : UI mở      → Load Sprite A (Handle H1)
Frame 11 : UI đóng     → Owner không cần A
Frame 12 : UI mở lại   → Load Sprite A (Handle H2)
Frame 14 : H1 complete → Kết quả H1 không được ghi vào UI mới
Frame 15 : H2 complete → UI mới dùng Result của H2
Shutdown : Nhả H2
```

Mã `AddressablePortraitView` xử lý bằng việc **hủy đăng ký callback và release H1** khi UI đóng; callback còn đang được lên lịch không được sử dụng handle đã nhả. Với luồng phức tạp hơn (tải avatar A rồi đổi sang B trong cùng màn hình), dùng **request ID/generation token**, so sánh ID trước khi áp kết quả và **vẫn release** mọi request đã bắt đầu.

### 9.2. Release không phải hủy tải lập tức

Với Addressables, `Release` một operation đang chờ thường chỉ thông báo **owner không còn cần kết quả**; hệ thống có thể tiếp tục một phần hoặc toàn bộ tải rồi giải phóng theo ref-count. Đừng gọi `WaitForCompletion()` để “hủy” request — đó là cơ chế chờ đồng bộ, có thể chặn main thread và tạo spike, đặc biệt nguy hiểm với I/O hoặc bundle remote.

Các cách chờ phổ biến:

- **Coroutine:** `yield return handle`, thuận tiện cho MonoBehaviour và các nền tảng Unity; vẫn phải cleanup trên `OnDisable/OnDestroy` nếu coroutine có thể bị dừng.
- **Callback:** `handle.Completed += ...`, phù hợp UI và service; unsubscribe khi không còn cần, bảo vệ callback đến muộn.
- **Task/async-await:** `await handle.Task` trên nền tảng/package có hỗ trợ; cần cancellation/lifetime riêng, đồng thời bảo đảm thao tác Unity API vẫn trên main thread. Với **WebGL**, tính khả dụng của `AsyncOperationHandle.Task` có giới hạn theo phiên bản package/runtime; coroutine là lựa chọn tương thích rộng hơn.

Không dùng `Thread.Sleep` trong main thread. Không assume `IsDone` nghĩa là thành công; kiểm tra `Status` rồi mới sử dụng `Result`.

### 9.3. Không “mượn” handle bằng cách copy struct rồi tự Release

`AsyncOperationHandle<T>` là một **struct**: sao chép giá trị handle **không tự tăng ref-count** cho owner mới. Ví dụ:

```csharp
var handleA = Addressables.LoadAssetAsync<Sprite>("ui/coin");
var handleB = handleA; // Chỉ copy struct, KHÔNG acquire lease mới.

// Sai: hai hệ thống đều tưởng mình sở hữu một ref độc lập.
// Addressables.Release(handleA);
// Addressables.Release(handleB); // Double release / invalid handle.
```

Nếu hai subsystem phải sở hữu độc lập, hãy để mỗi hệ có **lượt load/lease riêng** hoặc một **resource service** rõ ràng có quy tắc Acquire/Release và ref-count nội bộ. Việc truyền `Sprite` sang một component khác **không có nghĩa** component đó đã sở hữu handle.

## 10. Scene, AssetReference và ownership xuyên màn chơi

### 10.1. Scene Addressables có vòng đời riêng

`Addressables.LoadSceneAsync` trả handle/`SceneInstance`, còn `Addressables.UnloadSceneAsync` dỡ scene đã tải bằng Addressables. Khi dùng additive scenes, manager `LevelFlow` nên giữ thông tin scene đang mở:

```text
Bootstrap scene (còn sống)
  ├── UI Scope: icon chung của session
  ├── LevelFlow: handle của Level_A đang tải/được kích hoạt
  └── Player persistent

Level_A (Additive)
  ├── địa hình, enemy, VFX của Level_A
  └── manager/instance chỉ thuộc Level_A

Chuyển level:
  ngừng hệ gameplay A → despawn đối tượng A
  → UnloadSceneAsync(Level_A) → tải/kích hoạt Level_B
  → release lease chỉ thuộc A; giữ asset session nếu vẫn dùng
```

Việc mở scene mới bằng `LoadSceneMode.Single` có thể tự dỡ scene cũ, nhưng **không được coi là thay thế cleanup cho mọi handle** mà UI, pool hoặc service tạo độc lập. Với Addressable scenes, cần hiểu rõ cơ chế unload/auto-release handle của overload đang dùng; **không gọi cả `UnloadSceneAsync` và `Release` tùy tiện trên cùng một ownership**.

### 10.2. AssetReference không phải giấy phép dùng asset mãi mãi

`AssetReference` là cấu hình địa chỉ/khóa asset bền vững trong prefab hoặc ScriptableObject; nó **không đồng nghĩa asset đang ở trong RAM** và cũng không tự loại bỏ nghĩa vụ quản lý handle. Khi dùng các phương thức `AssetReference.LoadAssetAsync`, cần lưu ý workflow **caching operation handle** của chính AssetReference: các lần tải lặp qua cùng reference có thể cần release trước khi load tiếp. Để quản lý nhiều quyền tải độc lập cùng key, `Addressables.LoadAssetAsync<T>(assetReference)` là một cách tổ chức rõ ràng khi API package cho phép.

**Dữ liệu asset ≠ trạng thái runtime:** Một `ItemDefinition` dạng ScriptableObject có thể tải cho menu/crafting; trạng thái số lượng trong kho vẫn thuộc model của người chơi. `Release` definition khi nhiều màn hình/systems còn truy cập nó sẽ tạo lỗi khó tái hiện; đặt owner hợp lý như catalog/session scope.

### 10.3. Nguồn tải khác nhau có cơ chế giải phóng khác nhau

Không dùng `Addressables.Release` với object lấy từ `Resources.Load` hoặc reference trực tiếp của scene chỉ vì tất cả đều là `UnityEngine.Object`. Với `Resources`, cơ chế tải/unload là một workflow khác và có những hạn chế riêng; với asset tham chiếu trực tiếp trong scene, Unity quản lý theo scene/asset dependencies. Tránh trộn ba cách tải trong cùng một subsystem mà không ghi rõ ownership.

## 11. Đo bộ nhớ và tìm lỗi rò rỉ

### 11.1. Phân biệt leak, retained memory và churn

| Triệu chứng | Giải thích có thể | Cách kiểm tra |
| --- | --- | --- |
| Đóng menu nhiều lần, ref-count icon tăng mãi | Thiếu `Release` hoặc mỗi lần mở thêm listener/load | So handle acquire/release và Addressables Profiler |
| Ref-count đã về 0 nhưng RAM chưa giảm | Dependency/AssetBundle còn dùng, cache hoặc giải phóng chưa xảy ra | AssetBundle ref-count, Memory Profiler, sau chuyển scene |
| Vào ra level lặp lại có spike load | Asset churn: dỡ rồi tải lại shared dependencies | So timeline loading, bundle nhóm nào bị unload/reload |
| Enemy đã bị `Destroy` nhưng bundle còn được giữ | Quên `ReleaseInstance`/prefab lease | Xem owner có còn handle không |
| Icon mất sau khi đóng một popup khác | Dùng chung Sprite nhưng popup nhả handle khi bên còn lại chưa sở hữu riêng | Audit owner/lease và thời điểm release |
| Khi gameplay pause, tải asset vẫn hoàn tất | Addressables async không mặc định tuân theo `Time.timeScale` | Kiểm tra UI/lifetime thay vì giả định pause hủy operation |

### 11.2. Công cụ nên sử dụng

1. **Unity Profiler:** xem CPU Usage, Loading, GC Alloc và các spike trong thời điểm tải/tạo/dỡ; tùy phiên bản Unity/package có **Addressables Profiler module**.
2. **Addressables Event Viewer:** trong các phiên bản cung cấp công cụ này, dùng để theo dõi thời điểm load/release và số lượng tham chiếu. Một số workflow yêu cầu bật **Send Profiler Events** trong Addressables settings.
3. **Memory Profiler:** phân biệt managed heap, native objects, texture/mesh và các tham chiếu giữ object sống.
4. **Addressables Analyze/Build Layout:** kiểm tra asset bị nhân bản giữa bundle, dependency chung và cách group ảnh hưởng bộ nhớ; tên cửa sổ/biểu báo tùy version.
5. **Build trên thiết bị đích:** Editor Play Mode kiểu `Use Asset Database` có thể không phản ánh đúng dependency và bundle ref-count như player build. Khi cần kiểm tra nội dung thực, dùng `Use Existing Build` và profile thiết bị.

**Không gọi `Resources.UnloadUnusedAssets` mỗi khi đóng một popup.** Phép này có chi phí lớn, có thể gây khựng hình và không thay thế việc `Release` đúng handle. Nếu ứng dụng cần thu hồi bộ nhớ tập trung, chọn thời điểm ít ảnh hưởng (màn hình loading) và đo kết quả thực tế.

## 12. Thực hành MiniRunner: theo dõi bốn quyền sở hữu

**Tình huống:** Game có menu Inventory, HUD và level `Forest`. Sprite `ui/coin` dùng chung cho HUD và Inventory. Prefab `enemy/guard` sinh hai Guard trong Forest bằng `InstantiateAsync`. Sau đó người chơi đóng Inventory, tiêu diệt một Guard và chuyển sang scene khác. Nguồn nội dung được cấu hình qua Addressables.

### 12.1. Thiết lập bài tập

1. Cài Addressables và tạo Addressables Groups theo workflow package. Đánh dấu Sprite coin với key `ui/coin`, prefab Guard với key `enemy/guard`; kiểm tra Build Addressables content.
2. Tạo hai owner riêng **HUD** và **Inventory**, mỗi owner gọi `LoadAssetAsync<Sprite>("ui/coin")` một lần và lưu handle của mình.
3. Gắn `AddressablePortraitView` hoặc tạo một view tương tự cho icon Inventory, đảm bảo `OnDisable` gỡ Sprite khỏi Image trước khi release.
4. Tạo `AddressableGuardSpawner`, gán `AssetReferenceGameObject` tới prefab Guard; Spawn hai lần, ghi nhận hai handle/instance riêng.
5. Đóng Inventory trong lúc HUD vẫn hiển thị coin; kiểm tra HUD còn ảnh và handle HUD vẫn hợp lệ.
6. Despawn Guard số 1. Guard số 2 vẫn sống và còn dependency đúng.
7. Đổi scene: dỡ hoặc shutdown level scope, release Guard còn lại. Giữ HUD xuyên scene nếu yêu cầu sản phẩm.
8. Mở rồi đóng Inventory **10 lần**, kiểm tra không còn reference count tăng vô hạn sau mỗi lần đóng.
9. Thử đóng menu **trước khi sprite tải xong**, thử key sai và mô phỏng thiết bị mạng chậm; owner không được sử dụng `Result` cũ hoặc để handle tồn đọng.

### 12.2. Bảng tự tính reference count (mô hình đơn giản)

Giả định **không có hệ khác** tải coin/Guard và mỗi lượt load thành công tạo một quyền sở hữu:

| Mốc | Số owner/lease của `ui/coin` | Instance Guard do spawner sở hữu |
| --- | ---: | ---: |
| Ban đầu | 0 | 0 |
| HUD + Inventory cùng load coin | 2 | 0 |
| Spawner tạo hai Guard | 2 | 2 |
| Đóng Inventory | 1 | 2 |
| Despawn Guard 1 | 1 | 1 |
| Chuyển level, dỡ Guard 2, HUD còn sống | 1 | 0 |
| Kết thúc session, dỡ HUD | 0 | 0 |

Đây là **đếm quyền sở hữu theo bài toán**, không phải dự báo số MB RAM hoặc chính xác reference count của mọi dependency trong graph Addressables. Prefab, texture/material có thể được chia sẻ giữa nhiều asset, và bundle chỉ có thể được unload khi những người dùng liên quan đã nhả.

### 12.3. Ma trận test PlayMode

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| A | Load coin thành công | UI có Sprite, handle còn valid/succeeded cho tới lúc dỡ |
| B | Load key không tồn tại | Không dùng Result lỗi; handle failed được release |
| C | Đóng menu trước khi load kết thúc | Không hiện icon sau khi đóng; không giữ handle bị bỏ quên |
| D | Bật/tắt UI 10 lần | Mỗi lượt acquire có một đường release; không tăng số lease mãi |
| E | Hai UI dùng cùng Sprite, đóng một UI | UI còn lại giữ asset và hiển thị bình thường |
| F | Spawn/despawn cùng prefab nhiều lần | Mỗi instance giải phóng qua ReleaseInstance; không double release |
| G | Destroy spawner lúc request còn pending | Khi request hoàn tất, callback dọn instance/handle |
| H | Clone bằng Object.Instantiate từ prefab đã load | Prefab handle được giữ cho tới khi mọi clone của pool hết |
| I | Unload scene nhưng session HUD còn sống | Chỉ resource thuộc level được dỡ; HUD không mất texture |
| J | Reload ngay sau unload | Đo asset churn/bundle load lại, cân nhắc session cache nếu cần |

### 12.4. Bài tập tự giải

**Đề bài:** Một level load `PFB_Bullet` một lần bằng `LoadAssetAsync<GameObject>`, tạo 30 clone bằng `Object.Instantiate` và pool chúng. Khi người chơi Pause, 12 clone active, 18 clone inactive. Có nên `Release(prefabHandle)` vì đang Pause? Khi chuyển level, thứ tự cleanup đúng là gì? Nếu dùng `InstantiateAsync` cho từng viên thay vì một prefab handle, cần lưu thông tin gì để despawn từng viên?

**Tự đối chiếu:**

- **Không release chỉ vì Pause**: các clone vẫn tồn tại và có thể sử dụng texture/material của prefab dù đang inactive; pool vẫn là owner của prefab handle.
- Khi dỡ pool: ngừng spawn → hủy/trả hết 30 clone theo policy → nhả `prefabHandle` **một lần**.
- Với mỗi lần `InstantiateAsync`, owner giữ handle/instance tương ứng và gọi `ReleaseInstance` đúng từng lượt; không lấy một handle duy nhất giải phóng cả 30 instance.
- Nếu level đã unload khi một async load hoàn tất, callback phải nhận ra owner đã đóng và release kết quả thay vì tạo instance mồ côi.

## 13. Lỗi thường gặp

| Sai lầm | Hậu quả | Quy tắc khắc phục |
| --- | --- | --- |
| Quên release khi đóng UI | Ref-count/bundle có thể được giữ suốt session | Ghép acquire với `OnDisable`/scope Dispose rõ ràng |
| Release ngay trong callback load thành công rồi mới dùng `Result` | Handle không còn hợp lệ, dependency có thể bị dỡ | Giữ handle suốt thời gian UI/instance sử dụng |
| Chỉ `Destroy` object từ `InstantiateAsync` | Addressables không nhận đủ tín hiệu giảm ref-count | Gọi `ReleaseInstance` theo handle/instance phù hợp |
| Gọi `ReleaseInstance` với clone từ `Object.Instantiate` | Không có mapping instance Addressables tương ứng | `Destroy(clone)`; release prefab load handle khi hết clone |
| Hai hệ copy cùng một handle rồi đều release | Double release / invalid handle | Mỗi owner có lease riêng hoặc một service quản lý ref-count |
| Dùng `handle.Result` khi Status Failed | Null/exception hoặc dữ liệu không sẵn sàng | Kiểm tra `IsDone` và `Status` |
| Tắt GameObject chứa coroutine và quên handle | Coroutine dừng nhưng operation có thể còn chạy | Cleanup trong `OnDisable/OnDestroy`; đừng chỉ dựa vào dòng sau `yield` |
| Release handle nhưng số MB không giảm ngay | Shared dependency, bundle còn dùng hoặc deferred unloading | Kiểm tra đồ thị bundle/owner và Memory Profiler |
| Load/release cùng asset mỗi lần hover UI | Asset churn và spike | Điều chỉnh cache scope/preload theo dữ liệu profile |
| Dùng `WaitForCompletion` khi mở menu | Khựng main thread, có thể nguy hiểm với tải remote/WebGL | Dùng coroutine/callback không chặn |
| Dỡ level rồi callback vẫn Spawn Guard | Pending request không được kiểm tra lifetime | Cờ shutdown, generation token, release late result |
| Dỡ tất cả asset khi chuyển scene | HUD/pool persistent mất reference đang sử dụng | Phân biệt level scope và session scope |

## 14. Ghi nhớ và tài liệu Unity chính thức

**Một tài nguyên Addressables có vòng đời đúng khi có chủ sở hữu rõ, có handle được giữ đủ lâu và có đường giải phóng tương ứng.** Không đánh đồng GameObject bị hủy với dependency đã được release; không đánh đồng giảm reference count với RAM giảm ngay; cũng không xem đóng một menu là quyền giải phóng asset mà subsystem khác đang dùng.

Thứ tự an toàn khi thiết kế:

1. **Chọn scope** (UI, level, pool hoặc session) trước khi tải.
2. **Ghi lại handle/instance** của từng operation và trạng thái sở hữu.
3. **Kiểm tra Status** khi hoàn tất; luôn có cleanup cả đường lỗi và đường request lỗi thời.
4. **Dùng Result chỉ khi owner còn sống và giữ lease**.
5. **Dỡ đối tượng phụ thuộc trước**, rồi `Release` hoặc `ReleaseInstance` theo đúng API.
6. **Đo reference count lẫn bộ nhớ thực** qua các chu kỳ vào/ra scene và trên thiết bị đích.

### Tài liệu Unity chính thức

- [Addressables 2.x — Asynchronous operation handles](https://docs.unity.cn/Packages/com.unity.addressables@2.0/manual/AddressableAssetsAsyncOperationHandle.html)
- [Addressables 2.x — Memory management overview](https://docs.unity.cn/Packages/com.unity.addressables@2.3/manual/MemoryManagement.html)
- [Addressables 1.21 — InstantiateAsync API](https://docs.unity.cn/Packages/com.unity.addressables@1.21/api/UnityEngine.AddressableAssets.Addressables.InstantiateAsync.html)
- [Addressables 2.x — ReleaseInstance API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.ReleaseInstance.html)
- [Addressables 1.20 — Event Viewer](https://docs.unity.cn/Packages/com.unity.addressables@1.20/manual/EventViewer.html)
- [Addressables 2.x — AsyncOperationHandle API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.ResourceManagement.AsyncOperations.AsyncOperationHandle-1.html)
