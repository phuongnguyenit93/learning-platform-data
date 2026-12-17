# Thiết kế nhóm tài nguyên theo vòng đời và cách phân phối trong Unity

Một trò chơi có thể cần menu khởi động, nhân vật, âm thanh, địa hình, nhiều màn chơi và nội dung tải thêm. Nếu mọi texture, prefab, audio và hiệu ứng được tải cùng lúc, game có thể khởi động chậm và giữ bộ nhớ của những màn không còn chơi. Ngược lại, nếu chia tài nguyên thành hàng trăm gói nhỏ và chỉ tải đúng lúc xuất hiện, người chơi có thể gặp giật hình, request mạng dày đặc hoặc lỗi thiếu asset khi mất kết nối.

Trong Unity, quản lý tài nguyên cần trả lời **hai câu hỏi độc lập**: **khi nào cần tải/giữ/giải phóng asset** (*vòng đời runtime*) và **asset được đóng gói, phân phối và cập nhật ở đâu** (*cách phân phối*). Addressables giúp tải theo địa chỉ hoặc nhãn và quản lý tham chiếu, nhưng tên Group không tự biến nó thành bộ quản lý vòng đời gameplay.

Bài thuộc chương **Tải và quản lý tài nguyên** của module **GAME_UNITY**: phát triển trò chơi bằng Unity, tổ chức scene, GameObject, prefab, lập trình C#/MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại asset theo **vòng đời**: bootstrap, dùng chung, theo màn, theo khu vực và theo yêu cầu.
2. Phân biệt **runtime resource owner** với **Addressables Group, label và AssetBundle**.
3. Chọn tài nguyên phân phối **local** trong bản cài hoặc **remote** từ CDN.
4. Hiểu ảnh hưởng của dependency, packing, catalog, bundle cache và reference count.
5. Tải và release đúng `AsyncOperationHandle`, prefab instance, AudioClip và scene Addressables.
6. Thiết kế prefetch và chuyển khu vực không gây tải nặng đúng frame gameplay.
7. Xử lý update remote, offline, asset dùng chung và lỗi rò bộ nhớ do quên release.
8. Kiểm chứng bằng Build Layout, Analyze, Unity Profiler và bản build trên thiết bị đích.

## 2. Hai trục tổ chức: vòng đời và phân phối

Một texture HUD dùng ở mọi màn có thể giữ xuyên scene. Texture Boss chỉ cần trong trận đấu. Cả hai có thể được phân phối local hoặc remote: **nơi lấy asset không quyết định asset được giữ trong RAM bao lâu**.

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Vòng đời runtime | Ai cần asset, khi nào bắt đầu và kết thúc sử dụng? | HUD xuyên level; boss chỉ trong trận |
| Đóng gói vật lý | Asset nào nằm chung bundle? | SharedMaterial tách khỏi hai level |
| Phân phối | Bundle nằm trong bản cài hay cần tải qua mạng? | Core local, seasonal skin remote |
| Cập nhật | Nội dung nào được sửa mà không cập nhật Player? | Texture skin remote |
| Cache và RAM | Đã download nhưng đã load/instantiate chưa? | Bundle cache trên đĩa, prefab chưa vào RAM |

~~~mermaid
flowchart TD
    A[Danh mục asset] --> B[Phân loại vòng đời]
    B --> C[Boot / Shared / Level / Zone / On-demand]
    C --> D[Phân tích asset dependencies]
    D --> E[Group + Label + Bundle Mode]
    E --> F{Local hay Remote?}
    F -- Local --> G[Build và phân phối cùng Player]
    F -- Remote --> H[Catalog / CDN / Disk Cache]
    G --> I[Runtime owner: Load / Hold / Release]
    H --> I
    I --> J[Đo RAM, download, thời gian tải và frame time]
~~~

**Điểm dễ nhầm:** một asset thuộc Addressables Group `Level01` **không tự được giải phóng khi unload Level01** nếu một manager sống xuyên scene vẫn giữ operation handle hoặc instance của nó. Group mô tả cách quản lý/build nội dung, còn **runtime owner** quyết định thời điểm giải phóng quyền sử dụng.

## 3. Kiểm kê asset và xác định owner

Trước khi tạo Group, lập bảng:

| Nội dung | Nơi sử dụng | Thời điểm cần | Có dùng chung? |
| --- | --- | --- | --- |
| Logo, màn hình tải, font tối thiểu | Khởi động, tải scene | Ngay khi mở app | Có |
| Player prefab, HUD atlas, SFX chung | Các level gameplay | Khi bắt đầu gameplay | Có |
| Terrain, props và nhạc Level01 | Level01 | Trước khi vào level | Ít |
| Terrain, props và nhạc Level02 | Level02 | Lúc chuyển level | Ít |
| Boss prefab, VFX, music | Vùng boss Level02 | Trước cửa boss | Ít |
| Skin và ảnh preview | Menu chọn ngoại hình | Khi người chơi chọn | Có thể remote |

Tối thiểu cần đánh giá kích thước tải, kích thước trên đĩa, **runtime memory**, tần suất sử dụng và chi phí mở/giải mã. Đừng lấy dung lượng texture nén trên đĩa để suy chính xác RAM: texture format, mipmap, mesh, audio decode và nền tảng làm kích thước runtime thay đổi.

### Đặt quyền sở hữu theo phạm vi dùng

- `BootstrapOwner`: giữ loading UI và tài nguyên tối thiểu cho đến lúc thoát ứng dụng hoặc bỏ hẳn luồng bootstrap.
- `GameplaySessionOwner`: giữ Player/HUD/SFX xuyên những lần chuyển level gameplay.
- `LevelOwner`: giữ asset riêng của level; giải phóng sau khi không còn instance/scene nào dùng.
- `ZoneOwner`: prefetch và giữ tài nguyên khu vực khi người chơi tiến gần, release sau khi rời và hết nhu cầu.
- `PreviewOwner`: giữ skin/preview trong thời gian menu đang mở.
- `TemporaryEffectOwner` hoặc pool: giữ VFX/sound theo lượt sử dụng/tuổi thọ pool.

Một asset có thể được nhiều owner dùng đồng thời. Mỗi owner phải giữ và trả **reference/handle thuộc về mình**; đừng để LevelOwner release thay AssetReference do hệ UI khác đang sở hữu.

## 4. Thiết kế nhóm theo vòng đời

Với trò chơi có Main Menu, Level01, Level02 và BossZone:

| Nhóm logic | Nội dung | Preload | Release |
| --- | --- | --- | --- |
| `Bootstrap` | Loading screen, lỗi mạng, font cần thiết | Mở game | Khi chấm dứt vòng đời bootstrap |
| `SharedGameplay` | Player, HUD, SFX chung, material phổ biến | Vào gameplay lần đầu | Khi rời hẳn gameplay |
| `Level01` | Scene/props/texture riêng | Chuẩn bị Level01 | Sau unload và hết instance |
| `Level02` | Scene/props/texture riêng | Chuyển Level02 | Sau khi rời Level02 |
| `BossZone` | Boss, music, VFX riêng | Trước cửa boss | Khi trận hoàn tất, hết instance |
| `CosmeticOnDemand` | Skin, thumbnail | Khi chọn/xem preview | Khi đóng hoặc đổi preview |
| `LiveContent` | Nội dung sự kiện | Khi người chơi yêu cầu | Theo owner và chính sách cache |

Đây là **những nhóm logic runtime**, **không bắt buộc** mỗi dòng trở thành một Addressables Group hay một AssetBundle. Một nhóm quá lớn có thể giữ cùng nhau nhiều asset có tuổi thọ rất khác nhau; ngược lại quá nhiều bundle nhỏ có thể làm tăng số request và overhead.

**Ranh giới tốt:** những tài nguyên **thường được tải cùng lúc, dùng cùng thời đoạn, release cùng thời điểm** có thể đóng gói gần nhau, miễn dependency và kích thước hỗ trợ quyết định đó.

## 5. Addressables: Address, Label, Group và Bundle

| Khái niệm | Công dụng |
| --- | --- |
| **Address** | Khóa dùng để định vị asset, ví dụ `player/hero` |
| **Label** | Nhãn chọn một tập asset/location khi download hoặc load, ví dụ `Level02Preload` |
| **Group** | Tập entry cùng các thiết lập build/load path, packing, schema |
| **AssetBundle** | File nội dung được build, chứa asset/dependency theo cấu hình |
| **Catalog** | Ánh xạ key và location sang dữ liệu cần tải của phiên bản nội dung |

