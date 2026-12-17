# Quản lý nội dung cục bộ, từ xa và bản cập nhật nội dung

> **Chương:** Tải và quản lý tài nguyên  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nội dung đi cùng bản cài đặt (local)**, **nội dung tải theo nhu cầu (remote)** và **cập nhật nội dung sau phát hành**; chọn loại phù hợp với từng nhóm asset.
2. Giải thích vai trò của **Addressables**, **group**, **address/label**, **catalog**, **AssetBundle**, **profile**, **cache** và **AsyncOperationHandle** trong đường đi từ asset tới GameObject đang chạy.
3. Cấu hình nhóm local/remote, `Build Path` và `Load Path`; tạo bản build nội dung ban đầu và triển khai lên nơi lưu trữ HTTPS/CDN.
4. Thực hiện quy trình cập nhật catalog và tải dependency có kiểm soát, hiển thị dung lượng cần tải, xử lý lỗi mạng và trường hợp người chơi offline.
5. Quản lý thời gian sống của asset/instance và tham chiếu Addressables để tránh mất tài nguyên hoặc giữ AssetBundle trong bộ nhớ không cần thiết.
6. Phân biệt **content update** với **player/app update**, thực hiện phát hành có kiểm thử và phương án rollback khi nội dung mới không tương thích.
7. Thực hành một kịch bản gồm phần lõi cục bộ, màn chơi từ xa và bản cập nhật thay đổi một AssetBundle; dự đoán đúng lượng tải và cách xử lý cache.

## 1. Nội dung cục bộ, từ xa và cập nhật khác nhau thế nào?

Trong một game Unity, màn hình khởi động, font cơ bản và tutorial đầu tiên cần hoạt động ngay sau khi cài đặt. Một chapter bổ sung hoặc sự kiện theo mùa có thể chỉ cần tải khi người chơi chọn. Sau phát hành, đội vận hành lại muốn sửa prefab quái, âm thanh hoặc cân bằng dữ liệu **mà không buộc tải lại toàn bộ ứng dụng** khi thay đổi vẫn tương thích với mã đang cài.

Ba nhu cầu này khác nhau:

| Hình thức | Nơi phân phối ban đầu | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Local content** | Được đóng trong player/build hoặc phần dữ liệu cài đặt đi kèm. | Có sẵn khi cài xong; phù hợp khởi động và chơi offline. | Tăng dung lượng tải ứng dụng; muốn thay đổi phần đóng cố định thường phải phát hành player mới hoặc có pipeline update riêng. |
| **Remote content** | AssetBundle và catalog/dependency được lưu trên máy chủ/CDN, tải khi cần. | Giảm gói cài đặt ban đầu; tải thêm chapter, khu vực hoặc bộ skin có chọn lọc. | Phụ thuộc mạng cho lần tải đầu; cần cache, thông báo dung lượng và xử lý lỗi. |
| **Content update** | Nội dung mới được build từ dự án/nhánh đã phát hành và xuất bản qua catalog/bundle mới. | Có thể thay asset tương thích mà không phát hành lại mã player. | Không thay thế việc cập nhật C# đã biên dịch, native plugin, cấu hình player hay thay đổi không tương thích. |

**Remote không đồng nghĩa luôn tải lại:** asset từ xa có thể được cache sau lần tải thành công. **Local không đồng nghĩa chỉ được load đồng bộ:** Addressables có thể tải local bằng API bất đồng bộ để thống nhất mã gọi. Dù tải nhanh từ ổ đĩa, code vẫn phải tuân thủ trạng thái của operation.

### Chọn ranh giới nội dung theo nhu cầu thật

| Nội dung game | Gợi ý | Lý do |
| --- | --- | --- |
| Logo, UI khởi động, màn hình lỗi mạng, tutorial tối thiểu | **Local** | Không được chặn luồng khởi động khi chưa có internet. |
| Prefab nhân vật chính và shader thiết yếu dùng ngay từ đầu | **Local** nếu phải sẵn sàng; cân nhắc remote khi cho phép tải trước. | Asset phụ thuộc phải hiện diện cùng luồng dùng đầu tiên. |
| Chapter tự chọn, bản đồ sự kiện, voice-over ngôn ngữ tùy chọn | **Remote** | Không cần khiến mọi người chơi tải hết dữ liệu. |
| Bản sửa texture, prefab, audio, dữ liệu cân bằng tương thích | **Content update** trên pipeline Addressables | Thay nội dung với cơ chế catalog/dependency rõ ràng. |
| Thay logic tính damage, thêm class/script mới, đổi engine/runtime | **Player/app update** | Mã thực thi không được “hot patch” chỉ bằng một AssetBundle thông thường. |

## 2. Sơ đồ thành phần Addressables

Addressables là hệ thống Unity quản lý **địa chỉ asset**, phụ thuộc và tải tài nguyên dựa trên các resource locator/catalog; tùy cấu hình, dữ liệu được phân phối qua AssetBundle local hoặc remote.

```mermaid
flowchart TD
    P[Player đã phát hành] --> A[Addressables Runtime]
    A --> C[Catalog / Resource Locators]
    C --> L[Local bundles trong bản cài]
    C --> R[Remote bundles qua HTTPS/CDN]
    R --> K[Unity AssetBundle cache]
    L --> O[AsyncOperationHandle]
    K --> O
    O --> I[Prefab / Sprite / Scene / Audio]
    I --> G[GameObject, UI và gameplay]
```

| Thành phần | Trả lời câu hỏi nào? | Lưu ý thực tế |
| --- | --- | --- |
| **Address / AssetReference** | “Tôi muốn tải asset nào?” | Address nên ổn định; AssetReference là tham chiếu có thể gán qua Inspector. |
| **Label** | “Một tập asset nào cùng thuộc chapter/gói cần tải?” | Dùng làm key khi kiểm tra và tải trước dependency. |
| **Addressables Group** | “Các asset được build, nén và phân phối theo quy tắc nào?” | Nhóm không nhất thiết tương ứng đúng một bundle; phụ thuộc packing settings. |
| **Catalog** | “Key/label này trỏ tới resource/bundle nào?” | Catalog và hash từ xa cho phép nhận biết phiên bản thông tin tài nguyên. |
| **AssetBundle** | “Payload asset cụ thể được lưu/tải thế nào?” | Một bản cập nhật thường tải **bundle mới**, không sửa từng byte của bundle cũ tại chỗ. |
| **Profile** | “Build lên thư mục nào và runtime tìm ở URL nào?” | `RemoteBuildPath` khác `RemoteLoadPath`, không được nhầm đường dẫn máy build với URL người dùng. |
| **Cache** | “Payload đã tải có thể tái sử dụng không?” | Cache giúp tránh tải lại khi key/hash/bundle phù hợp, nhưng vẫn cần quản lý dung lượng. |
| **AsyncOperationHandle** | “Tác vụ tải đã xong chưa, có thành công không, ai sở hữu tham chiếu?” | Phải giữ tới khi dùng xong và `Release`/`ReleaseInstance` đúng loại. |