**Một Group có thể cho ra nhiều bundle; một label có thể bao trùm nhiều Group; một asset có thể có nhiều label.** Vì vậy, không được suy “Group = bundle = lifetime”.

### Bundle Mode

Những chế độ packing quen thuộc của Addressables Packed Assets gồm:

- **Pack Together:** đóng gói các entry của Group chung theo cấu hình, phù hợp tập asset thường tải cùng nhau.
- **Pack Separately:** tạo bundle riêng theo asset/entry, hữu ích khi những asset lớn có tuổi thọ khác nhau, nhưng tăng số file.
- **Pack Together By Label:** đóng gói theo tổ hợp nhãn, phù hợp một số tập cần tải cùng nhau; phải xem layout thật khi entry có nhiều label.

Không chọn Pack Together chỉ vì “ít file hơn”, hoặc Pack Separately cho mọi texture vì “dễ release”. Chi phí còn gồm bundle metadata, request, dependency và tần suất thay đổi nội dung remote.

**Label là công cụ chọn tài nguyên, không phải owner.** Gắn `BossZone` lên năm prefab không làm chúng tự load khi vào vùng hoặc release khi ra khỏi vùng. Gameplay owner phải thực thi quy trình đó.

## 6. Quyết định local, remote và các cách quản lý khác

| Cơ chế | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Scene/prefab tham chiếu trực tiếp | Dễ bắt đầu, có sẵn trong Player | Khó cập nhật nội dung tách biệt sau phát hành |
| **Addressables local** | API load/handle thống nhất, không cần tải mạng | Asset trong bản cài thường cần update Player khi thay |
| **Addressables remote** | Tải khi cần, hỗ trợ nội dung cập nhật qua CDN | Phụ thuộc mạng, catalog, cache, version và hosting |
| `Resources` | `Resources.Load` dễ dùng | Dễ khó kiểm soát quy mô/đóng gói và vòng đời nếu lạm dụng |
| `StreamingAssets` | Phân phối file thô có sẵn | Truy cập khác nhau theo nền tảng; không tự quản lý dependency/handle |
| AssetBundle cấp thấp | Tùy biến sâu | Tự quản catalog, dependency, version và release phức tạp |

### Nội dung nên local

- UI bootstrap để mở game và thông báo lỗi mạng.
- Những nội dung bắt buộc để chơi **offline** nếu game cam kết hỗ trợ offline.
- Gameplay/UI cần thiết cho việc tải nội dung từ xa và cơ chế phục hồi.
- Core content thay đổi đồng bộ với mã Player.

### Nội dung cân nhắc remote

- Skin/sự kiện, DLC hoặc voice-over tùy chọn.
- Nội dung lớn chỉ xuất hiện ở một số khu vực.
- Asset được cập nhật độc lập, khi team có quy trình build/catalog/CDN phù hợp.

Đừng để **màn hình báo lỗi mạng** phụ thuộc hoàn toàn vào remote asset: khi CDN không truy cập được, game vẫn cần có cách hiển thị lỗi và thử lại.

## 7. Cấu hình Addressables Groups và Profiles

Quy trình cơ bản:

1. Cài package **Addressables** bằng Package Manager; tạo Settings của package.
2. Đánh dấu các prefab/scene/audio cần tải theo địa chỉ là Addressable, đặt address ổn định.
3. Tạo Groups với mục đích rõ: ví dụ `LocalBootstrap`, `LocalSharedGameplay`, `RemoteCosmetics`.
4. Tạo label tương ứng với **nhu cầu prefetch** như `Level02Preload`, không bắt buộc label trùng tên Group.
5. Với nhóm local, cấu hình đường build/load local; với nhóm remote, dùng **RemoteBuildPath** và **RemoteLoadPath** thông qua Addressables Profiles.
6. Cấu hình catalog và nơi host remote bundle đúng quy trình, build content.
7. Kiểm tra Build Layout và chạy thử **packed content/Player build**, không chỉ Play Mode dùng Asset Database.
8. Kiểm tra các URL của staging/production và xác minh khả năng tải khi mạng chậm.