### Address, label và vòng đời không phải một thứ

Một prefab `Enemy_Golem` có thể mang address `enemies/golem`, label `chapter-02` và `common-enemies`. Address là **key để tìm asset**; label dùng để **tải nhóm phụ thuộc hoặc chọn theo danh mục**; lifetime được quản lý bởi handle và các instance đang dùng. Đổi label không tự giải phóng một prefab đã spawn; đổi key cũng không tự tạo content update nếu chưa build và xuất bản nội dung tương ứng.

## 3. Cấu hình local/remote groups và profile

Chuẩn bị package **Addressables** (`com.unity.addressables`) phù hợp phiên bản Unity qua **Package Manager**, rồi mở **Window > Asset Management > Addressables > Groups** (đường dẫn menu có thể thay đổi theo phiên bản).

Ví dụ nhóm asset:

| Group | Nội dung | Build Path | Load Path | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| `Bootstrap_Local` | UI khởi động, font tối thiểu, tutorial prefab | `LocalBuildPath` | `LocalLoadPath` | Được đóng trong build/player theo cấu hình. |
| `Chapter01_Remote` | Map, enemy prefabs, audio riêng chapter 1 | `RemoteBuildPath` | `RemoteLoadPath` | Nằm trên server/CDN, tải khi chọn chapter. |
| `Seasonal_Remote` | Skin, VFX và prefab sự kiện theo mùa | `RemoteBuildPath` | `RemoteLoadPath` | Chỉ tải khi người chơi vào sự kiện. |
| `Shared` | Prefab/texture/shader dùng chung nhiều nội dung | **Chọn theo vòng đời** | Theo nơi đóng gói | Tránh nhân bản dependency không kiểm soát. |

**Thiết lập cơ bản:**

1. Đánh dấu asset cần tải là **Addressable**; đặt address rõ nghĩa, label như `chapter-01` hoặc `season-winter`.
2. Ở **Addressables Profiles**, cấu hình `RemoteBuildPath` là thư mục **đầu ra trên máy/build agent** (ví dụ thư mục output dùng để upload).
3. Đặt `RemoteLoadPath` thành URL HTTPS **mà player thực tế truy cập**, ví dụ `https://cdn.example.invalid/game/live/[BuildTarget]` — đây chỉ là URL minh họa, **không phải máy chủ hoạt động**.
4. Gán **Build & Load Paths** cho từng group. Với group remote, đường build và load phải tương ứng nơi sẽ upload bundle và nơi player lấy bundle.
5. Kiểm tra **Bundle Mode/packing**, compression, nhãn label và dependency. Những asset lớn dùng chung cần được xem bằng công cụ phân tích build để tránh đóng gói lặp.
6. Nếu muốn cập nhật catalog sau phát hành, bật cấu hình **Build Remote Catalog** trong Addressables Settings cho bản phát hành ngay từ đầu.

**Đừng chỉ sửa URL trong Inspector rồi coi đã triển khai xong.** Sau build, phải đưa những file catalog/hash/bundle được tạo tới nơi phù hợp theo cấu trúc URL, cấu hình máy chủ/CDN để truy cập đúng, và thử bằng **player build** thay vì chỉ Play Mode.

### Hai cách Play Mode dễ bị nhầm

Ở Editor, chế độ dùng dữ liệu trực tiếp từ Asset Database có thể tìm asset dù **chưa build bundle** hoặc chưa upload. Để thử pipeline gần bản phát hành, dùng **Use Existing Build** hoặc player build theo workflow/version đang dùng, sau khi build Addressables content thật. Kết quả “Play Mode chạy được” không chứng minh CDN, cache hay remote catalog đã được triển khai đúng.

## 4. Định nghĩa dependency trước khi phát hành

Ví dụ chapter 1 có `Level01` scene, `Enemy_Golem` prefab, shared material và audio:

```text
Label: chapter-01
  ├─ Level01 (scene)
  │  ├─ Prefab Enemy_Golem
  │  └─ Texture / Material môi trường
  ├─ Audio_Chapter01
  └─ Shared Shader / Material (có thể dùng chung)
```

**Không giả định mỗi asset thành một bundle.** Unity Addressables build có thể pack theo group, entry hoặc biến thể cấu hình; asset không được đánh dấu Addressable nhưng được tham chiếu trực tiếp cũng có thể được kéo vào bundle như dependency. Một material/texture được tham chiếu từ hai bundle remote khác nhau có nguy cơ bị **đóng gói lặp**, tăng dung lượng tải và bộ nhớ.

Kiểm tra **Analyze**, **Build Layout** và các báo cáo dependency của Addressables theo phiên bản đang dùng. Với tài nguyên chia sẻ lớn, có thể đưa vào group shared có chủ đích, nhưng phải tính luôn **thời điểm nạp**: nếu buộc tutorial local phụ thuộc vào bundle chỉ có remote, gameplay offline sẽ không còn hoạt động như yêu cầu.

## 5. Xây bản nội dung đầu tiên để phát hành

Một quy trình phát hành bản đầu (ví dụ player `1.0.0`) nên thống nhất:

1. **Khóa nội dung/nhánh release:** xác định phiên bản Unity, Addressables package, mã gameplay, cấu trúc prefab và schema dữ liệu.
2. **Xác nhận groups và profile:** local trong player, remote tới đúng môi trường như `staging` hoặc `production`; không dùng CDN production khi đang thử tính năng chưa duyệt.
3. **Bật Build Remote Catalog** nếu dùng cập nhật catalog từ xa. Kiểm tra đường dẫn build/load, labels, shader/dependency.
4. Chạy **Addressables content build** đúng workflow phiên bản đang dùng, ví dụ **New Build > Default Build Script** cho bản phát hành ban đầu.
5. **Lưu file trạng thái build** như `addressables_content_state.bin` cùng artifact release ở một nơi được quản lý. File này rất quan trọng cho quy trình **Update a Previous Build** sau này; không tạo lại file state tùy tiện từ code hiện tại rồi coi như state của bản đã phát hành.
6. Upload **bundles** và **remote catalog + hash** tới staging, kiểm thử từ **player build**; kiểm tra URL thực, quyền truy cập, kiểu phản hồi server, cache và tải lặp.
7. Chỉ sau khi đã kiểm thử, phát hành player ứng với bản nội dung đó và triển khai tới production theo kế hoạch.

### Nguyên tắc đường dẫn

`RemoteBuildPath` cho biết **ghi file ở đâu lúc build**; `RemoteLoadPath` là **runtime URL để tải**. Một lỗi phổ biến là để Load Path thành `C:\...` hoặc thư mục của máy CI: điều đó có thể hoạt động trên máy phát triển nhưng thất bại trên điện thoại.

URL chứa `[BuildTarget]`, thông tin version hoặc profile variables phải được giải quyết đúng trong thời điểm build. Đừng nối đường dẫn hoặc đổi host giữa chừng khi catalog đã được tạo và trỏ tới bundle ở một URL cụ thể.

## 6. Khởi động game: kiểm tra catalog, tải dependency, rồi mới mở màn

Một thứ tự dễ kiểm soát khi người chơi chọn chapter remote:

```mermaid
flowchart TD
    A[Khởi động UI local] --> B{Có cần kiểm tra catalog mới?}
    B -->|Có, có mạng| C[CheckForCatalogUpdates]
    C --> D{Catalog mới hợp lệ?}
    D -->|Có| E[UpdateCatalogs]
    D -->|Không hoặc không thay đổi| F[GetDownloadSizeAsync]
    E --> F
    B -->|Offline / bỏ qua| F
    F --> G{Kích thước download > 0?}
    G -->|Có| H[DownloadDependenciesAsync]
    G -->|Không| I[Tải prefab / scene]
    H -->|Thành công| I
    H -->|Lỗi| J[Thông báo + Retry / chế độ offline]
```

**Quan trọng:** trước khi cập nhật catalog, nên hạn chế các tác vụ tải/instance đang hoạt động cho cùng nhóm nội dung và làm rõ chính sách phiên bản. Cập nhật locator khi scene hoặc prefab cũ vẫn đang được sử dụng có thể khiến những lần load sau trỏ sang nội dung mới trong khi object hiện tại vẫn phụ thuộc bundle cũ. Khi cập nhật lớn, cách đơn giản nhất là thực hiện **ở màn khởi động hoặc trước khi vào chapter**, không thay catalog giữa lúc chiến đấu.

### Ba API cần phân biệt

| API | Tác dụng | Có phải tải toàn bộ asset ngay? |
| --- | --- | --- |
| `Addressables.CheckForCatalogUpdates()` | Tìm danh sách catalog có thông tin phiên bản mới, thường cần truy cập remote hash. | Không tải chapter; chỉ kiểm tra catalog. |
| `Addressables.UpdateCatalogs(...)` | Cập nhật resource locators/catalog theo phiên bản mới. | Không đồng nghĩa đã download mọi bundle mà catalog mới tham chiếu. |
| `Addressables.GetDownloadSizeAsync(keyOrLabel)` | Ước tính lượng dependency còn cần tải cho key/label với cache hiện tại. | Chưa tải dependency. |
| `Addressables.DownloadDependenciesAsync(keyOrLabel)` | Tải những bundle/dependency cần thiết vào cache. | Chưa tự instantiate prefab hoặc load scene gameplay. |
| `Addressables.LoadAssetAsync<T>` / `InstantiateAsync` / `LoadSceneAsync` | Sử dụng nội dung sau khi đã xác định key. | Có thể kích hoạt tải dependency khi chúng chưa có trong cache. |

**Nếu bỏ qua bước predownload**, lần đầu gọi `LoadAssetAsync` vẫn có thể tải remote data trong lúc người chơi đang chờ màn chơi. Predownload cho phép người dùng **biết trước dung lượng và tải ở một điểm kiểm soát được**, nhưng không thay đổi cơ chế sở hữu handle sau khi asset được dùng.

## 7. C# thực hành: kiểm tra catalog và tải trước chapter