**Profiles** giúp đổi đường dẫn theo môi trường development/staging/production, nhưng tên profile không đảm bảo đường dẫn thật đúng; phải kiểm tra bản build.

### Nội dung cập nhật sau phát hành

Remote bundle không phải “muốn thay gì cũng được”:

- Player đã phát hành dùng catalog và dependency tương ứng; thay asset phải theo đúng **Addressables content update workflow**.
- Các nhóm có chính sách **content update restriction**; giữ thông tin trạng thái build cần cho việc tạo bản cập nhật của một Player đã phát hành.
- Thay đổi script, component type hoặc dữ liệu serialized không tương thích có thể cần bản cập nhật **Player**, không thể xử lý chỉ bằng bundle remote.
- Đừng xóa ngay bundle cũ khỏi CDN nếu còn bản Player/catalog cũ tham chiếu chúng.
- Có chiến lược version, rollback và thử trên **bản Player thực đã phát hành**.

Các asset bundle phải được build cho **đúng nền tảng**; không lấy bundle của Windows để giả định Android/iOS có thể dùng giống hệt.

## 8. Dependency dùng chung và trùng lặp Bundle

Giả sử cả PlayerPrefab và EnemyPrefab cùng tham chiếu `MetalMaterial` và `MetalAtlas`:

~~~text
PlayerPrefab ──┐
               ├── MetalMaterial ─── MetalAtlas
EnemyPrefab  ──┘
~~~

Nếu hai prefab được đóng ở hai bundle riêng và dependency chưa được tổ chức hợp lý, layout có thể nhúng cùng dependency vào nhiều bundle. Điều này có thể làm tăng dung lượng tải và RAM.

Một hướng xử lý là đưa asset shared đủ quan trọng thành **Addressable entry riêng trong Group shared** để những bundle khác tham chiếu qua dependency bundle. Nhưng không đưa mọi asset nhỏ vào `GlobalShared` một cách máy móc: bundle shared rất lớn có thể bị giữ trong bộ nhớ lâu hơn cần thiết.

### Quy trình kiểm tra

1. Xem asset nào được nhiều prefab/bundle sử dụng.
2. Kiểm tra Build Layout Report và công cụ **Addressables Analyze** (ví dụ quy tắc kiểm tra duplicate bundle dependencies khi phiên bản có hỗ trợ).
3. Chỉ tách dependency shared khi kích thước, tần suất dùng và khả năng release cho thấy có lợi.
4. Build lại và so sánh download bytes, số bundle, peak memory và thời gian load.
5. Kiểm tra không còn reference từ một asset “shared core” vào một prefab level-specific, tạo dependency ngược bất ngờ.

**Phép thử không chỉ là giảm dung lượng file.** Nếu giải pháp mới phải giữ bundle shared khổng lồ để dùng một icon nhỏ, có thể tăng RAM hoặc thời gian load dù giảm trùng lặp.

## 9. Ownership và AsyncOperationHandle

Addressables có API load bất đồng bộ, và các handle cần được **release theo owner**:

- `Addressables.LoadAssetAsync<T>(key)` trả một `AsyncOperationHandle<T>`. Owner release handle bằng `Addressables.Release(handle)`.
- Nhiều owner có thể load cùng một asset; tầng Addressables quản lý reference count, nhưng **mỗi lượt nhận handle vẫn phải release đúng một lần**.
- `Addressables.InstantiateAsync` tạo instance được Addressables theo dõi; giải phóng instance bằng `Addressables.ReleaseInstance` tương ứng.
- Nếu `LoadAssetAsync<GameObject>` rồi dùng `UnityEngine.Object.Instantiate`, Addressables không tự quản lý lifetime của instance được tạo bằng cách đó. Phải destroy instance trước khi thả reference prefab mà chúng đang dùng.
- Release không đảm bảo RAM giảm ngay tại frame đó: còn các reference khác, dependency, bundle và quá trình unload của engine.
- Release handle tải asset **không phải** hủy ngay request mạng đang chạy.

~~~mermaid
flowchart LR
    O[Scene / Zone owner] --> H[Load: Handle]
    H --> A[Asset và dependencies]
    A --> U[Renderer / AudioSource / Instance]
    U --> X[Ngừng sử dụng]
    X --> R[Destroy instance / Release handle]
    R --> M[Giảm reference count]