Ví dụ dưới đây dùng **Addressables** và coroutine để kiểm tra catalog, đo dung lượng cần tải cho label `chapter-01`, tải dependency vào cache rồi thông báo nội dung đã sẵn sàng. Tạo file **`ChapterContentPreloader.cs`**, gắn trên một GameObject điều phối ở màn hình local; **giữ GameObject tồn tại cho đến khi coroutine kết thúc**. Các lệnh nên chạy sau khi đã cấu hình Addressables và triển khai remote catalog/bundle.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class ChapterContentPreloader : MonoBehaviour
{
    [SerializeField] private string chapterLabel = "chapter-01";
    [SerializeField] private bool checkRemoteCatalog = true;

    private bool busy;
    public bool IsReady { get; private set; }

    [ContextMenu("Prepare Chapter (Play Mode)")]
    public void PrepareChapter()
    {
        if (!Application.isPlaying || busy) return;
        StartCoroutine(PrepareRoutine());
    }

    private IEnumerator PrepareRoutine()
    {
        busy = true;
        IsReady = false;

        // Chạy tại màn hình khởi động, trước khi load chapter.
        if (checkRemoteCatalog)
        {
            var check = Addressables.CheckForCatalogUpdates(false);
            yield return check;

            var catalogs = new List<string>();
            if (check.Status == AsyncOperationStatus.Succeeded &&
                check.Result != null)
            {
                catalogs.AddRange(check.Result);
            }
            else
            {
                Debug.LogWarning(
                    "Không kiểm tra được catalog mới; thử dữ liệu đã biết/cache.",
                    this);
            }
            Addressables.Release(check);

            if (catalogs.Count > 0)
            {
                // false: giữ handle để kiểm tra Status trước khi Release.
                var update = Addressables.UpdateCatalogs(
                    autoReleaseHandle: false,
                    catalogs: catalogs);
                yield return update;

                bool updated = update.Status ==
                    AsyncOperationStatus.Succeeded;
                Addressables.Release(update);

                if (!updated)
                {
                    Debug.LogError("Cập nhật catalog thất bại.", this);
                    busy = false;
                    yield break;
                }
            }
        }

        var sizeHandle = Addressables.GetDownloadSizeAsync(chapterLabel);
        yield return sizeHandle;

        if (sizeHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogError("Không xác định được dependency của chapter.", this);
            Addressables.Release(sizeHandle);
            busy = false;
            yield break;
        }

        long bytesToDownload = sizeHandle.Result;
        Addressables.Release(sizeHandle);
        Debug.Log($"Dung lượng cần tải: {bytesToDownload} byte.", this);

        if (bytesToDownload > 0)
        {
            // Có thể kiểm tra Wi-Fi, quota, quyền tải và xin xác nhận UI tại đây.
            var download = Addressables.DownloadDependenciesAsync(
                chapterLabel, false);

            float lastLoggedProgress = -1f;
            while (!download.IsDone)
            {
                float progress = download.GetDownloadStatus().Percent;
                if (progress >= lastLoggedProgress + 0.25f)
                {
                    Debug.Log($"Tải chapter: {progress:P0}", this);
                    lastLoggedProgress = progress;
                }
                yield return null;
            }

            bool downloaded = download.Status ==
                AsyncOperationStatus.Succeeded;
            Addressables.Release(download);

            if (!downloaded)
            {
                Debug.LogError("Tải dependency thất bại; cho phép Retry.", this);
                busy = false;
                yield break;
            }
        }

        IsReady = true;
        busy = false;
        Debug.Log("Chapter đã sẵn sàng để LoadScene/Instantiate.", this);
    }
}
```

### Cách dùng và giới hạn của mẫu

- Trong `Addressables Groups`, gán các nội dung chapter 1 vào label chính xác **`chapter-01`**. Khi nhấn **Prepare Chapter (Play Mode)**, script kiểm tra bản catalog có thể cập nhật rồi mới đo download size.
- Nếu catalog không truy cập được do mất mạng, script tiếp tục thử bằng resource locator/cache đã có. Điều đó **không bảo đảm** chapter vẫn dùng được: nếu chưa cache bundle bắt buộc, bước download sẽ thất bại. Game nên cho phép **Retry** hoặc quay về nội dung local.
- Nếu catalog update thất bại, mẫu **dừng** thay vì giả định trạng thái resource locator vẫn nhất quán. Một game production cần cơ chế khởi tạo lại hoặc rollback về bản catalog đã được xác minh.
- `GetDownloadSizeAsync` phản ánh lượng dependency cần tải theo catalog/cache hiện tại; đó là **ước tính để quyết định tải**, không phải cam kết số byte mạng cuối cùng trong mọi điều kiện CDN, nén, lỗi và thử lại.
- Mẫu cố ý **không hỗ trợ hủy giữa chừng**. Đừng destroy hoặc disable GameObject sở hữu coroutine lúc operation còn chạy rồi quên handle. Trong sản phẩm thật, đặt tác vụ ở **service tồn tại đủ lâu** và quản lý cancellation, callback hoàn tất, handle/retry đúng vòng đời trước khi rời scene.
- `IsReady = true` chỉ xác nhận **các dependency đã được chuẩn bị** cho label tại thời điểm kiểm tra, không chứng minh mọi prefab đều hợp lệ hay scene đã load. Lỗi prefab/scene phải được xử lý ở bước sử dụng.

**Chú ý API theo phiên bản:** ví dụ minh họa luồng trong Addressables phổ biến; nếu project dùng một phiên bản package có overload hoặc tên đối số khác, đối chiếu API của **đúng package đã cài**, nhất là `UpdateCatalogs`, rồi giữ nguyên nguyên tắc kiểm tra `Status` và release handle.

## 8. C# thực hành: instantiate prefab và giải phóng đúng handle

Giả sử label `chapter-01` đã chuẩn bị xong và cần spawn một prefab kẻ địch Addressable. Dùng `AssetReferenceGameObject` trong Inspector sẽ tránh hard-code địa chỉ string. Để Addressables quản lý cả **instance lẫn dependency**, dùng `InstantiateAsync` và `ReleaseInstance` tương ứng.

Tạo file **`AddressableEnemySpawner.cs`**:

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressableEnemySpawner : MonoBehaviour
{
    [SerializeField] private AssetReferenceGameObject enemyPrefab;
    [SerializeField] private Transform spawnPoint;

    private AsyncOperationHandle<GameObject> instanceHandle;
    private bool hasHandle;
    private bool loading;

    [ContextMenu("Spawn Enemy (Play Mode)")]
    public void Spawn()
    {
        if (!Application.isPlaying || hasHandle ||
            enemyPrefab == null || !enemyPrefab.RuntimeKeyIsValid())
            return;

        Vector3 position = spawnPoint != null
            ? spawnPoint.position : transform.position;
        Quaternion rotation = spawnPoint != null
            ? spawnPoint.rotation : transform.rotation;

        loading = true;
        hasHandle = true;
        instanceHandle = enemyPrefab.InstantiateAsync(position, rotation);
        instanceHandle.Completed += OnSpawnCompleted;
    }

    private void OnSpawnCompleted(AsyncOperationHandle<GameObject> op)
    {
        loading = false;

        if (op.Status == AsyncOperationStatus.Succeeded &&
            op.Result != null)
        {
            Debug.Log("Đã spawn Enemy qua Addressables.", this);
        }
        else
        {
            Debug.LogError("Không thể instantiate Enemy.", this);
            Addressables.Release(op);
            hasHandle = false;
        }
    }

    [ContextMenu("Despawn Enemy (Play Mode)")]
    public void Despawn()
    {
        // Tránh release một operation đang chờ hoàn tất.
        if (!hasHandle || loading) return;

        Addressables.ReleaseInstance(instanceHandle);
        hasHandle = false;
    }

    private void OnDestroy()
    {
        if (!hasHandle) return;

        // Nếu owner biến mất khi còn tải, chuyển trách nhiệm
        // giải phóng sang callback hoàn tất; không bỏ rơi handle.
        if (loading)
        {
            instanceHandle.Completed -= OnSpawnCompleted;
            instanceHandle.Completed += op =>
            {
                if (op.Status == AsyncOperationStatus.Succeeded &&
                    op.Result != null)
                    Addressables.ReleaseInstance(op);
                else
                    Addressables.Release(op);
            };
        }
        else
        {
            Addressables.ReleaseInstance(instanceHandle);
        }

        hasHandle = false;
    }
}
```