~~~

### Ví dụ: giữ AudioClip trong vòng đời một Zone

Một Zone root được tạo lúc vào khu vực và **Destroy khi rời khu vực**. Script dưới đây tải nhạc Addressables và giữ reference cho đến lúc Destroy root:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

[RequireComponent(typeof(AudioSource))]
public sealed class ZoneMusicOwner : MonoBehaviour
{
    [SerializeField] private string clipAddress = "audio/forest";

    private AudioSource source;
    private AsyncOperationHandle<AudioClip> clipHandle;
    private bool ownsHandle;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
    }

    private IEnumerator Start()
    {
        if (string.IsNullOrWhiteSpace(clipAddress))
            yield break;

        clipHandle = Addressables.LoadAssetAsync<AudioClip>(clipAddress);
        ownsHandle = true;
        yield return clipHandle;

        if (clipHandle.Status == AsyncOperationStatus.Succeeded &&
            source != null)
        {
            source.clip = clipHandle.Result;
            source.Play();
        }
        else
        {
            Debug.LogError($"Không tải được: {clipAddress}", this);
        }
    }

    private void OnDestroy()
    {
        if (source != null)
        {
            source.Stop();
            source.clip = null;
        }

        if (ownsHandle && clipHandle.IsValid())
        {
            Addressables.Release(clipHandle);
            ownsHandle = false;
        }
    }
}
~~~

**Lưu ý:** script gắn trên zone root **sống đến lúc Destroy**, không thiết kế release khi `SetActive(false)`. Nếu chỉ disable zone, clip có thể vẫn được giữ; nếu cần release khi disable, phải có cleanup và reload khi enable, nhất là trường hợp operation chưa xong.

Khi một object bị destroy giữa lúc load, coroutine trên object đó có thể không tiếp tục; `OnDestroy` trong mẫu giúp release handle mà component đã sở hữu. Với hệ tải nhiều thứ song song, nên dùng **manager ổn định** sống qua operation, generation token hoặc cơ chế hủy phù hợp để không spawn asset từ kết quả của lượt đã kết thúc.

### Phân biệt instantiate thủ công và Addressables instance

~~~csharp
// Đoạn minh họa trong một coroutine của manager có lifetime rõ.
AsyncOperationHandle<GameObject> spawnOp =
    Addressables.InstantiateAsync(address, parent);

yield return spawnOp;

if (spawnOp.Status == AsyncOperationStatus.Succeeded)
{
    GameObject spawned = spawnOp.Result;
    // Giữ spawnOp trong owner trong suốt đời sống của spawned.
    // Khi thực sự despawn:
    Addressables.ReleaseInstance(spawnOp);
}
else if (spawnOp.IsValid())
{
    Addressables.Release(spawnOp);
}
~~~

Đây là **mảnh mã minh họa**, không phải một component đầy đủ: trong gameplay thật, **không release ngay sau khi instantiate** nếu đối tượng còn cần hoạt động. Lưu handle, rồi gọi ReleaseInstance khi instance thật sự bị hủy. Nếu dùng pool, để pool giữ handle qua các lượt tái sử dụng và dọn khi pool đóng; **trả vào pool** không đồng nghĩa release tài nguyên.

## 10. Prefetch và cache khác load vào RAM

Trong loading screen, có thể chuẩn bị các bundle cho Level02 qua nhãn `Level02Preload`. Addressables có `GetDownloadSizeAsync` và `DownloadDependenciesAsync`.

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class LevelContentDownloader : MonoBehaviour
{
    [SerializeField] private string levelLabel = "Level02Preload";

    public IEnumerator DownloadLevel()
    {
        var sizeOp = Addressables.GetDownloadSizeAsync(levelLabel);
        yield return sizeOp;

        if (sizeOp.Status == AsyncOperationStatus.Succeeded)
        {
            Debug.Log($"Cần tải {sizeOp.Result} bytes.", this);
        }
        Addressables.Release(sizeOp);

        var downloadOp =
            Addressables.DownloadDependenciesAsync(levelLabel);
        yield return downloadOp;

        bool ok = downloadOp.Status == AsyncOperationStatus.Succeeded;
        Addressables.Release(downloadOp);

        if (!ok)
        {
            Debug.LogError($"Không tải được {levelLabel}", this);
            yield break;
        }

        Debug.Log("Dependencies đã có theo chính sách cache.", this);
        // Zone/Scene owner vẫn cần LoadAssetAsync hoặc LoadSceneAsync.
    }
}
~~~