**Thử:** đánh dấu prefab Enemy là Addressable, kéo nó vào `Enemy Prefab`, gán `Spawn Point`; khi vào Play Mode, gọi **Spawn Enemy**, chờ xuất hiện rồi gọi **Despawn Enemy**. Kiểm tra Profiler khi tải lại: dependency phù hợp có thể được dùng lại từ cache, nhưng prefab instance phải được release khi không còn dùng.

### Không nhầm tải asset với tạo instance

| API / thao tác | Bạn sở hữu gì? | Cách giải phóng |
| --- | --- | --- |
| `Addressables.LoadAssetAsync<T>(key)` | Handle tham chiếu tới asset được load. | `Addressables.Release(handle)` **sau khi mọi người dùng asset không còn cần nó**. |
| `Addressables.InstantiateAsync(...)` | Handle instance được Addressables tạo và theo dõi. | `Addressables.ReleaseInstance(handle)` khi không còn dùng instance. |
| `Object.Instantiate(loadedPrefab)` | GameObject tạo thủ công từ asset đã load. | `Destroy(instance)` và giữ handle asset **cho tới khi các instance thủ công không còn phụ thuộc**; Addressables không tự tăng ref count cho `Object.Instantiate` thông thường. |
| `DownloadDependenciesAsync(label)` | Tác vụ tải/giữ dependency trong quá trình operation. | Release **operation handle** sau khi hoàn tất; cache trên đĩa có vòng đời riêng. |

**Nguyên tắc:** `Release` giảm số tham chiếu Addressables đang theo dõi; nó **không đồng nghĩa** xóa ngay file bundle trong cache trên đĩa, và cũng không bảo đảm tài nguyên GPU/RAM giảm tức thì khi còn reference khác. Với game dùng pooling, cần thiết kế pool **sở hữu reference đến asset/instance** và release đúng lúc cả pool được giải phóng.

## 9. Nội dung offline, cache và xử lý mạng không ổn định

**Thiết kế offline phải bắt đầu từ nội dung local.** Người chơi không có mạng cần thấy màn hình khởi động, trạng thái kết nối, nút Retry và nội dung đã cam kết chơi offline. Nếu toàn bộ màn hình đầu tiên nằm trong bundle remote chưa cache, ngay cả nút báo lỗi mạng cũng có thể không hiển thị.

### Một luồng fallback có kiểm soát

| Trường hợp | Hành vi đề xuất | Không nên khẳng định |
| --- | --- | --- |
| Thiết bị có mạng, bundle chưa có cache | Hiển thị dung lượng, hỏi xác nhận và tải; chỉ mở chapter khi hoàn tất. | “Remote asset sẽ có ngay như local”. |
| Có cache đúng phiên bản, mạng mất | Dùng nội dung đã cache nếu catalog/locator hiện có vẫn trỏ đúng dependency đó. | “Mọi asset remote đều dùng được offline”. |
| Chưa từng tải chapter, hiện offline | Thông báo cần kết nối, cho phép quay về tutorial/local content. | “`GetDownloadSizeAsync` = 0 cho mọi asset khi offline”. |
| Catalog check thất bại, bản đã tải còn dùng được | Có thể cho phép dùng catalog/cache trước đó sau khi xác minh key và dependency. | “Bản catalog mới chắc chắn đã có”. |
| Download thất bại giữa chừng | Thông báo, cho Retry có chính sách; giữ những dữ liệu đã cache hợp lệ. | “Bản tải dở đã đủ để load mọi asset”. |
| Thiết bị gần hết dung lượng | Ước tính nhu cầu lưu bundle mới và vùng an toàn; báo trước hoặc hoãn tải. | “Chỉ cần còn trống đúng số byte download báo”. |

**Cache khác tham chiếu runtime:** download thành công có thể lưu bundle trên đĩa. Đóng scene và `Addressables.ReleaseInstance` giúp giải phóng reference runtime nhưng có thể **không xóa bundle trong cache**. Ngược lại, xóa cache khi asset đang dùng không tự giải phóng các object đã load.

### Chính sách tải xuống thân thiện người dùng

- Chỉ predownload nhóm người chơi sắp dùng; để người chơi chọn tải gói voice/texture tùy chọn.
- Hiển thị **dung lượng ước tính**, tiến độ, trạng thái kết nối và nút Retry. Trên mobile, nên có chính sách xác nhận khi tải bằng dữ liệu di động.
- Giới hạn số tác vụ mạng song song và tránh yêu cầu nhiều chapter không cần thiết khi mạng chậm.
- Nếu người chơi có thể hủy, phải làm rõ **cancel ở lớp UI** khác với **hủy operation đang chạy**; thiết kế coordinator giữ và release handle đúng lúc, không chỉ gọi `StopCoroutine` rồi để operation bị bỏ rơi.
- Khi chuyển account/scene, đừng xóa cache toàn dự án chỉ để “giải phóng RAM”; nếu có chính sách xóa cache, cần tránh làm mất nội dung offline đã hứa với người chơi.

## 10. Phát hành content update sau khi player đã ra mắt

Giả sử player `1.0.0` đã phát hành cùng local bootstrap và catalog remote. Đội thiết kế sửa prefab enemy và audio của chapter 1 nhưng **không sửa code C#**, không đổi schema dữ liệu mà player đang đọc.

### Quy trình cập nhật theo release state