**Tách ba loại chi phí:**

| Giai đoạn | Chi phí | Cần đo |
| --- | --- | --- |
| Download remote | Network, byte và độ trễ | GetDownloadSizeAsync, log, network |
| Disk/cache | Bundle giữ trên thiết bị | Dung lượng cache, chính sách dọn |
| Asset runtime | Texture/mesh/audio/instance trong RAM | Memory Profiler, references, load time |

`DownloadDependenciesAsync` có thể đưa bundle vào cache; nó **không tự instantiate prefab**. Đã cache cũng không đồng nghĩa asset đã được giải mã trong RAM hoặc đã hết chi phí mở bundle. Ngược lại, `Addressables.Release(downloadOp)` là release handle của operation download, **không mặc định xóa disk cache**.

Ví dụ giả định coroutine được một **owner ổn định giữ tới khi xong**. Với màn loading có thể đóng giữa lúc tải, phải giữ/release handle kể cả khi coroutine bị dừng; không coi `StopCoroutine` là lệnh hủy download.

### Quy tắc trải nghiệm khi tải remote

- Nếu thiếu gói **bắt buộc**, không vào gameplay phụ thuộc vào nó trước khi tải thành công.
- Hiển thị tiến độ/dung lượng và thông báo khi mất mạng; cho người chơi thử lại hoặc quay về menu.
- Nếu nội dung tùy chọn lỗi, cho phép người chơi bỏ qua hoặc dùng fallback local.
- Không tải cả bộ skin chỉ vì người chơi mở game; tải thumbnail hoặc skin được chọn khi cần.
- Khi vào khu boss, prefetch trước cửa và giữ tài nguyên đúng phạm vi trận đấu.

## 11. Phân phối remote và kiểm soát phiên bản

Một kế hoạch thực tế cần trả lời:

1. **Catalog nào** tương thích với Player đang chạy? Ai chịu trách nhiệm kiểm thử?
2. Host remote ở **đường dẫn nào** cho staging/production?
3. Khi phát hành update, **bundle cũ có được giữ lại** cho người dùng chưa cập nhật hay không?
4. Player mất mạng hoặc hết dung lượng thì thấy **UI nào**?
5. Bundle có đúng **platform** và format asset không?
6. Chính sách preload/confirmation có phù hợp mạng di động không?
7. Khi asset đổi nhưng script/component cũng đổi, có cần **cập nhật Player** hay không?
8. Nếu update lỗi, có thể **rollback** catalog/nội dung tương thích không?

Không dựa vào một lần chạy thành công trong Unity Editor để kết luận remote delivery đúng: Editor Play Mode dùng Asset Database có thể bỏ qua các vấn đề bundle, URL và catalog của bản Player.

## 12. Scene, object pool và vòng đời dài hơn dự tính

### Scene Asset

Với scene được quản lý qua Addressables, dùng `Addressables.LoadSceneAsync` và `Addressables.UnloadSceneAsync` đúng handle/scene instance. Với scene tải bằng `SceneManager.LoadSceneAsync`, ownership khác; **unload scene không phải lệnh release mọi handle Addressables** mà manager persistent còn giữ.

### Object pool

Pooling thường **cố ý tăng thời gian sống** của asset để giảm giật khi instantiate nhiều lần. Hãy xác định pool theo level hay toàn game:

- Pool projectile chung có thể được giữ xuyên nhiều level, nếu dùng nhiều.
- Pool boss VFX có thể xóa sau trận, nếu không còn cần.
- Instance trong pool dù inactive vẫn có thể sử dụng mesh/material/prefab dependencies; đừng release prefab handle khi pool còn instance.
- Nếu pool dùng `Addressables.InstantiateAsync`, phải release các instance đúng API khi pool đóng.
- Nếu pool dùng `Object.Instantiate` từ prefab đã load, giữ prefab handle đến khi destroy toàn bộ instance liên quan.

### Lỗi rò memory khi đổi scene nhiều lần

~~~text
Menu → Level01 → Level02 → Menu → Level01

Level01 lần 1: Load asset, giữ handle
Rời Level01: quên Release
Level01 lần 2: Load asset, giữ thêm handle
Kết quả: reference còn tích lũy qua các lượt
~~~

Khi thấy RAM tăng dần, theo dõi **owner + handle + instance** trước khi thêm `Resources.UnloadUnusedAssets`. API unload unused không thay thế việc release ownership và có thể tạo spike nếu gọi liên tục khi chuyển khu vực.

## 13. Chẩn đoán và đo hiệu năng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra trước |
| --- | --- | --- |
| Mở menu đã tải hết asset boss | Bootstrap/shared bundle chứa nội dung hiếm dùng | Group/Bundle layout và dependencies |
| Level02 phải download lại nhiều tài nguyên chung | Duplicate dependency hoặc cấu hình cache chưa hợp lý | Addressables Analyze/Build Layout |
| Sửa một skin phải tải bundle rất lớn | Packing remote quá gộp | Chia theo tần suất cập nhật |
| Quá nhiều request nhỏ | Pack Separately quá mức | Số bundle/requests và thời gian load |
| RAM tăng sau mỗi lần đổi level | Chưa release handle, pool hoặc persistent owner | Reference lifetime và Memory Profiler |
| Download xong vào level vẫn giật | Chỉ cache bundle, chưa load/khởi tạo asset | CPU/asset load/instantiate khi vào level |
| Editor chạy nhưng Player thiếu asset | Build content hoặc catalog/key/path sai | Packed Play Mode và Player build |
| Nội dung remote lỗi chỉ trên mobile | Bundle không đúng platform, URL/cache khác | Build và thiết bị đích |
| Game offline không hiện được thông báo lỗi | Loading/error UI cũng đặt remote | Bootstrap local và fallback |
| Player cũ mất asset sau update | Xóa bundle cũ quá sớm | Catalog/version/rollback |

### Quy trình đo có thể lặp lại

1. Chốt một danh sách scene, số lượng asset và cấu hình thiết bị.
2. Build Addressables content, xem **Build Layout Report** và kiểm tra dependency trùng.
3. Đo thời gian khởi động, tải Level01/02, prefetch boss và mở preview skin.
4. Đo peak RAM, CPU spikes, GC và số bundle/asset còn sống trong Unity Profiler và Memory Profiler.
5. Thay **một quyết định** (packing, shared dependencies, label hoặc prefetch), build lại và so sánh.
6. Lặp với mạng chậm, offline và thiết bị đích; ghi kích thước tải/cached disk riêng với runtime memory.
7. Thử cập nhật nội dung bằng **Player tương thích đã build trước đó**, không chỉ Editor.

## 14. Bài thực hành: hai level, boss và skin remote

**Bối cảnh:** game Unity có Main Menu, Level01, Level02, một BossZone trong Level02 và menu skin. Nội dung cốt lõi phải có phương án chạy offline; skin mới có thể tải từ remote.

### Dữ kiện giả định

| Loại nội dung | Dung lượng trên đĩa giả định | Nơi dùng |
| --- | ---: | --- |
| Bootstrap UI/font/loading | 8 MB | Khởi động |
| Player/HUD/SFX dùng chung | 24 MB | Cả hai level |
| Môi trường Level01 | 80 MB | Level01 |
| Môi trường Level02 | 120 MB | Level02 |
| Boss arena/VFX/music | 65 MB | Trước và trong trận boss |
| Năm skin tùy chọn | 12 MB mỗi skin | Menu skin và game khi trang bị |
| Texture shared của hai level | 16 MB | Có nguy cơ duplicate dependencies |

Các số là **giả định để lập kế hoạch**; không phải kích thước RAM, bundle thật hay dung lượng download sau nén.

### Yêu cầu

- Màn menu/loading/error **không phụ thuộc remote**.
- SharedGameplay được giữ khi chuyển Level01 → Level02, nhưng tài nguyên riêng Level01 được giải phóng.
- BossZone được chuẩn bị **trước** khi người chơi qua cửa boss.
- Skin tải khi cần, không tự tải tất cả khi khởi động.
- Mỗi nhóm logic có owner, thời điểm load/prefetch và release.
- Có quy trình kiểm tra duplicate dependency và bản Player tương thích sau content update.
- Sau hai lần vòng Menu → Level01 → Level02 → Menu, không có asset handle bị quên release.