1. **Lấy lại state của bản đã phát hành:** sử dụng đúng artifact `addressables_content_state.bin` và thiết lập Addressables/version liên quan đến player `1.0.0`. Bảo quản cùng mã commit, phiên bản Unity/package và cấu hình build.
2. **Chỉnh nội dung hợp lệ:** thay prefab/texture/audio theo hợp đồng mà code hiện tại hiểu; không tùy tiện đổi script component hoặc xóa asset/label vẫn được player cũ tham chiếu.
3. **Kiểm tra Content Update Restrictions:** Addressables có các lựa chọn kiểu **Cannot Change Post Release** và **Can Change Post Release** (cách hiển thị/tên có thể khác theo phiên bản). Xem cảnh báo bằng công cụ Content Update Restrictions và phân nhóm static/dynamic phù hợp.
4. Chạy workflow **Update a Previous Build** dựa trên **state của bản đã phát hành**, không chạy lại một bản New Build rồi coi là bản content update tương thích.
5. Kiểm tra **build layout, dependency và bundle thay đổi**. Trong nhóm hạn chế sửa sau release, Unity có thể chuyển những asset đã đổi sang nhóm/bundle remote cập nhật, thay vì ghi đè nội dung của bundle ban đầu.
6. Upload **những bundle mới** tới staging. Kiểm tra mọi URL mà catalog mới trỏ tới đều trả đúng file.
7. Upload **catalog mới**, xác nhận nó hợp lệ; công bố **remote hash/thông tin phiên bản** sau cùng trong một bước chuyển đổi được kiểm soát để client không nhìn thấy catalog mới khi bundle chưa sẵn sàng.
8. Thử **player `1.0.0` thật**, không chỉ bản chạy ở Editor: cài mới, cập nhật từ cache cũ, mạng chậm, offline, thoát giữa tải, và so asset trước/sau.
9. Chỉ khi đã đạt tiêu chí, triển khai production; ghi lại artifact, checksum/bundle names, thời điểm, phiên bản client được hỗ trợ và đường rollback.

**Thứ tự xuất bản quan trọng:** không công bố catalog/hash trỏ tới bundle **chưa upload**; cũng không xóa bundle cũ khi những client giữ catalog cũ vẫn đang hoạt động. Tùy hạ tầng CDN, việc thay file và cache edge có thể không đồng bộ tức thời, nên ưu tiên tên bundle có hash/phiên bản và triển khai bất biến (immutable artifacts).

### Khi nào content update **không** đủ?

| Thay đổi | Content update đơn thuần có đủ không? | Lý do |
| --- | --- | --- |
| Đổi texture, audio, dữ liệu tùy chọn tương thích schema | **Thường có thể**, sau khi build đúng pipeline. | Player hiện tại đã hiểu loại asset và hành vi. |
| Thay prefab chỉ dùng những MonoBehaviour đã nằm trong player | **Có thể**, cần kiểm tra references và serialized fields. | Không có mã thực thi mới, nhưng vẫn phải xác minh tương thích. |
| Thêm class C# mới hoặc đổi thuật toán damage trong mã biên dịch | **Không** đối với pipeline Addressables thông thường. | AssetBundle không phải bản cập nhật assembly/runtime của player. |
| Đổi API dữ liệu khiến player cũ không đọc được | **Không an toàn** nếu chỉ cập nhật bundle. | Cần versioning/migration hoặc nâng bản player. |
| Đổi Unity engine/plugin native, quyền ứng dụng hoặc player settings | **Cần player update** theo quy trình nền tảng. | Thuộc binary và môi trường chạy, không phải chỉ nội dung asset. |

**Nên gắn khả năng tương thích vào dữ liệu:** ví dụ một chapter có `contentSchemaVersion = 2` thì player hỗ trợ schema 1 phải không tự tải/khởi tạo nó như thể cùng cấu trúc. Có thể sử dụng manifest/metadata do dự án quản lý để chọn catalog theo phiên bản player hoặc chặn nội dung vượt khả năng; chỉ có một remote hash **không tự giải quyết** compatibility.

## 11. Rollback, xóa cache và an toàn phân phối

### Phương án rollback

Rollback nội dung là việc **phục hồi đường truy cập tới một phiên bản catalog/bundle còn hợp lệ** cho những player được hỗ trợ, không đơn thuần là đặt lại một số version trong UI:

1. Giữ **catalog + hash + bundle** của bản release tốt gần nhất và bản player tương ứng.
2. Khi bản cập nhật lỗi, ngừng công bố catalog mới; chuyển pointer/manifest hoặc cấu hình CDN về **catalog đã kiểm chứng** theo kiến trúc triển khai.
3. Kiểm tra một client **đã tải catalog mới** có thể phục hồi bằng quy trình restart/reinitialize/điều chỉnh cache theo thiết kế; không giả định mọi client tự rollback ngay trong session.
4. Bảo đảm bundle cũ vẫn được phục vụ tới khi không còn client hợp lệ cần chúng.
5. Ghi lại lỗi, phân nhóm người dùng chịu tác động và kiểm tra dữ liệu save không bị một content schema mới làm hỏng trước khi rollback.

**Xóa cache có kế hoạch:** Addressables có các API quản lý/clean bundle cache theo phiên bản. Chỉ thực hiện khi các resource handle đang dùng đã được xử lý và đã xác minh catalog nào cần giữ. Một cơ chế “Clear All Cache” tự động khi mở game có thể buộc tải lại hàng GB và phá trải nghiệm offline.

### Bảo mật và tin cậy

- Dùng **HTTPS**, giới hạn quyền upload/ghi lên CDN, giám sát integrity và kiểm tra truy cập. URL nội dung công khai không nên chứa bí mật API key trong player.
- Hash của catalog/bundle dùng để nhận biết thay đổi/cache **không mặc nhiên là chữ ký số bảo đảm nguồn nội dung đáng tin**. Nếu ứng dụng có yêu cầu chống giả mạo nghiêm ngặt, cần cơ chế xác thực/phân phối đáng tin ở tầng hạ tầng hoặc ứng dụng.
- Không dùng Addressables như phương án chạy **mã C# tùy ý từ server**. Kiểm tra dữ liệu/asset được load để tránh thay đổi gameplay không tương thích và tránh lỗ hổng do tin tưởng nội dung từ ngoài.
- Phân biệt **quyền sử dụng nội dung** với **đường tải file**: gói DLC có quyền truy cập cần cơ chế xác thực/ủy quyền phù hợp, không chỉ ẩn label hay nút bấm.

## 12. Đo hiệu năng và chi phí vận hành

| Chỉ số | Tại sao đo? | Dụng cụ/điểm kiểm tra |
| --- | --- | --- |
| Kích thước bản cài | Local quá lớn làm người chơi tải app lâu. | Player build size và build layout. |
| Lượng tải lần đầu mỗi chapter | Quyết định thông báo/quota/chính sách Wi-Fi. | `GetDownloadSizeAsync`, số byte thực qua CDN, build report. |
| Thời gian đến lúc gameplay sẵn sàng | Bao gồm mạng, giải nén, load và instantiate. | Timestamps/Profiler trên thiết bị đích. |
| RAM/GPU memory khi chapter chạy | Nhiều bundle/texture có thể cùng resident. | Unity Profiler/Memory Profiler. |
| AssetBundle cache trên đĩa | Phiên bản mới và cũ có thể cùng tồn tại. | Thống kê cache/storage của app. |
| Số bundle/dependency tải | Quá nhiều file nhỏ tăng overhead; quá ít bundle lớn gây cập nhật nặng. | Addressables Build Layout, phân tích dependency. |
| Tỷ lệ download thất bại và retry | CDN, mạng yếu, dung lượng lưu trữ ảnh hưởng trải nghiệm. | Telemetry vận hành có kiểm soát, log lỗi đã chuẩn hóa. |