### Các bước thực hiện

1. Lập asset inventory và xác định những material/texture dùng chung.
2. Tạo sơ đồ owner Bootstrap, SharedGameplay, Level01, Level02, BossZone và CosmeticOnDemand.
3. Quyết định local/remote theo yêu cầu offline, dung lượng và tần suất cập nhật; ghi rõ lý do.
4. Cấu hình Addressables Group, label, bundle mode, local/remote profile; build content.
5. Thử `GetDownloadSizeAsync` và `DownloadDependenciesAsync` trong loading screen Level02, sau đó load/instantiate asset khi owner bắt đầu dùng.
6. Gắn `ZoneMusicOwner` trong zone demo. Rời zone bằng cách Destroy root, quan sát AudioSource dừng và handle release.
7. Tạo một prefab hiệu ứng trong pool; xác định pool sống tới lúc nào và khi đóng sẽ release instance/asset handle bằng cách nào.
8. Dùng Addressables Analyze/Build Layout xác định có duplicate dependency đáng kể hay không, điều chỉnh và đo lại.
9. Thử cập nhật một skin trên môi trường staging bằng workflow content update phù hợp; kiểm chứng catalog và giữ bundle cũ.
10. Chạy bản build trên thiết bị đích với mạng tốt, mạng chậm và offline; ghi frame time, peak memory, dung lượng tải và trạng thái thất bại.

### Tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Mở game offline | Menu/loading/error UI local hoạt động |
| Vào Level01 | Chỉ tải content cần thiết, SharedGameplay có owner |
| Rời Level01 | Content riêng được release khi hết usage |
| Vào Level02 | SharedGameplay không bị tải/nhả vô cớ |
| Trước cửa boss | Có prefetch, tránh spike khi bắt đầu trận |
| Kết thúc BossZone | Không giữ music/VFX nếu không còn owner |
| Mở rồi đóng skin preview | Handle/instance preview được release |
| Remote update một skin | Không bắt tải lại toàn bộ core gameplay |
| Shared texture hai level | Không duplicate đáng kể theo Build Layout |
| Chuyển level nhiều lượt | Memory không tăng do leak reference |
| Bản build trên thiết bị đích | Catalog/path/bundle đúng, xử lý được mạng lỗi |

## 15. Câu hỏi ôn tập

1. Vì sao nhóm asset theo vòng đời không nhất thiết tương ứng một Addressables Group?
2. Group, Label, AssetBundle và Catalog khác nhau thế nào?
3. Khi nào nên chọn Pack Together so với Pack Separately?
4. Vì sao một Material dùng chung trong nhiều prefab có thể gây duplicate dependency?
5. Asset local và remote khác nhau về offline, build và cập nhật ra sao?
6. `DownloadDependenciesAsync` có tự đưa prefab vào RAM hoặc instantiate không?
7. Vì sao bundle đã có trong cache vẫn có thể cần thời gian load/giải mã?
8. Ai phải release handle từ `LoadAssetAsync`? Khi nào dùng `ReleaseInstance`?
9. Vì sao không được release asset prefab khi pool còn giữ các instance?
10. Nếu phiên bản Player cũ vẫn dùng catalog cũ, điều gì xảy ra khi xóa bundle cũ khỏi CDN?
11. Khi nào nên đặt một asset vào Group Shared, khi nào nên giữ riêng một level?
12. Tại sao `Resources.UnloadUnusedAssets` không thay thế việc quản lý reference đúng?
13. Những số liệu nào cần đo để xác nhận tổ chức asset thực sự cải thiện trải nghiệm?

**Kết luận:** Thiết kế quản lý tài nguyên tốt bắt đầu bằng **xác định vòng đời và owner**, rồi mới chọn Group, label, bundle mode và local/remote delivery. Đóng gói cần xét dependency và tần suất cập nhật; runtime cần giữ/release handle, scene và instance đúng lúc; remote cần version/catalog/cache và fallback. Hãy xác minh bằng Build Layout, Profiler và bản build trên thiết bị đích, không chỉ bằng tên Group trong Editor.