**Không có cấu hình nhóm luôn tối ưu.** Một bundle lớn có thể giảm số request nhưng khiến thay một texture nhỏ phải tải lại cả bundle. Nhiều bundle nhỏ giúp cập nhật chọn lọc nhưng tăng metadata, yêu cầu mạng và chi phí xử lý. Chọn theo **đồ thị phụ thuộc, cùng thời điểm sử dụng và tần suất đổi**, rồi đo ở thiết bị đích.

## 13. Bài thực hành: chapter tải từ xa và một bản cập nhật sau phát hành

**Tình huống:** game Unity có tutorial chơi được offline, còn chapter 1 được chọn tải qua mạng. Trong bản đầu, chapter 1 được đóng thành ba bundle riêng với các kích thước minh họa:

| Bundle | Nội dung | Kích thước payload ví dụ |
| --- | --- | ---: |
| `chapter01_map_v1` | Scene/bản đồ | **8 MiB** |
| `chapter01_enemies_v1` | Prefab/quái và asset liên quan | **12 MiB** |
| `chapter01_audio_v1` | Âm thanh | **5 MiB** |
| **Tổng chapter 1** | Ba bundle chưa cache | **25 MiB** |

Phần local gồm bootstrap UI và tutorial, giả sử **40 MiB** trong player. Các bundle remote phía trên **độc lập về dependency và không nén chênh lệch**; số liệu chỉ để tính minh họa, **không dự đoán tự động** dung lượng thực tế của project.

Sau khi người chơi tải đủ chapter 1, đội phát triển chỉnh prefab Enemy nhưng không thay map, audio hay code. Workflow content update tạo một bundle **`chapter01_enemies_v2` 12 MiB** cùng catalog trỏ tới bundle mới. Giả định cache bản trước còn nguyên, các dependency khác không đổi.

### Phần A — Thiết lập bản phát hành đầu

1. Tạo `Bootstrap_Local` với menu, UI lỗi mạng, tutorial prefab; đặt **LocalBuildPath/LocalLoadPath**.
2. Tạo `Chapter01_Remote` và label **`chapter-01`** cho các asset cần tải. Đặt **RemoteBuildPath** và **RemoteLoadPath** trỏ tới staging HTTPS phù hợp.
3. Bật **Build Remote Catalog** và build Addressables content đầu; kiểm tra output có catalog, hash/bundles theo cách phiên bản đang dùng tạo ra.
4. Lưu `addressables_content_state.bin` của bản ban đầu cùng metadata release; upload artifact lên **staging**.
5. Tạo một GameObject bootstrap có `ChapterContentPreloader` với label `chapter-01`, gắn UI nếu cần; trong Play Mode dùng menu **Prepare Chapter** và quan sát log dung lượng/tải.
6. Gắn `AddressableEnemySpawner` trên một object điều phối khi vào chapter. Gán `AssetReferenceGameObject` tới prefab Enemy; thử `Spawn` rồi `Despawn` và quan sát dependency/reference qua Profiler.

### Phần B — Kiểm tra offline và bản cập nhật

1. **Lần cài mới, chưa có cache:** dự đoán chapter cần tải **25 MiB** nếu cả ba bundle chưa có sẵn. Chạy thử và ghi **số byte thực** thay vì mặc định giống bảng.
2. **Lần mở thứ hai với cache hợp lệ:** nếu catalog và bundle không đổi, `GetDownloadSizeAsync("chapter-01")` có thể trả **0 byte**. Tắt mạng và kiểm tra chapter có load được với locator/cache còn hợp lệ hay không.
3. **Xóa cache bằng một lượt thử được kiểm soát**, rồi tắt mạng: tutorial local vẫn phải mở; chapter chưa cache phải hiển thị trạng thái không thể tải, không crash.
4. Sửa **chỉ prefab Enemy** theo cách tương thích với mã player cũ, dùng workflow **Update a Previous Build** và state đã lưu; kiểm tra bundle/content update thật sự được tạo.
5. Upload bundle `enemies_v2` tới staging trước; kiểm tra URL. Sau đó triển khai catalog/hash mới theo thứ tự an toàn; chạy **player bản cũ** để kiểm tra nhận catalog mới.
6. Đo lượng tải cập nhật khi map/audio vẫn giữ cache; kiểm tra Enemy xuất hiện với nội dung mới trong khi map/audio không bị tải lại ngoài ý muốn.
7. **Thử rollback ở staging**: khôi phục catalog/bundle release trước, dùng một bản cài có cache cũ và một bản đã nhận catalog mới để xem kết quả. Không thử rollback trực tiếp trên production khi chưa có kế hoạch.
8. Dùng Profiler/Build Layout ghi nhận số bundle, RAM, cache disk, thời gian tới lúc chapter sẵn sàng và lỗi mạng; trả staging về trạng thái cần thiết sau bài.

### Tự đối chiếu số liệu

| Điều kiện độc lập | Phép tính/kết quả kỳ vọng |
| --- | --- |
| Chưa cache chapter 1, cần cả ba bundle | `8 + 12 + 5 =` **25 MiB** payload cần tải, chưa kể giao thức/metadata. |
| Tải lần đầu xong; catalog và payload không đổi, cache còn hợp lệ | Có thể **0 MiB** tải dependency ở lượt sau. |
| Chỉ bundle Enemy đổi sang v2 (12 MiB), hai bundle còn lại có cache đúng | Khoảng **12 MiB** payload cần tải cho bản update này; không phải tự động chỉ tải những byte prefab khác nhau. |
| Cache cũ 25 MiB vẫn tồn tại và thêm bundle Enemy v2 12 MiB | Có thể tạm chứa **37 MiB** payload cache cũ + mới, chưa tính overhead/các bản khác. |
| Player mới chưa có bất kỳ bundle remote, dùng catalog v2 | Cần `8 + 12 + 5 =` **25 MiB** payload bản hiện hành, với giả định ba bundle tương đương kích thước đã cho. |
| Mất mạng khi chưa từng tải chapter | Không đủ nội dung để mở chapter; vẫn truy cập được bootstrap/tutorial local. |
| Thêm MonoBehaviour class mới vào prefab remote mà player cũ chưa chứa mã class | **Không tương thích** chỉ bằng content update thông thường; cần phát hành player hoặc thay đổi thiết kế. |

**Không cộng dồn các ca độc lập.** Giá trị 37 MiB chỉ là tình huống **cache giữ cả bản cũ lẫn bundle mới**, không phải “kích thước chapter sau cập nhật”. Số liệu giả định bundle không bị nhân bản shared dependency và không có bundle thứ tư phát sinh từ thay đổi cấu trúc build; phải đo output thực bằng Build Layout, catalog và Profiler.

### Câu hỏi tự kiểm tra

1. Vì sao màn hình bootstrap và thông báo lỗi mạng nên là local content?
2. `RemoteBuildPath` khác `RemoteLoadPath` như thế nào?
3. Vì sao một prefab đã có address vẫn có thể không tải được trên player build?
4. `CheckForCatalogUpdates` có tự download tất cả AssetBundle của chapter không?
5. Khi nào cần `GetDownloadSizeAsync` trước `DownloadDependenciesAsync`?
6. Vì sao download thành công rồi vẫn phải `ReleaseInstance` khi despawn?
7. Vì sao `Release(handle)` không tự xóa toàn bộ bundle cache?
8. Nếu content update thay một texture nhỏ trong bundle 12 MiB, vì sao có thể phải tải bundle mới 12 MiB?
9. Tại sao phải giữ `addressables_content_state.bin` của release đã phát hành?
10. Nếu người chơi đang chạy player cũ, vì sao không thể chỉ gửi một prefab yêu cầu script C# chưa tồn tại trong binary?
11. Tại sao cần upload bundle trước rồi mới công bố catalog/hash?
12. Khi rollback, vì sao phải giữ các bundle cũ và kiểm tra client đã cache catalog mới?

**Đáp án định hướng:** (1) Có thể khởi động offline. (2) Một là đường tạo file lúc build, một là URL player tải. (3) Sai label/bundle/catalog/URL/dependency hoặc chưa build/upload. (4) Không; chỉ kiểm tra thông tin catalog. (5) Muốn biết dung lượng và xin xác nhận tải; predownload không bắt buộc nhưng hữu ích. (6) Handle giữ reference runtime kể cả khi file bundle đã cache. (7) Cache đĩa có vòng đời riêng. (8) Cập nhật Addressables thường ở **mức bundle**, không bảo đảm binary delta. (9) Để build content update có quan hệ với player release gốc. (10) Mã C# không tự được bổ sung từ asset bundle. (11) Tránh catalog trỏ tới nội dung chưa tồn tại. (12) Client cũ/đã cập nhật có thể cần những phiên bản khác nhau.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Editor tải đúng, player build báo key không tồn tại | Asset chưa được đưa vào Addressables build, label/address khác hoặc catalog không tương thích. | Kiểm tra Groups, Build Layout, profile và cách chạy Play Mode/Build. |
| Player tìm tới đường dẫn trên máy build | `RemoteLoadPath` bị cấu hình thành thư mục local thay vì URL. | Kiểm tra URL thực được ghi vào catalog. |
| CDN trả 404 khi mở chapter | Upload thiếu bundle, sai build target hoặc catalog công bố trước. | Kiểm tra URL trực tiếp, log request và thứ tự triển khai. |
| `CheckForCatalogUpdates` không thấy bản mới | Không bật remote catalog, hash chưa công bố, cache CDN hoặc đang dùng environment khác. | Kiểm tra remote catalog/hash, URL và profile build. |
| Bản cập nhật bắt tải lại gần như toàn bộ chapter | Đổi bundle layout, shared dependency hoặc một bundle lớn bị đổi. | So Build Layout cũ/mới, các nhóm và bundle hash. |
| Player cũ thiếu script sau content update | Prefab mới tham chiếu component chưa có trong binary. | Không hotpatch code bằng bundle; phát hành app mới hoặc giữ schema tương thích. |
| Offline chơi tutorial cũng thất bại | Tutorial/asset thiết yếu lại phụ thuộc bundle remote. | Đưa dependency thiết yếu vào local và thử cài mới khi không có mạng. |
| Tải xong nhưng game treo lúc chuyển scene | Asset instantiate/load scene lỗi, shader/rig reference thiếu hoặc RAM quá tải. | Kiểm tra operation Status, Profiler và log trên thiết bị. |
| Tải lại mỗi lần mở game | Cache bị xóa, bundle identifier/hash thay đổi hoặc lưu trữ không giữ dữ liệu. | Kiểm tra cache, catalog, URL/bundle naming và chính sách clean. |
| RAM không giảm khi đóng màn | Vẫn còn instance/asset handle hoặc object khác tham chiếu asset. | Theo dõi `ReleaseInstance`/`Release`, scene và Memory Profiler. |
| Disk cache tăng qua nhiều bản | Giữ bundle cũ lẫn mới, không có chính sách cleanup. | Chỉ clean cache khi an toàn và có chiến lược offline/rollback. |
| Người dùng báo cập nhật mới bị crash | Dữ liệu mới không tương thích player/save, không chỉ lỗi mạng. | Kiểm tra schema, catalog theo phiên bản player, rollback và telemetry. |

## Kết luận

Quản lý nội dung trong Unity là bài toán **vòng đời và tương thích**, không chỉ là gọi một hàm tải asset. **Local content** bảo đảm đường khởi động/offline; **remote content** cho phép phân phối chapter và asset theo nhu cầu; **content update** dùng catalog/bundle và trạng thái release để thay nội dung tương thích mà không phải tải lại player. Addressables hỗ trợ xác định key/label, tải dependency, instantiate và theo dõi tham chiếu, nhưng đội phát triển phải tự thiết kế **thứ tự phát hành, cache, retry, fallback, cleanup, rollback và giới hạn phiên bản**. Khi kiểm thử trên player build thực tế, đo dung lượng tải, RAM, storage và đường đi lúc offline, hệ thống scene/prefab Unity mới đủ tin cậy để cập nhật nội dung cho người chơi sau phát hành.



