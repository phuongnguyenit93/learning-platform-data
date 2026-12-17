# Xử lý lỗi tải catalog bằng màn có sẵn và chỉ cho mở màn mới sau khi đủ dữ liệu

## 1. Tình huống: menu vẫn phải hoạt động khi nội dung mới chưa tải được

Game **MiniRunner Arena** được phát triển với Unity 6. Bản Player có sẵn scene **Boot** và **MainMenu**; menu sử dụng Canvas, TextMeshPro, sprite, font, audio ngắn và màn thông báo lỗi đã được đóng gói trực tiếp cùng Player. Scene chơi mới **Arena_02** và các prefab Enemy, bộ quy tắc màn, skin HUD, hiệu ứng, âm thanh được phân phối qua **Addressables remote content**.

Một đợt cập nhật xuất bản catalog mới lên CDN. G01 mở game ở máy tính có mạng, trong khi G02 mở trên điện thoại với Wi-Fi bị chập chờn. Trên thiết bị G02, yêu cầu tải `catalog.hash` trả timeout hoặc `catalog.json` không tải được. Nếu Boot code gọi `SceneManager.LoadScene("Arena_02")` ngay khi người chơi bấm **Chơi**, game có thể rơi vào màn đen, đứng ở màn loading hoặc dùng dữ liệu không khớp phiên bản.

**Yêu cầu của bài:** khi catalog không kiểm tra/cập nhật được, **giữ nguyên màn đã có trong Player**, hiện lỗi và nút **Thử lại/Quay về Menu**. Chỉ cho nút **Vào Arena** hoạt động **sau khi** xác minh catalog, manifest, địa chỉ asset cần thiết, tải dependency thành công và preload dữ liệu bắt buộc. Nếu người chơi hủy lúc một yêu cầu chưa xong, phản hồi thành công đến muộn **không tự chuyển scene**.

Bài thuộc chương **Cập nhật Addressables** của module **GAME_UNITY** — phát triển và phát hành game với scene, GameObject/prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm không phải mọi API Addressables nói chung mà là **thiết kế đường thất bại an toàn cho cập nhật catalog và điều kiện mở màn chơi**.

### Sau bài học, bạn sẽ

1. Phân biệt **catalog**, **catalog hash**, **AssetBundle**, **manifest dữ liệu** và **Addressable scene**.
2. Cấu hình **cập nhật catalog thủ công** để code kiểm soát thông báo lỗi thay vì phụ thuộc implicit update khi khởi tạo.
3. Giữ **Menu/Error/Retry UI local** có thể vẽ mà không cần remote catalog.
4. Dùng `InitializeAsync` → `CheckForCatalogUpdates` → `UpdateCatalogs` → xác minh keys → `GetDownloadSizeAsync` → `DownloadDependenciesAsync` → preload dữ liệu → bật nút mở scene.
5. Xử lý timeout/404/403/CRC/cached-content mismatch, thử lại có giới hạn và phản hồi đến muộn.
6. Quản lý vòng đời `AsyncOperationHandle` đúng, không dùng `WaitForCompletion` để khóa main thread.
7. Đánh giá Player trên Android/Web/Windows, kiểm tra CDN, cache, dung lượng tải và release version.

**Phiên bản áp dụng:** Unity 6 và **Addressables 2.9.x** (các API được đối chiếu với tài liệu 2.9.1). Unity 6/Addressables khác phiên bản có thể thay cấu hình/package; hãy khóa phiên bản trong `Packages` và đọc API tương ứng. Tên địa chỉ, sơ đồ tải và con số trong lab là **giả định** để học, không phải giá trị mặc định Unity.

## 2. Năm tầng khác nhau trên đường vào Arena

```text
    Player binary trên thiết bị
    ┌─────────────────────────────────────────────────────────┐
    │ Boot + MainMenu + Local Error Panel                      │
    │ Font/UI/Retry button/Loading art: KHÔNG cần remote       │
    └─────────────────────────┬───────────────────────────────┘
                              │ user bấm Chuẩn bị Arena
                              ▼
               [Addressables InitializeAsync]
                              │
                 [CheckForCatalogUpdates]
                              │ nếu có phiên bản mới
                              ▼
                   [UpdateCatalogs]
                              │
               [Load arena_launch_manifest]
                              │ schema/keys phù hợp
                              ▼
                [Resolve ALL required keys]
                              │
              [GetDownloadSizeAsync + consent]
                              │
               [DownloadDependenciesAsync]
                              │ 
               [Load rules + critical prefab]
                              │
                      READY TO OPEN
                              │ người chơi bấm Vào Arena
                              ▼
                 [LoadSceneAsync Additive]
                              │
           success: show Arena / failure: keep Menu
```

| Tầng | Ví dụ | Chứng minh điều gì? | **Không** chứng minh điều gì? |
| --- | --- | --- | --- |
| **Local scene/UI** | `MainMenu.unity`, panel Retry | Có màn an toàn để người chơi tiếp tục thao tác | Catalog remote còn hoạt động |
| **Catalog/hash** | `catalog_*.json` và `catalog_*.hash` hoặc dạng catalog tương ứng | Biết địa chỉ/locator tới bundles/assets và phiên cập nhật | Bytes của bundles đã tải đủ |
| **Manifest** | `arena_launch_manifest` | Quy định scene, keys, schema nội dung của lần phát hành | Mọi key còn tồn tại hoặc bundle hợp lệ |
| **AssetBundle dependencies** | `arena_02.bundle`, `ui.bundle` | Nội dung đã được download/cache và dependency request thành công | Runtime object/scene luôn instantiate/load thành công |
| **Scene và data preload** | `arena_scene`, `arena_rules`, `player_spawn_prefab` | Có thể mở scene, rules/prefab cần thiết đã load/kiểm tra | Logic gameplay, save, mạng sau vào màn không thể lỗi |

**Quan trọng:** `CheckForCatalogUpdates` báo danh sách catalog cần cập nhật, **không tự tải mọi AssetBundle**. `UpdateCatalogs` làm mới resource locators, không tương đương `DownloadDependenciesAsync`. `GetDownloadSizeAsync` trả **ước tính byte cần download**, không phải tín hiệu “mọi asset đã khởi tạo và chạy được”. Cần nhiều gate liên tiếp; không có một boolean SDK duy nhất tên “all data ready”.

### 2.1. Vì sao phải chứa màn lỗi trong Player?

Nếu Error Panel/Retry button cũng là asset remote, lần CDN bị lỗi đầu tiên có thể khiến game **không thể hiển thị hướng dẫn khôi phục**. Vì vậy ở bước Boot, menu/error:

- nằm trong scene Built-in Player Build Settings hoặc một local group đã được đóng gói **chắc chắn cùng Player**;
- có **font, sprite, layout, button** local, không phụ thuộc skin Addressables;
- dùng text ngắn có sẵn cho trạng thái `Checking`, `Downloading`, `Failed`, `Retrying`, `Ready`;
- có nút **Quay về Menu**, **Thử lại**, có thể có **Mở cài đặt mạng** (theo platform);
- không vô hiệu hóa toàn bộ input chỉ vì Addressables đang chờ network;
- cho xem nội dung offline được thiết kế riêng nếu đã xác minh có đủ local data, **không tự gọi Arena remote**.

**Lưu ý mô hình:** `LoadSceneMode.Additive` giúp giữ Menu còn sống khi tải Arena; sử dụng `Single` có thể unload menu và làm mất đường quay về nếu load thất bại. Nếu cần tối ưu RAM sau thành công, có thể unload menu khi đã chuyển và có quy trình dựng lại menu khi thoát, nhưng workshop ưu tiên **an toàn, dễ quan sát**.

## 3. Cấu hình Addressables trước khi viết mã

### 3.1. Player và nội dung remote

Trong Unity Editor:

1. Cài **Addressables** trong Package Manager; tạo Addressables Settings và các groups.
2. Vào **Window → Asset Management → Addressables → Settings**, bật **Build Remote Catalog**. Kích hoạt **Only update catalogs manually** (tên setting có thể được hiển thị dưới dạng `Disable Catalog Update on Startup` trong API).
3. Trong Addressables Profiles, đặt `RemoteBuildPath` tới thư mục output cần upload và `RemoteLoadPath` tới URL staging/CDN. Bảo đảm chọn **Build Target tương thích** (PC, Android, Web có AssetBundles/platform khác nhau).
4. Đưa `arena_launch_manifest`, `arena_scene`, `arena_rules`, `player_spawn_prefab` và các key bắt buộc vào Addressables groups. Lưu địa chỉ ổn định, tránh đổi address không có migration.
5. Trong Player Build Profiles/Scenes, **Boot + MainMenu là local**, được build cùng Player. Không bắt buộc đưa `Arena_02` remote vào built-in scene list.
6. Chạy Addressables **full content build** cho bản Player ban đầu; lưu `addressables_content_state.bin` của bản đó nếu dùng content update workflow.
7. Khi cập nhật nội dung cho Player đã phát hành, chạy **Update a Previous Build** với **content state của đúng bản phát hành**, không full rebuild tùy tiện rồi chỉ ghi đè vài bundles.
8. Upload **bundles + catalog + hash** theo cấu hình và kiểm tra URL/status/MIME/CORS. Đảm bảo bundles có sẵn trên CDN trước khi công khai catalog/hash chỉ tới chúng.

Theo tài liệu Unity, khi có remote catalog, Addressables **mặc định** kiểm tra cập nhật catalog lúc `InitializeAsync`. Nếu muốn toàn bộ lỗi cập nhật đi qua UI của ứng dụng, **bật thủ công** như trên để init local/locator xong rồi app chủ động kiểm tra/cập nhật. Không mặc định rằng `InitializeAsync` luôn hoàn tất offline trong mọi project: local runtime data, custom init objects, additional catalogs hoặc CDN config vẫn có thể gây lỗi.

### 3.2. Catalog hash và quy trình xuất bản an toàn

```text
Content build RC-02
   ├─ arena_02_<hash>.bundle
   ├─ ui_<hash>.bundle
   ├─ catalog_<version>.json (hoặc .bin theo cấu hình)
   └─ catalog_<version>.hash

Thứ tự công bố:
   1. Upload bundle mới, đảm bảo 200 OK/CRC/cache hợp lệ
   2. Upload catalog mới trỏ tới các bundle ấy
   3. Công bố hash/catalog pointer theo chiến lược deploy atomic
   4. Test Player đang dùng RC-01 tải update
   5. Giữ bundle cũ còn cần cho Player cũ, đừng purge sớm
```

**Không cập nhật hash trước khi các bundle tương ứng hiện hữu.** Nếu catalog mới trỏ tới file chưa upload, app có thể kiểm catalog thành công nhưng tải dependency 404. Có thể dùng versioned immutable paths + chuyển manifest/pointer atomic, tùy CDN; cần kiểm quy tắc cache invalidate theo khả năng thực tế. `catalog.hash` không phải chữ ký bảo mật; HTTPS, quyền CDN và xác thực nội dung tùy thiết kế vẫn cần được kiểm tra.

**Không nên** sửa lại asset trong nhóm `Cannot Change Post Release` một cách tùy tiện rồi “full rebuild cho nhanh” nếu đang cập nhật cho Player cũ. Addressables Content Update workflow tính phụ thuộc theo content state; đổi code/serialization schema không tương thích có thể buộc tạo Player build mới.

## 4. Quy tắc READY: phải thỏa đồng thời, không chỉ đủ một bước

Với `arena_launch_manifest` có schema version 2, ví dụ:

```text
manifest address:    arena_launch_manifest
schemaVersion:       2
contentRevision:     arena_02_r4
sceneAddress:        arena_scene
rulesAddress:        arena_rules
criticalPrefab:      player_spawn_prefab
requiredKeys:        enemy_prefab, hud_skin, arena_sfx
```

Một yêu cầu chuẩn bị nhận mã `attempt=K01`. Nút **Vào Arena** chỉ bật khi:

\[
Ready = CatalogOK \land SchemaOK \land KeysOK
        \land BundlesOK \land RulesOK \land PrefabOK
        \land \neg Cancelled \land \neg Busy
\]

**Giải thích từng điều kiện:**

- **CatalogOK:** `InitializeAsync` thành công, nếu có cập nhật thì `CheckForCatalogUpdates` và `UpdateCatalogs` hoàn tất thành công, đúng locator mới.
- **SchemaOK:** tải manifest thành công; schema version tương thích Player, các địa chỉ không rỗng/không trùng.
- **KeysOK:** **từng required address** resolve được; không dùng “union có ít nhất một location” như bằng chứng mọi key đều tồn tại.
- **BundlesOK:** `DownloadDependenciesAsync` hoàn tất trạng thái `Succeeded` cho toàn bộ keys; release download handle.
- **RulesOK / PrefabOK:** `LoadAssetAsync` với **kiểu dữ liệu cụ thể** trả object hợp lệ; giữ handle các object cần dùng đến khi gameplay xong.
- **Cancelled/Busy:** không có thao tác hủy/chuyển attempt đang pending; chỉ một chuẩn bị hoạt động.

**Số byte download = 0 không đồng nghĩa tất cả điều kiện trên đúng.** Nó có thể chỉ có nghĩa bundles đã cache, nhưng manifest/schema sai, key không tồn tại, dữ liệu load hỏng hoặc scene không load. Trên **WebGL**, tài liệu Unity lưu ý `GetDownloadSizeAsync` có thể **luôn báo kích thước AssetBundle** dù dữ liệu đã cache trong IndexedDB; tuyệt đối không dùng phép so `size==0` làm điều kiện duy nhất để mở màn.

### 4.1. State machine đơn giản

```text
             [Idle / Local Menu]
                      │ Prepare
                      ▼
                 Initializing
                      ▼
                 CheckingCatalog
                      │
                 UpdatingCatalog
                      │
                      ▼
                ValidatingManifest
                      ▼
                 ResolvingKeys
                      ▼
                EstimatingSize
                      ▼
                 Downloading
                      ▼
             LoadingRulesAndPrefab
                      ▼
                    [Ready] ── Open ──► [Opening Additive]
                      │                       │
                   Cancel                     ├─ PASS → InGame
                      │                       └─ FAIL → Local Menu/Error
                      ▼
                    Idle

 MỌI BƯỚC ASYNC FAILED → Failed (Menu còn)
 Cancel đang chạy → Cancelling, DRAIN handle, bỏ kết quả muộn
 Retry chỉ tạo K02 sau khi K01 đã terminal
```

Trạng thái **Failed** hiển thị thông báo người dùng hiểu được. Log kỹ thuật lưu stage, build ID, content revision (nếu đã biết), nhóm lỗi (HTTP/CDN/tương thích/thiếu storage). Không ghi access token, signed URL query, cookie hay thông tin riêng vào crash/analytics log.

### 4.2. Chặn kết quả đến muộn

Giả sử K01 đang tải bundles. Lúc t=9 s, người chơi bấm **Quay lại**; response download thành công về t=12 s. Không có cơ chế “Cancel coroutine” nào bảo đảm hủy request HTTP đã gửi trên server/CDN hoặc xóa mọi cache phụ thuộc. Cách an toàn:

1. Ngay khi Cancel, **vô hiệu hóa quyền chuyển scene** của K01 (`generation/token`).
2. Để operation đang chạy hoàn tất hoặc được SDK xử lý theo vòng đời hợp lệ, sau đó **release handle**.
3. Sau await/yield, kiểm tra token; nếu đã hủy, **bỏ kết quả** và quay về Menu, không bật Ready.
4. Chỉ khi K01 kết thúc mới nhận Retry/Prepare K02, tránh hai luồng cùng cập nhật catalog.

**Đặc biệt:** `UpdateCatalogs` có thể chặn các thao tác Addressables khác cho tới khi cập nhật xong. Không nên đổi catalog giữa lúc một scene đã dùng các bundles của phiên cũ hoặc giữ stale assets; làm ở Boot/Menu **trước** khi tải scene/remote assets. Nếu bắt buộc cập nhật giữa trận, cần cơ chế unload/release toàn bộ assets cũ, điều phối mạng/save và cân nhắc `Unique Bundle IDs` cùng ảnh hưởng memory/download.

## 5. Thiết kế UI local để người chơi không bị kẹt

### 5.1. Sơ đồ Scene và GameObject

```text
Boot.unity (built-in)
  └─ BootConfiguration / SceneManager load MainMenu

MainMenu.unity (built-in, GIỮ khi remote lỗi)
  ├─ Canvas_LocalMenu
  │   ├─ Button_PrepareArena
  │   ├─ Button_OpenArena (disabled cho tới READY)
  │   ├─ Button_Retry (hiện khi FAIL)
  │   ├─ Button_Back / Cancel
  │   ├─ Panel_Loading + Slider + TMP status
  │   └─ Panel_Error (font/sprite hoàn toàn local)
  ├─ EventSystem + Input System UI Input Module
  └─ PersistentContentGate  <-- MonoBehaviour logic, còn sống

Arena_02.unity (Addressable remote)
  ├─ Arena scene objects / GameObject / prefab instances
  ├─ gameplay MonoBehaviours
  └─ references theo manifest và contentRevision
```

Đặt **gate/controller ở một ServiceRoot sống qua scene** bằng `DontDestroyOnLoad`, chỉ một instance. Menu/Error UI có thể ở scene Menu; trong ví dụ ta **giữ Menu loaded** khi Arena được nạp Additive và chỉ ẩn panel sau thành công để dễ quay lại. Đổi lại RAM cao hơn so với unload Menu; với thiết bị ít bộ nhớ, sản phẩm thật phải có quy trình unload/rebuild Menu an toàn.

### 5.2. Microcopy và trạng thái nút

| State | Nội dung hiển thị | Prepare/Retry | Open Arena | Cancel/Back |
| --- | --- | --- | --- | --- |
| Idle | “Sẵn sàng kiểm tra dữ liệu màn chơi.” | Prepare bật | **Tắt** | Back về Menu |
| CheckingCatalog | “Đang kiểm tra nội dung mới…” | Tắt | **Tắt** | Cancel bật (đợi settle) |
| Downloading | “Đang tải dữ liệu màn chơi… XX%” | Tắt | **Tắt** | Cancel bật (đợi settle) |
| Failed | “Không tải được nội dung. Kiểm tra mạng và thử lại.” | Retry bật | **Tắt** | Back bật |
| Cancelling | “Đang kết thúc yêu cầu tải…” | Tắt | **Tắt** | Tắt thao tác trùng |
| Ready | “Dữ liệu bắt buộc đã sẵn sàng.” | Tắt | **Bật** | Back bật |
| Opening | “Đang mở màn chơi…” | Tắt | **Tắt** | Tắt (giữ menu để fallback) |
| InGame | Arena hiển thị | Tắt | Tắt | Sử dụng Return-to-Menu trong game |

**Không dùng lỗi kỹ thuật thô** như `RemoteProviderException: GET ...?token=...` cho người chơi. Một thông báo an toàn gồm: mô tả ngắn + lựa chọn hành động. Ví dụ “Không kết nối được tới máy chủ nội dung. Màn hiện tại vẫn an toàn; hãy kiểm tra kết nối và thử lại.” Kèm “Cần cập nhật ứng dụng” cho lỗi schema/version, “Bộ nhớ lưu trữ không đủ” cho lỗi lưu file và “Nội dung tạm thời chưa sẵn sàng” cho 404 từ CDN.

### 5.3. Những dữ liệu bắt buộc phải có local

Boot, font, icon lỗi, retry label, loading art, AudioSource click nhỏ, event system/input bindings tối thiểu và cách quay lại Menu phải nằm trong Player. **Không tải màn lỗi bằng chính catalog đang lỗi**. Có thể dùng TextMeshPro font fallback local; đặc biệt test dấu tiếng Việt trên Android/Web.

## 6. Dùng AsyncOperationHandle mà không rò reference hoặc khóa main thread

Theo Addressables 2.9, khi muốn đọc `Status`/`Result` sau một coroutine `yield return`, đặt `autoReleaseHandle: false` (nếu API có tham số), sau đó **release đúng một lần**. Với download handle, Unity cũng lưu ý cần release trước khi tải asset từ bundles đã được download.

| Operation | Return type | Sau khi dùng | Ghi chú |
| --- | --- | --- | --- |
| `Addressables.InitializeAsync(false)` | `AsyncOperationHandle<IResourceLocator>` | `Addressables.Release(handle)` | Init vẫn được SDK giữ trạng thái; release handle của yêu cầu |
| `CheckForCatalogUpdates(false)` | `AsyncOperationHandle<List<string>>` | Copy danh sách rồi release | Nếu fail, **không** xem như không có cập nhật |
| `UpdateCatalogs(ids, false)` | `AsyncOperationHandle<List<IResourceLocator>>` | Release khi xong | Tránh update khi assets cũ còn giữ |
| `LoadResourceLocationsAsync(key)` | `AsyncOperationHandle<IList<IResourceLocation>>` | Kiểm `Count` cho từng key rồi release | Operation có thể success với **danh sách rỗng** |
| `GetDownloadSizeAsync(keys)` | `AsyncOperationHandle<long>` | Đọc bytes rồi release | Không dùng `size==0` làm readiness |
| `DownloadDependenciesAsync(keys, MergeMode.Union, false)` | `AsyncOperationHandle` | Release sau hoàn tất | `GetDownloadStatus().Percent` phù hợp hơn `PercentComplete` cho bytes |
| `LoadAssetAsync<T>(key)` | `AsyncOperationHandle<T>` | **Giữ** trong suốt thời gian data được dùng, sau đó release | Không release trước khi scene/gameplay dùng object |
| `LoadSceneAsync(...)` | `AsyncOperationHandle<SceneInstance>` | **Giữ** và gọi `UnloadSceneAsync` lúc thoát | Không `Release` scene handle ngay khi vừa load xong |

**Đừng dùng `WaitForCompletion()` ở menu:** có thể chặn main thread, làm đứng animation/input; trên WebGL không thích hợp cho remote downloads. Dùng `IEnumerator`/`yield return` cho lab Unity đa nền tảng. Với Addressables `.Task` + `await`, cần lưu ý SDK/WebGL hỗ trợ không đồng nhất; coroutine dễ sử dụng hơn trong ví dụ này.

**Ghi nhớ về hủy:** `StopCoroutine` không tự hủy download, không đảm bảo release resource đang nằm bên trong coroutine. Thiết kế phải có owner sống đủ lâu để **drain và release** thao tác, ngay cả khi người dùng rời menu. Nếu app bị OS kill, CDN/network op kết thúc theo hệ điều hành; lần chạy sau phải kiểm cache/catalog lại, không suy task cũ còn sống.

## 7. Khai báo manifest và data contract cho một màn chơi

Đây là **hai runtime ScriptableObject classes**. Tạo đúng hai file theo tiêu đề trong Unity project lab; worker chỉ viết bài Markdown này, **không tạo thêm tệp code thật**.

```csharp
// Assets/Scripts/Content/LevelLaunchManifest.cs
using UnityEngine;

[CreateAssetMenu(menuName = "MiniRunner/Content/Level Launch Manifest")]
public sealed class LevelLaunchManifest : ScriptableObject
{
    public int schemaVersion = 2;
    public string contentRevision = "arena_02_r4";

    // Phải là một Addressable Scene, không phải tên scene
    // chỉ có trong Editor hoặc resource path.
    public string sceneAddress = "arena_scene";
    public string rulesAddress = "arena_rules";
    public string criticalPrefabAddress = "player_spawn_prefab";

    // Từng key là địa chỉ duy nhất, không dùng label
    // nếu chưa có validator số lượng/tập asset theo label.
    public string[] requiredAddresses = {
        "enemy_prefab", "hud_skin", "arena_sfx"
    };
}
```

```csharp
// Assets/Scripts/Content/ArenaRules.cs
using UnityEngine;

[CreateAssetMenu(menuName = "MiniRunner/Content/Arena Rules")]
public sealed class ArenaRules : ScriptableObject
{
    public int schemaVersion = 2;
    public int initialLives = 3;
    public int requiredScore = 10;
}
```

Trong Addressables Groups, tạo assets `arena_launch_manifest` và `arena_rules` tương ứng, đánh dấu prefab Player có address `player_spawn_prefab`. Content update có thể thay đổi `requiredScore` và VFX, nhưng **schemaVersion không được vượt khả năng deserialize của Player đang cài**. Nếu schema 3 đòi code mới, hiển thị “Cần cập nhật ứng dụng”, **không cố load scene** rồi mới báo lỗi.

Manifest cần đầy đủ các **tài nguyên bắt buộc trước khi mở màn**. Nếu Arena tự nạp thêm bundle không khai báo khi gameplay Start, gate chỉ đảm bảo tập dữ liệu **đã khai báo**, không thể bảo đảm nội dung vô danh phát sinh lúc runtime. Với game lớn, có thể tạo **content manifest bằng build script** và validate graph Addressables giữa content build với Player, thay vì duy trì danh sách bằng tay.

## 8. Code chính — ArenaContentGate giữ Menu cho đến khi đủ dữ liệu

Tạo `Assets/Scripts/Content/ArenaContentGate.cs`, gắn vào **GameObject root riêng** trong MainMenu scene (không là child của Canvas sẽ bị ẩn). Gán `_menuRoot` là Canvas/local menu panel, các Button, Slider và TextMeshPro bằng Inspector; hook `OnClick` tới các public methods. Component dùng coroutine để hoạt động trên Desktop/Android/Web mà không phụ thuộc `AsyncOperationHandle.Task`.

### 8.1. Mã C# — phần kiểm tra catalog và tải nội dung

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.ResourceManagement.ResourceProviders;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using TMPro;

public sealed class ArenaContentGate : MonoBehaviour
{
    public enum GateState
    {
        Idle, Initializing, Checking, Updating, Validating,
        Resolving, Measuring, Downloading, Preloading,
        Ready, Opening, InGame, Cancelling, Returning, Failed
    }

    public static ArenaContentGate Instance { get; private set; }

    [Header("Local UI (phải được đóng gói trong Player)")]
    [SerializeField] private GameObject _menuRoot;
    [SerializeField] private GameObject _loadingPanel;
    [SerializeField] private GameObject _errorPanel;
    [SerializeField] private Button _prepareButton;
    [SerializeField] private Button _openButton;
    [SerializeField] private Button _retryButton;
    [SerializeField] private Button _cancelButton;
    [SerializeField] private Slider _progress;
    [SerializeField] private TMP_Text _status;

    [Header("Content contract")]
    [SerializeField] private string _manifestAddress =
        "arena_launch_manifest";
    [SerializeField] private int _supportedSchemaVersion = 2;

    private GateState _state = GateState.Idle;
    private bool _busy;
    private int _generation;
    private string _readySceneAddress;
    private string _contentRevision;
    private Scene _menuScene;

    private AsyncOperationHandle<ArenaRules> _rulesHandle;
    private bool _hasRules;
    private AsyncOperationHandle<GameObject> _prefabHandle;
    private bool _hasPrefab;
    private AsyncOperationHandle<SceneInstance> _arenaHandle;
    private bool _hasArena;

    public GateState State => _state;
    public bool CanEnter => !_busy && _state == GateState.Ready &&
        _hasRules && _hasPrefab && !string.IsNullOrEmpty(_readySceneAddress);
    public ArenaRules PreparedRules =>
        _hasRules && _rulesHandle.IsValid() ? _rulesHandle.Result : null;
    public GameObject PreparedPlayerPrefab =>
        _hasPrefab && _prefabHandle.IsValid() ? _prefabHandle.Result : null;

    // Snapshot toàn bộ string, không giữ ScriptableObject manifest
    // lâu hơn cần thiết trong lúc cập nhật catalog.
    private sealed class Snapshot
    {
        public string Scene;
        public string Rules;
        public string Prefab;
        public string Revision;
        public List<object> Keys = new List<object>();
    }

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }
        Instance = this;
        DontDestroyOnLoad(gameObject);
        _menuScene = SceneManager.GetActiveScene();
        Show(GateState.Idle, "Chọn chuẩn bị dữ liệu Arena.");
    }

    public void PrepareArena()
    {
        if (_busy || _hasArena ||
            (_state != GateState.Idle && _state != GateState.Failed))
            return;

        ReleasePrepared();
        int id = ++_generation;
        StartCoroutine(PrepareRoutine(id));
    }

    public void Retry()
    {
        if (_state == GateState.Failed && !_busy)
            PrepareArena();
    }

    public void CancelOrBack()
    {
        if (_hasArena || _state == GateState.Returning) return;

        // Trong khi op đang chờ, KHÔNG StopCoroutine:
        // để yield hoàn tất và release handle trước khi kết thúc.
        if (_busy)
        {
            ++_generation;
            Show(GateState.Cancelling, "Đang dừng yêu cầu cũ…");
            return;
        }

        ReleasePrepared();
        ++_generation;
        Show(GateState.Idle, "Đã quay về Menu.");
    }

    private bool IsStale(int id) => id != _generation;

    private void FinishedCancel()
    {
        ReleasePrepared();
        _busy = false;
        Show(GateState.Idle,
            "Đã hủy. Màn Menu vẫn còn hoạt động.");
    }

    private void Fail(string friendlyReason, string stage)
    {
        // Đã có log stage, không in URL có token/query nhạy cảm.
        Debug.LogWarning("[CONTENT] failed stage=" + stage);
        ReleasePrepared();
        _busy = false;
        Show(GateState.Failed, friendlyReason);
    }

    private IEnumerator PrepareRoutine(int id)
    {
        _busy = true;
        Show(GateState.Initializing, "Đang khởi tạo nội dung…");

        var init = Addressables.InitializeAsync(false);
        yield return init;
        bool initialized = init.Status == AsyncOperationStatus.Succeeded;
        Addressables.Release(init);
        if (IsStale(id)) { FinishedCancel(); yield break; }
        if (!initialized)
        {
            Fail("Không thể khởi tạo nội dung. Hãy mở lại game " +
                 "hoặc liên hệ hỗ trợ.", "initialize");
            yield break;
        }

        Show(GateState.Checking, "Đang kiểm tra catalog…");
        var check = Addressables.CheckForCatalogUpdates(false);
        yield return check;
        bool checkedOk = check.Status == AsyncOperationStatus.Succeeded;
        var toUpdate = checkedOk && check.Result != null
            ? new List<string>(check.Result)
            : new List<string>();
        Addressables.Release(check);

        if (IsStale(id)) { FinishedCancel(); yield break; }
        if (!checkedOk)
        {
            // KHÔNG diễn giải lỗi network thành "0 catalog updates".
            Fail("Không kiểm tra được catalog. " +
                 "Kiểm tra mạng rồi Thử lại.", "check_catalog");
            yield break;
        }

        if (toUpdate.Count > 0)
        {
            Show(GateState.Updating, "Đang áp dụng catalog mới…");
            var update = Addressables.UpdateCatalogs(toUpdate, false);
            yield return update;
            bool updated = update.Status == AsyncOperationStatus.Succeeded;
            Addressables.Release(update);

            if (IsStale(id)) { FinishedCancel(); yield break; }
            if (!updated)
            {
                Fail("Cập nhật catalog không thành công. " +
                     "Màn hiện tại vẫn an toàn.", "update_catalog");
                yield break;
            }
        }

        Show(GateState.Validating, "Đang đọc manifest Arena…");
        var manifestOp =
            Addressables.LoadAssetAsync<LevelLaunchManifest>(
                _manifestAddress);
        yield return manifestOp;

        bool loaded = manifestOp.Status == AsyncOperationStatus.Succeeded &&
                      manifestOp.Result != null;
        Snapshot snapshot = null;
        string invalidReason = null;
        if (loaded)
            loaded = TrySnapshot(manifestOp.Result,
                                 out snapshot, out invalidReason);
        Addressables.Release(manifestOp);

        if (IsStale(id)) { FinishedCancel(); yield break; }
        if (!loaded)
        {
            Fail(invalidReason ??
                 "Không lấy được manifest. Thử lại hoặc kiểm tra CDN.",
                 "manifest");
            yield break;
        }

        Show(GateState.Resolving,
            "Đang xác minh các địa chỉ nội dung bắt buộc…");
        foreach (object key in snapshot.Keys)
        {
            var locations = Addressables.LoadResourceLocationsAsync(key);
            yield return locations;
            // Unity có thể trả SUCCESS với 0 locations.
            bool one = locations.Status == AsyncOperationStatus.Succeeded &&
                       locations.Result != null &&
                       locations.Result.Count == 1;
            Addressables.Release(locations);

            if (IsStale(id)) { FinishedCancel(); yield break; }
            if (!one)
            {
                Fail("Thiếu hoặc trùng địa chỉ nội dung cần thiết: " +
                     key, "resolve_key");
                yield break;
            }
        }

        Show(GateState.Measuring, "Đang tính lượng dữ liệu cần tải…");
        var sizeOp = Addressables.GetDownloadSizeAsync(snapshot.Keys);
        yield return sizeOp;
        bool sizeOk = sizeOp.Status == AsyncOperationStatus.Succeeded;
        long bytes = sizeOk ? sizeOp.Result : -1L;
        Addressables.Release(sizeOp);

        if (IsStale(id)) { FinishedCancel(); yield break; }
        if (!sizeOk)
        {
            Fail("Không tính được dung lượng tải.", "download_size");
            yield break;
        }

        // Workshop tự tải; sản phẩm thật nên hỏi người chơi
        // trước khi tải gói lớn hoặc dùng dữ liệu di động.
        Show(GateState.Downloading,
            $"Đang chuẩn bị {bytes / (1024f * 1024f):0.0} MiB…");
        var download = Addressables.DownloadDependenciesAsync(
            snapshot.Keys, Addressables.MergeMode.Union, false);

        while (!download.IsDone)
        {
            if (!IsStale(id))
            {
                float fraction = download.GetDownloadStatus().Percent;
                if (_progress != null)
                    _progress.value = Mathf.Clamp01(fraction);
            }
            yield return null;
        }

        bool downloaded = download.Status == AsyncOperationStatus.Succeeded;
        // Release download op TRƯỚC khi LoadAssetAsync từ bundles.
        Addressables.Release(download);

        if (IsStale(id)) { FinishedCancel(); yield break; }
        if (!downloaded)
        {
            Fail("Tải dữ liệu chưa hoàn tất. " +
                 "Hãy kiểm tra kết nối và Thử lại.", "download");
            yield break;
        }

        Show(GateState.Preloading, "Đang kiểm tra dữ liệu Arena…");
        var rulesOp = Addressables.LoadAssetAsync<ArenaRules>(
            snapshot.Rules);
        yield return rulesOp;
        bool rulesOk = rulesOp.Status == AsyncOperationStatus.Succeeded &&
                       rulesOp.Result != null &&
                       rulesOp.Result.schemaVersion ==
                           _supportedSchemaVersion &&
                       rulesOp.Result.initialLives > 0;

        if (IsStale(id))
        {
            Addressables.Release(rulesOp);
            FinishedCancel();
            yield break;
        }
        if (!rulesOk)
        {
            Addressables.Release(rulesOp);
            Fail("Rules không hợp lệ hoặc không tải được.",
                 "load_rules");
            yield break;
        }
        _rulesHandle = rulesOp;
        _hasRules = true;

        var prefabOp = Addressables.LoadAssetAsync<GameObject>(
            snapshot.Prefab);
        yield return prefabOp;
        bool prefabOk = prefabOp.Status == AsyncOperationStatus.Succeeded &&
                        prefabOp.Result != null;

        if (IsStale(id))
        {
            Addressables.Release(prefabOp);
            FinishedCancel();
            yield break;
        }
        if (!prefabOk)
        {
            Addressables.Release(prefabOp);
            Fail("Prefab người chơi không tải được.",
                 "load_prefab");
            yield break;
        }
        _prefabHandle = prefabOp;
        _hasPrefab = true;

        _readySceneAddress = snapshot.Scene;
        _contentRevision = snapshot.Revision;
        _busy = false;
        Show(GateState.Ready,
            "Đã đủ dữ liệu bắt buộc cho " +
            _contentRevision + ". Có thể vào Arena.");
    }

    private bool TrySnapshot(
        LevelLaunchManifest m, out Snapshot snapshot, out string reason)
    {
        snapshot = null;
        reason = null;

        if (m.schemaVersion != _supportedSchemaVersion)
        {
            reason = "Phiên nội dung không tương thích. " +
                     "Hãy cập nhật ứng dụng.";
            return false;
        }
        if (string.IsNullOrWhiteSpace(m.contentRevision))
        {
            reason = "Thiếu mã phiên bản nội dung.";
            return false;
        }

        var result = new Snapshot
        {
            Scene = m.sceneAddress,
            Rules = m.rulesAddress,
            Prefab = m.criticalPrefabAddress,
            Revision = m.contentRevision
        };

        var seen = new HashSet<string>(StringComparer.Ordinal);
        if (!AddKey(result, seen, result.Scene) ||
            !AddKey(result, seen, result.Rules) ||
            !AddKey(result, seen, result.Prefab))
        {
            reason = "Manifest thiếu/trùng core address.";
            return false;
        }

        if (m.requiredAddresses != null)
        {
            foreach (string key in m.requiredAddresses)
                if (!AddKey(result, seen, key))
                {
                    reason = "Manifest có required address trống/trùng.";
                    return false;
                }
        }
        snapshot = result;
        return true;
    }

    private static bool AddKey(
        Snapshot result, HashSet<string> seen, string key)
    {
        if (string.IsNullOrWhiteSpace(key) || !seen.Add(key))
            return false;
        result.Keys.Add(key);
        return true;
    }

    private void ReleasePrepared()
    {
        if (_hasPrefab)
        {
            if (_prefabHandle.IsValid())
                Addressables.Release(_prefabHandle);
            _hasPrefab = false;
        }
        if (_hasRules)
        {
            if (_rulesHandle.IsValid())
                Addressables.Release(_rulesHandle);
            _hasRules = false;
        }
        _readySceneAddress = null;
        _contentRevision = null;
    }

    private void Show(GateState state, string message)
    {
        _state = state;
        if (_menuRoot != null)
            _menuRoot.SetActive(state != GateState.InGame);
        if (_status != null) _status.text = message;
        if (_prepareButton != null)
            _prepareButton.interactable =
                !_busy && state == GateState.Idle;
        if (_retryButton != null)
            _retryButton.gameObject.SetActive(
                !_busy && state == GateState.Failed);
        if (_openButton != null)
            _openButton.interactable = CanEnter;
        if (_cancelButton != null)
            _cancelButton.interactable =
                state == GateState.Ready ||
                state == GateState.Failed ||
                (_busy && state != GateState.Cancelling &&
                 state != GateState.Returning);
        if (_loadingPanel != null)
            _loadingPanel.SetActive(_busy);
        if (_errorPanel != null)
            _errorPanel.SetActive(state == GateState.Failed);
        if (_progress != null &&
            state != GateState.Downloading)
            _progress.value = 0f;
    }

    // Các method OpenArena và ReturnToMenu nằm ngay bên dưới
    // trong CÙNG class; ghép hai phần code thành một file.
}
```

### 8.2. Mở scene an toàn bằng Additive, giữ Menu khi thất bại

Trong **cùng class `ArenaContentGate`**, chèn các method sau **trước dấu ngoặc đóng cuối class**, không tạo class mới cùng tên. Không dùng `LoadSceneMode.Single` khi yêu cầu giữ Menu làm fallback. Code chỉ mở scene khi `CanEnter` đúng. Nếu scene load thất bại, panel Menu vẫn ở đó.

```csharp
// Chèn vào bên trong class ArenaContentGate ở trên.
public void OpenArena()
{
    if (!CanEnter || _hasArena) return;
    int id = ++_generation;
    StartCoroutine(OpenRoutine(id));
}

private IEnumerator OpenRoutine(int id)
{
    _busy = true;
    Show(GateState.Opening, "Đang mở Arena…");

    var open = Addressables.LoadSceneAsync(
        _readySceneAddress, LoadSceneMode.Additive,
        activateOnLoad: true);
    yield return open;

    bool success = open.Status == AsyncOperationStatus.Succeeded &&
                   open.Result.Scene.IsValid() &&
                   open.Result.Scene.isLoaded;

    // Nếu user hủy ngay trước khi scene xong, không nhận kết quả muộn.
    if (IsStale(id))
    {
        if (success)
        {
            var rollback = Addressables.UnloadSceneAsync(
                open, autoReleaseHandle: false);
            yield return rollback;
            bool unloaded =
                rollback.Status == AsyncOperationStatus.Succeeded;
            Addressables.Release(rollback);
            if (!unloaded)
            {
                Fail("Không thể đóng scene tải dở; " +
                     "hãy khởi động lại.", "late_scene_cleanup");
                yield break;
            }
        }
        else if (open.IsValid())
        {
            Addressables.Release(open);
        }
        FinishedCancel();
        yield break;
    }

    if (!success)
    {
        if (open.IsValid()) Addressables.Release(open);
        Fail("Không mở được Arena. Màn Menu vẫn hoạt động.",
             "open_scene");
        yield break;
    }

    if (!SceneManager.SetActiveScene(open.Result.Scene))
    {
        var cleanup = Addressables.UnloadSceneAsync(
            open, autoReleaseHandle: false);
        yield return cleanup;
        bool unloaded = cleanup.Status == AsyncOperationStatus.Succeeded;
        Addressables.Release(cleanup);
        Fail(unloaded
             ? "Không chuyển được active scene."
             : "Không chuyển/đóng được scene; cần khởi động lại.",
             "set_active_scene");
        yield break;
    }

    _arenaHandle = open; // Giữ cho tới ReturnToMenu.
    _hasArena = true;
    _busy = false;
    Show(GateState.InGame, "Arena đang chạy.");
}

// Nút Quay về Menu từ Arena gọi method này.
public void ReturnToMenu()
{
    if (!_hasArena || _busy) return;
    StartCoroutine(ReturnRoutine());
}

private IEnumerator ReturnRoutine()
{
    _busy = true;
    SceneManager.SetActiveScene(_menuScene);
    Show(GateState.Returning, "Đang trở về Menu…");

    // UnloadSceneAsync xử lý vòng đời scene handle đã load.
    // KHÔNG Addressables.Release(_arenaHandle) thêm một lần.
    var close = Addressables.UnloadSceneAsync(
        _arenaHandle, autoReleaseHandle: false);
    yield return close;
    bool closed = close.Status == AsyncOperationStatus.Succeeded;
    Addressables.Release(close);
    if (!closed)
    {
        _busy = false;
        Show(GateState.Failed,
            "Không đóng được Arena; cần khởi động lại game.");
        yield break;
    }

    _hasArena = false;
    ReleasePrepared();
    _busy = false;
    Show(GateState.Idle, "Đã về Menu. Có thể kiểm tra lại nội dung.");
}
```

**Cảnh báo về đoạn minh họa:** hai block `8.1` và `8.2` là **một class**; ghép chúng khi tạo file thực hành. Với một API scene load đã bắt đầu, Cancel có thể chỉ đánh dấu yêu cầu, **không dừng Unity loading ngay**. Sau khi op trả kết quả, code unload scene được nạp nếu bị hủy, rồi mới cho phép Prepare mới. Nếu cleanup scene fail hoặc process bị kill, ứng dụng nên yêu cầu khởi động lại và cần logic lifecycle ở mức production.

### 8.3. Những điểm phải giữ đúng khi tích hợp

1. `ArenaContentGate` nằm trong một GameObject **root persistent**, không đặt nó dưới `_menuRoot`; tắt Canvas không được tắt coroutine.
2. Trong Scene, gắn các Button:
   - **Prepare** → `PrepareArena`,
   - **Retry** → `Retry`,
   - **Cancel/Back** → `CancelOrBack`,
   - **Open** → `OpenArena`,
   - nút Return ở Arena → `ArenaContentGate.Instance.ReturnToMenu()` thông qua thành phần điều khiển UI.
3. Không cho scene gameplay tự chạy download/update catalog từ `Awake` nếu đã có gate; như vậy sẽ tạo request song song và sử dụng snapshot khác.
4. `ReleasePrepared` chỉ chạy khi rời Prepared/Ready hoặc sau khi Arena đã unload; **không** release `ArenaRules`/prefab khi Arena vẫn cần object. Nếu spawn Player prefab bằng `Addressables.InstantiateAsync` thay vì `Instantiate(PreparedPlayerPrefab)`, quản lý handle instance riêng theo API.
5. Addressables handles phải được release **đúng một lần**; `UnloadSceneAsync` là đường tương ứng của `LoadSceneAsync`. Đối với failure ở `LoadSceneAsync(Additive)`, menu vẫn loaded, nhưng production phải test partial scene cleanup trên thiết bị.
6. Chỉ có một `PrepareRoutine` tại một thời điểm vì `_busy`, và generation tăng khi Cancel. Trên mobile background/suspend, network timeout vẫn phải được cấu hình ở Addressables/UnityWebRequest/CDN; code mẫu **không có thời gian chờ tuyệt đối** vì hủy giữa một network op không có guarantee chung.
7. Các handle init/check/update/manifest/locations/size/download đều release sau khi hoàn tất; **không** dùng `Addressables.Release` với manifest trước khi đã copy các field cần thiết.
8. `CurrentRules/PreparedPlayerPrefab` chỉ có ý nghĩa khi gate giữ handles. Asset keys thêm sau đó nhưng **không khai trong manifest** nằm ngoài bảo đảm của gate. Production nên kiểm chứng toàn bộ asset graph và version manifest tại build time.

### 8.4. Điều code cố ý chưa làm

- Không tự truy cập một “bản catalog cũ” khi check catalog bị lỗi; làm vậy có thể dùng dữ liệu cache thiếu/không tương thích và phá quy tắc “đủ dữ liệu”. Đường offline riêng được mô tả ở mục 10.
- Không tự xóa toàn bộ cache khi download lỗi: có thể làm mất nội dung đang dùng và tải lại hàng GB. Cache repair nên có policy theo key/version và xác nhận.
- Không kết luận `GetDownloadSizeAsync(keys)==0` là Ready; nó chỉ là thống kê.
- Không tự Retry liên tục khi lỗi 401/403/404: đó có thể là lỗi deploy/cấu hình, không phải đường truyền tạm thời.
- Không bắn một scene mới khi đã Cancel, kể cả download hoặc scene load trả `Succeeded` sau đó.
- Không dùng HTTP error exception message chứa signed URL trong analytics/log public; chỉ log stage, mã lỗi đã được sanitize, build/content revision.

## 9. Định nghĩa chính xác hành vi khi catalog bị lỗi

| Tình huống | Kết quả kỹ thuật | UI đúng | Có được mở Arena? |
| --- | --- | --- | --- |
| Không tải được `catalog.hash` vì timeout | Check/Initialize thất bại tùy cấu hình | Menu còn, “Kiểm tra kết nối rồi Thử lại” | **Không** |
| `catalog.json` 404 trong khi hash mới có | Update catalog failed | Menu còn, báo CDN/content tạm lỗi | **Không** |
| `CheckForCatalogUpdates` success, list rỗng | Không có update mới | Tiếp tục validate manifest/keys/bundles | **Chưa** |
| `UpdateCatalogs` success | Locator mới được áp dụng | Tiếp tục kiểm manifest/keys | **Chưa** |
| Catalog OK nhưng `arena_rules` key mất | LoadResourceLocations trả list rỗng | Error: thiếu content key | **Không** |
| GetDownloadSize báo 0 B | Bundle được cache hoặc WebGL báo ước tính khác | Vẫn chạy DownloadDependencies + preload | **Chưa** |
| Download bundle trả 403/404/CRC error | Operation Failed | Error + Retry sau khi sửa nguyên nhân | **Không** |
| Manifest schema 3, Player hỗ trợ schema 2 | Không tương thích | “Cần cập nhật ứng dụng” | **Không** |
| Required bundles tải OK, rules/prefab load FAIL | Data chưa đủ | Error + Retry | **Không** |
| Mọi gate PASS, scene Additive load FAIL | Không thể mở Arena | Giữ Menu, báo lỗi | **Không** |
| G02 Cancel lúc tải, request success sau đó | Stale generation | Bỏ kết quả, vào Menu, không auto-open | **Không** |

**Đặc biệt:** `InitializeAsync` có thể cập nhật catalog **tự động** nếu không bật `Only update catalogs manually`. Khi cần trạng thái lỗi rõ ràng theo từng stage như ví dụ, **phải cấu hình thủ công trước lúc build Player**; không có một cờ runtime `InitializeAsync(false)` nào tự tắt cập nhật. Tham số `false` trong `InitializeAsync(false)` ở đây là **autoReleaseHandle=false**, **không phải** `disable catalog update`.

### 9.1. Không biến lỗi thành “không có cập nhật”

Sai:

```csharp
// SAI: Operation Failed bị xem như không có update.
var h = Addressables.CheckForCatalogUpdates(false);
yield return h;
if (h.Result == null || h.Result.Count == 0)
    EnableOpenArenaButton();
Addressables.Release(h);
```

Đúng: kiểm `h.Status == AsyncOperationStatus.Succeeded` trước khi dùng `Result`. Kể cả danh sách cập nhật rỗng, vẫn phải xác minh **manifest + keys + bundles + data**. Nếu check failure và không có offline policy hợp lệ, giữ Menu, tắt nút Open và báo lỗi.

### 9.2. Tại sao không update catalog trong Arena?

`UpdateCatalogs` chặn Addressables requests khác trong lúc cập nhật và có nguy cơ xung đột với các AssetBundles đã load từ catalog cũ. Hãy cập nhật khi **Boot/Menu chưa giữ remote scene/assets**, hoặc chỉ sau khi đã điều phối release/unload toàn bộ assets liên quan. `Unique Bundle IDs` có thể giảm xung đột nhưng tăng memory/download, không phải thuốc chữa mọi race condition.

## 10. Offline, cache, retry và đường quay về Menu

### 10.1. Một menu offline an toàn không phải “tự vào Arena cũ”

Khi không kiểm được catalog, ta có hai chính sách tách biệt:

| Chính sách | Khi không có mạng/catalog check thất bại | Điều kiện sử dụng |
| --- | --- | --- |
| **Online-required** (mặc định lab) | **Failed**; giữ màn Menu local, Retry/Back | Game yêu cầu nội dung mới đúng phiên và/hoặc server |
| **Offline-approved** (mở rộng) | Chỉ cho chọn màn **offline riêng** hoặc snapshot đã xác thực đầy đủ | Nội dung được đóng gói local hoặc offline cache snapshot đã kiểm version/độ đầy đủ; server/gameplay hỗ trợ |

Không dùng `Caching.IsVersionCached` hoặc `GetDownloadSizeAsync(...)=0` một mình để tuyên bố có thể vào Arena offline. Mục tiêu offline còn cần:

1. Manifest/catalog thuộc phiên Player **đã xác thực khả năng tương thích**.
2. Mọi bundle/asset cần thiết **được kiểm đầy đủ** trên thiết bị và không cần remote request lúc load.
3. Không dùng dịch vụ bắt buộc (auth, multiplayer, economy/cloud save) mà offline không thể đáp ứng.
4. Có policy nếu remote catalog bắt buộc cập nhật hoặc nội dung cũ đã bị thu hồi vì lỗi nghiêm trọng.
5. Trạng thái UI phân biệt **“Chơi offline với dữ liệu đã có”** và **“Chơi bản mới”**; không giả mạo đã tải update.

Nếu không thể chứng minh cả năm, **giữ menu và cho người chơi thử lại**. Đây là hành vi an toàn hơn so với tự bỏ qua lỗi catalog để dùng bất kỳ cache nào còn sót.

### 10.2. Retry có giới hạn và có ý nghĩa

| Nhóm lỗi | Có nên thử lại? | Động tác đúng |
| --- | --- | --- |
| Timeout, DNS tạm lỗi, 503 | Có, theo số lần và backoff | Hiện Retry; có thể tự retry ít lần với jitter |
| 429 rate limit | Có sau thời gian chờ phù hợp | Tôn trọng `Retry-After` nếu có; không spam |
| 401/403 CDN signed URL hết hạn | Chỉ sau khi làm mới quyền/URL | Không retry mãi cùng signed URL |
| 404 bundle/catalog mới | Không tự retry vô hạn | Điều tra deployment/catalog/hash; báo lỗi có thể xử lý |
| CRC/hash mismatch | Có thể sửa theo quy trình cache repair | Không đánh dấu Ready; xác minh integrity trước |
| Không đủ storage/permission | Retry sau khi người dùng giải phóng dung lượng/sửa permission | Không xóa cache toàn bộ ngay |
| Manifest schema mới hơn Player | **Không** retry cùng binary | Yêu cầu cập nhật ứng dụng |
| Address/key sai trong catalog | Không thể tự sửa ở client | Content pipeline cần sửa và phát hành catalog mới |

Chính sách ví dụ cho lỗi tạm thời: retry tối đa **3 lần**, khoảng chờ **2 s, 4 s, 8 s** cộng jitter nhỏ. Đây là giá trị **do nhóm giả định**, không phải bắt buộc của Addressables. Đếm một lần cho cùng **attempt logical**, không tạo ba luồng UpdateCatalogs song song; hủy của người dùng phải có ưu tiên.

Với code workshop, **nút Retry do người chơi bấm** là đủ. Khi triển khai tự động backoff, chỉ kích hoạt khi attempt cũ đã release handles và return terminal, dùng `_generation`/`_busy` để ngăn response cũ bật Ready.

### 10.3. Cache content nên được dọn khi nào?

Addressables có các API `CleanBundleCache`, `ClearDependencyCacheAsync` và Unity có `Caching.ClearCache`. Chúng có mục đích khác nhau:

- `CleanBundleCache`: loại bundle **không còn được catalog hiện tại tham chiếu** theo chính sách, thường dùng sau update và khi không còn assets phụ thuộc; phải xem tác động tới offline/recovery.
- `ClearDependencyCacheAsync(key)`: dọn bundles liên quan một key để tải lại, chỉ dùng khi đã xác minh key/version được phép xóa và không có asset đang dùng.
- `Caching.ClearCache`: xóa cache diện rộng; có thể khiến mọi bundle phải tải lại, tăng dữ liệu di động, mất khả năng chơi offline.

**Không tự động gọi `Caching.ClearCache()` mỗi khi timeout**. Timeout không chứng minh cache corrupt; xóa cache có thể làm vấn đề tệ hơn. Khi cập nhật catalog, chỉ dùng tùy chọn `autoCleanBundleCache` nếu đã kiểm asset lifetime, storage budget và kế hoạch rollback.

## 11. Tải đến đâu mới đủ: địa chỉ, dependency, preload và scene

### 11.1. Những lớp “sẵn sàng” có thể bị nhầm

Ví dụ `arena_scene` chứa GameObject `ArenaController`. Khi gọi:

```csharp
// Chỉ tải dependency: KHÔNG tự vào scene hoặc chạy Awake().
var download = Addressables.DownloadDependenciesAsync(
    "arena_scene", autoReleaseHandle: false);
yield return download;
bool downloaded = download.Status == AsyncOperationStatus.Succeeded;
Addressables.Release(download);

// Dữ liệu runtime vẫn cần được load bằng đúng kiểu và handle.
var rules = Addressables.LoadAssetAsync<ArenaRules>("arena_rules");
yield return rules;
if (rules.Status == AsyncOperationStatus.Succeeded)
{
    // Sử dụng dữ liệu, rồi release theo lifetime thực tế.
    Debug.Log("Required score=" + rules.Result.requiredScore);
}
Addressables.Release(rules);
```

Đoạn trên **chưa phải controller vào màn**: thiếu kiểm catalog/schema/keys và handle scope, nên không được gắn lên Button **Open** như một đường bypass. Nó chỉ minh họa sự khác nhau giữa **download dependency** và **deserialize/load asset**. Tất cả những bước kiểm vào màn nằm trong `ArenaContentGate`.

**Những lưu ý thực tế:**

- `LoadResourceLocationsAsync(key)` có thể trả `Status=Succeeded` nhưng `Result.Count=0`. Với address độc nhất, yêu cầu đúng **một location**; nếu dùng label gộp nhiều assets, validator phải biết expected set/count.
- `DownloadDependenciesAsync(keys, MergeMode.Union)` gộp dependencies, tránh lặp tải bundle chung; **không phải** cơ chế bảo đảm từng item trong manifest có type/data phù hợp.
- `GetDownloadStatus().Percent` thiên về bytes tải hơn `PercentComplete`, nhưng có thể chưa chính xác trong pha initialization hoặc khi thông tin download chưa khả dụng; slider cần trạng thái không xác định thay vì báo 100% quá sớm.
- `Addressables.LoadSceneAsync` vẫn có thể thất bại sau pre-download: bundle bị cache evict, asset hỏng, thiếu memory, lỗi deserialize/script/pipeline hoặc device graphics. Chỉ coi **InGame** khi load op và `SceneManager.SetActiveScene` thành công.
- Không dùng `activateOnLoad: false` rồi để scene chờ kích hoạt vô hạn: Unity có thể chặn các AsyncOperations khác khi activation bị trì hoãn. Trong lab chọn **Additive + activateOnLoad:true**, sau khi đủ gate mới gọi load; nếu load fail menu không biến mất.

### 11.2. Điều kiện “đủ dữ liệu” phải được test từ manifest

Trên staging, thêm key `hud_skin_v2` vào manifest nhưng cố tình không upload bundle tương ứng. Dù catalog check có thể success, gate phải fail **resolve hoặc download**. Sau khi sửa CDN, Retry phải chạy lại từng gate trước khi mở.

Ngược lại, nếu một prefab phụ hoàn toàn không nằm trong manifest và chỉ được tải khi chơi nửa trận, gate không thể nhìn thấy lỗi của nó. Cách khắc phục không phải thêm `yield return new WaitForSeconds(10)`, mà là hoàn thiện **content manifest generator/validator** và tạo test inventory của asset graph.

## 12. Kiểm soát phiên bản nội dung và thay đổi đã phát hành

### 12.1. Player code và content phải tương thích theo policy

| Player build | Manifest schema | Nội dung có thể dùng? | Hành động |
| --- | --- | --- | --- |
| Player hỗ trợ schema **2** | **2** | Có thể, nếu keys/bundles/objects đủ | Tiếp tục gate |
| Player schema **2** | **3** | Không bảo đảm serialize/logic | Yêu cầu update Player |
| Player schema **3** | **2** | Tùy có migration/backward support | Kiểm bằng compatibility matrix |
| Player schema **2** | **2**, missing bundle | **Không** | Giữ Menu, lỗi CDN/download |
| Player schema **2** | **2**, bundle cache hiện hữu | **Chưa đủ chứng cứ** | Validate keys/data, scene load |

**Không dùng số catalog hash để thay schema version.** Catalog hash phản ánh thay đổi tệp catalog, còn schema version thể hiện khả năng C# code hiểu dữ liệu. Một content-only update có thể đưa texture mới, nhưng thêm field bắt buộc hoặc sửa prefab MonoBehaviour serialization có thể cần Player binary mới.

### 12.2. Một lần cập nhật cần manifest phát hành

```text
contentReleaseId: arena_02_r4
playerCompatibility: MiniRunner 1.2.x–1.3.x (giả định)
addressablesPackage: 2.9.x
catalogFile: catalog_r4.<json|bin>
catalogHash: <actual hash file value>
remoteBundleFiles:
  - arena_02_<contenthash>.bundle
  - ui_<contenthash>.bundle
  - sfx_<contenthash>.bundle
requiredAddresses:
  - arena_scene
  - arena_rules
  - player_spawn_prefab
  - enemy_prefab
  - hud_skin
  - arena_sfx
validation: Windows / Android / Web PASS-or-FAIL
deploymentState: staging / candidate / published
```

Những giá trị trên là **ví dụ**, không chứa token. Khi release, lưu SHA-256/ETag tùy quy trình, source commit, Addressables content state, build profile và links đến test reports. Với CDN nhiều vùng, xác minh bundles và hash **đã nhất quán** trên edge trước khi mở cho tất cả người chơi.

### 12.3. Rollback catalog và hotfix

Nếu cập nhật manifest phá save/asset compatibility, rollback không chỉ là upload catalog cũ:

1. Kiểm xem bundle cũ **còn được giữ trên CDN/cache**.
2. Xác minh catalog cũ trỏ tới đúng bundle version và Player đang cài có thể dùng dữ liệu đó.
3. Nếu Player đã ghi save schema mới, kiểm rollback có đọc được save không.
4. Chặn tải phiên lỗi, điều chỉnh CDN release pointer theo quy trình đã thử trên staging.
5. Đo lại hành vi **Player mở app khi cache gồm cả bundle cũ và mới**, tránh bundle-ID collision.

Không tự xóa cache của người dùng để “sửa” rollback; có thể khiến họ không còn đường tải content cũ.

## 13. Lab: lỗi catalog trên điện thoại và đường vào Arena

### 13.1. Mục tiêu và topology

**Mục tiêu:** giữ MainMenu/Retry UI local trong mọi tình huống catalog lỗi; không load `arena_scene` khi chưa Ready; sau khi khôi phục CDN, Retry đưa tới Ready và Open thành công. Dùng **một Player Android**, **một Player Windows** và tùy chọn **Web** để kiểm IndexedDB/CORS.

```text
Unity Player local (Boot/MainMenu/Error UI)
        │
        ├──── Internet OK ──► CDN staging /catalog + /bundles
        │                        └─ arena_scene + rules + prefabs
        │
        ├──── Network OFF ──► local Error UI
        │
        └──── CDN 404/CRC ──► local Error UI + Retry
```

Trên Unity Editor, trong Addressables Play Mode Script, thử **Use Existing Build** (hoặc chế độ dựng nội dung thực theo package) để mô phỏng bundle loading. **Không chỉ dùng Use Asset Database (fastest)** để kết luận CDN thật hoạt động: chế độ Editor asset database có thể bỏ qua catalog/download remote, CRC và các lỗi network thực.

### 13.2. Các bước chuẩn bị

1. Thêm Boot và MainMenu vào built-in scenes, xác nhận Panel_Error và Button_Retry **không Addressable remote**; gán Sprite/Font/TMP local.
2. Tạo Addressables Groups remote, tạo `LevelLaunchManifest`/`ArenaRules` assets và gán addresses như mục 7, thiết lập Addressables **Build Remote Catalog** và **Only update catalogs manually**.
3. Build content cho Player bản đầu; giữ content state, upload bundles/catalog/hash lên **staging CDN** (không dùng production player data).
4. Build Player theo **target** với content được đóng gói đúng platform. Test cold install và thiết bị còn cache từ phiên cũ.
5. Gắn `ArenaContentGate` và các Button vào MainMenu; khi mở game, nút **Open** disabled. Bấm **Prepare** để chạy pipeline.
6. Khi tất cả giai đoạn thành công, nhìn trạng thái **Ready**, ghi contentRevision và chọn **Open**; xác minh scene additive load và mở được Arena.

### 13.3. Mô phỏng từng lỗi, không cộng dồn

| Ca | Phá lỗi staging | Expected |
| --- | --- | --- |
| **C1** | Thiết bị offline trước Check | Check FAIL; Menu/error UI vẫn hoạt động |
| **C2** | Catalog/hash trả 404 hoặc timeout | Không tiếp tục DownloadDependencies |
| **C3** | Catalog mới thành công nhưng bundle mới 404 | Bị chặn tại Download; Open disabled |
| **C4** | Manifest schema 3, Player schema 2 | Báo update app, không Retry vô nghĩa |
| **C5** | Xóa key `arena_rules` khỏi catalog | Resolve key báo thiếu; Open disabled |
| **C6** | Player cancel đang download, response đến muộn | Không tự Open/LoadScene; Retry sau settle |
| **C7** | Khôi phục CDN, người dùng bấm Retry | Chạy lại check/manifest/deps/preload; Ready rồi Open |
| **C8** | LoadSceneAsync trả lỗi dù deps đủ | Menu giữ, báo Failed |
| **C9** | Web CDN thiếu Access-Control-Allow-Origin | Browser Network hiện CORS; game không mở Arena |
| **C10** | Android thiếu storage trong khi tải | Không crash/hardlock; báo hướng xử lý |

**Không tạo lỗi bằng cách xóa nội dung production CDN.** Dùng staging, HTTP fault proxy, throttling/blackhole hoặc endpoint lỗi riêng. Mỗi ca reset về trạng thái/cached content được ghi rõ và chạy **độc lập**.

### 13.4. Nhật ký hữu ích nhưng không chứa secret

```text
contentAttempt=K01  player=1.3.0  platform=Android
  stage=check_catalog   status=Failed  kind=timeout
  ui=LocalError         openAllowed=false

contentAttempt=K02  player=1.3.0  platform=Android
  stage=check_catalog   status=Succeeded updateCount=1
  stage=update_catalog  status=Succeeded
  stage=resolve_keys    status=Succeeded keys=6
  stage=download        status=Succeeded estimatedMiB=70.0
  stage=preload         status=Succeeded rulesVersion=2
  state=Ready           openAllowed=true
  stage=open_scene      status=Succeeded scene=arena_scene
```

Đây là **nhật ký mẫu do bài giả định**, không phải log thực từ CDN/Player. Script C# workshop mới log stage thất bại; trong app thật hãy bổ sung `contentAttemptId` và sanitized error categories để đối chiếu. Không ghi signed URL query, session token, OAuth credentials, cookie, full user PII hoặc địa chỉ riêng của người chơi.

## 14. Ma trận 24 ca kiểm thử chấp nhận

| ID | Tình huống | PASS khi |
| --- | --- | --- |
| **T01** | Boot/Menu không có mạng | Menu/Error UI vẫn tương tác |
| **T02** | `InitializeAsync` thất bại | Không chuyển scene; có thông báo/restart path |
| **T03** | CheckForCatalogUpdates trả list rỗng | Vẫn validate manifest/keys/deps/data |
| **T04** | CheckForCatalogUpdates Failed | Không diễn giải thành “no update” |
| **T05** | Có một catalog mới, update success | Dùng locators mới, tiếp tục gate |
| **T06** | UpdateCatalogs Failed | Open disabled, Menu giữ, Retry |
| **T07** | Update đang chạy, user bấm Prepare lần nữa | Không có luồng UpdateCatalogs thứ hai |
| **T08** | Manifest schema 3, Player hỗ trợ 2 | Báo yêu cầu update Player |
| **T09** | Manifest thiếu sceneAddress | Fail validation, không tải nhầm |
| **T10** | Manifest trùng required address | Fail hoặc được normalize theo policy rõ |
| **T11** | Một required address không resolve | Fail, không coi union của các key còn lại là đủ |
| **T12** | `GetDownloadSizeAsync` trả 0 | Không tự Ready; vẫn download/preload gate |
| **T13** | Bundle 404/403 | Download Failed, Error UI, không open |
| **T14** | Bundle CRC/hash mismatch | Không Ready; ghi lỗi content integrity |
| **T15** | Download thành công nhưng rules null/schema sai | Fail ở preload |
| **T16** | Critical prefab null/không load được | Fail ở preload |
| **T17** | Người chơi cancel trong download | Drain/release op, không auto-load scene |
| **T18** | Response download success đến sau cancel | Token/generation cũ bị bỏ |
| **T19** | Retry trong lúc attempt trước chưa settle | Bị chặn; không song song |
| **T20** | Catalog/bundles fixed, Retry | Sau đủ gate mới bật Open |
| **T21** | LoadSceneAsync thất bại | Menu loaded, hiện lỗi, không InGame |
| **T22** | Quay lại Menu từ Arena | Unload scene handle, release prepared assets đúng |
| **T23** | Web browser cache/IndexedDB + CORS | Không dùng size==0 làm điều kiện; browser load đúng |
| **T24** | Player/app restart sau interrupted update | Re-verify catalog/cache; không dùng Ready flag của phiên trước |

### 14.1. Điều kiện hoàn thành lab

- **Không có bất kỳ đường gọi LoadSceneAsync nào từ UI** nếu chưa `CanEnter`. Nút Open disabled trong Idle, Checking, Updating, Downloading, Failed, Cancelling.
- Màn Menu/Error UI hiện ngay cả khi không tải catalog được; không cần remote font/sprite để hiện lỗi.
- Từng required address được xác minh, không chỉ một label hoặc một location bất kỳ.
- Handle download được release trước asset load, rules/prefab và scene handle có lifetime đúng, không nhân đôi request khi Retry.
- Cancel đến trước response success không dẫn đến bật Ready hoặc chuyển scene.
- Có ít nhất **Windows và Android Player** được test trên network và cache staging; test Web nếu target được hỗ trợ.
- Nhật ký có build/content revision, stage, trạng thái/correlation ID và không lộ credential.

## 15. Bài tập tình huống và tính toán

### Đề bài

1. `CheckForCatalogUpdates` trả `Status=Failed` nhưng `Result==null`. Có được kết luận không có catalog mới và bật Open? Giải thích.
2. Catalog đã cập nhật thành công. Kết quả `GetDownloadSizeAsync` cho các keys là **0 B**. Có thể vào Arena ngay không? Liệt kê các bước chưa chứng minh.
3. Một catalog mới có `arena_scene` và `arena_rules` nhưng key `player_spawn_prefab` mất. `LoadResourceLocationsAsync` cho 2 key đầu success, key thứ ba có `Count=0`. Gate ra quyết định gì?
4. K01 bắt đầu tải ở t=0, người chơi Cancel ở t=9 s, download trả success t=12 s. Có được tự chuyển scene? Retry có được tạo K02 khi K01 chưa hoàn tất?
5. Các bundles cho Arena giả định có dung lượng không trùng **48 MiB (scene), 12 MiB (enemy), 6 MiB (HUD), 14 MiB (audio)**. Nếu còn cache **10 MiB thuộc dependencies chung** đã dùng, và phần còn lại cần tải, tổng tải ước tính bao nhiêu MiB? Giả sử không có nội dung nào trùng giữa bốn số ban đầu ngoài lượng cache đã nêu.
6. Với lượng còn tải ở câu 5, tốc độ thực **2,5 MiB/s**, bỏ qua latency và giải nén, tải tối thiểu mất bao nhiêu giây? Đó có phải thời gian đến Ready không?
7. Một bundle có dung lượng **30 MiB**. Sau khi DownloadStatus báo **40% bytes**, ước tính đã tải bao nhiêu MiB? Nếu UI báo PercentComplete 80%, có được kết luận đã nhận 24 MiB từ mạng chưa?
8. Player hỗ trợ manifest schema **2**, CDN xuất bản schema **3** với nhiều field C# mới. Người chơi đã tải đủ tất cả bundles. Gate có được vào Arena không? Cần làm gì?
9. Trên WebGL, GetDownloadSizeAsync báo **20 MiB** dù một phần bundle đã được lưu IndexedDB. Có được kết luận cache trống? Vì sao?
10. Một yêu cầu `UpdateCatalogs` thất bại sau khi đã thay đổi một số locator/cache. Team đề xuất gọi `Caching.ClearCache()` ngay ở mọi máy. Những rủi ro và hành động kiểm tra trước khi chấp nhận?
11. Manifest cần cả scene, rules và critical prefab. Chỉ kiểm `DownloadDependenciesAsync("arena_scene")` thành công có đủ để bật nút Open? Nếu không, cần bổ sung gì?
12. Sau khi vào Arena bằng Additive, người chơi bấm Return to Menu. Lập trình viên gọi `Addressables.Release(sceneHandle)` mà không `UnloadSceneAsync`. Vì sao đó không phải vòng đời scene được hướng dẫn và điều gì phải được giải phóng riêng?

### Tự đối chiếu

- **1:** **Không**. `Status=Failed` không có nghĩa “không cần cập nhật”; phải giữ Menu/Error UI, Open disabled, cho Retry hoặc chính sách offline đã xác minh.
- **2:** **Chưa**. Vẫn phải kiểm manifest/schema, từng key, kết quả download dependencies (tùy cache), preload rules/prefab và `LoadSceneAsync` thành công mới được vào game.
- **3:** **FAIL / không mở Arena**. Một required key thiếu làm vi phạm `KeysOK`; không lấy việc hai keys còn lại có location làm bằng chứng tất cả đều sẵn sàng.
- **4:** **Không** auto-open; K01 đã bị revoke, response t=12 bị bỏ. K02 chỉ được bắt đầu sau khi K01 hoàn tất/release và trạng thái trở về Idle/Failed phù hợp.
- **5:** Tổng chưa cache `48+12+6+14−10=70 MiB` (giả định dữ liệu không bị double-count và cache chung 10 MiB được trừ một lần).
- **6:** `70/2,5=28 s` chỉ là **thời gian truyền lý thuyết**. Ready còn cần CDN handshake/catalog update, deserialize, runtime preload và device IO.
- **7:** `30×0,40=12 MiB`. `PercentComplete` có thể phản ánh tiến độ operation tổng hợp, không trực tiếp là % bytes truyền; không được tự suy 24 MiB.
- **8:** **Không**. Schema 3 không tương thích Player schema 2; yêu cầu cập nhật Player hoặc phát hành nội dung có backward compatibility được xác minh.
- **9:** **Không**. Unity lưu ý WebGL `GetDownloadSizeAsync` có thể báo kích thước bundle dù IndexedDB đã có cache; cần kiểm theo WebGL caching/browser traces.
- **10:** Xóa cache toàn bộ làm tăng data tải, có thể mất khả năng offline và ảnh hưởng rollback. Cần xác định lỗi 404/403/CRC/timeout, catalog/hash, bundle version, cache ownership; nếu cần sửa chỉ dọn keys có vấn đề theo policy.
- **11:** **Không**. Download scene không chứng minh rules/prefab/skin/sfx cần thiết đã có và hợp lệ. Dùng manifest, resolve từng key, `DownloadDependenciesAsync` gộp keys và `LoadAssetAsync` cho assets trọng yếu.
- **12:** Scene được load bằng `Addressables.LoadSceneAsync` nên phải **`Addressables.UnloadSceneAsync(sceneHandle)`** để unload và kết thúc vòng đời scene handle theo API. Những asset handles như rules/prefab giữ riêng phải release khi gameplay thực sự xong.

## 16. Lỗi thường gặp và hướng khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không thể hiển thị lỗi khi offline | Error UI/font/sprite cũng nằm remote | Đưa UI fallback vào Player built-in/local |
| Init ngầm tải catalog trước UI | Chưa bật **Only update catalogs manually** | Chọn manual update, điều khiển check/update từ Menu |
| Check lỗi nhưng game cho vào | Chỉ kiểm `Result.Count==0` | Kiểm `Status` trước, không nuốt lỗi |
| Catalog update success nhưng scene mất | Chưa tải bundle hoặc sai key/catalog | Resolve từng address, download dependencies, preload |
| Download size 0 là bật Open | Dùng size thay toàn bộ readiness | Dùng catalog/schema/keys/download/data/scene gates |
| Web tải lại dù cache IndexedDB có | `GetDownloadSizeAsync` khác trên WebGL | Dùng browser Network + WebGL cache check |
| Asset key `arena_rules` mất nhưng không fail | `LoadResourceLocationsAsync` success với empty list | Kiểm `Result.Count` |
| Tải hai lần khi người chơi spam Retry | Không có state/busy/generation | One active attempt, Retry sau settle |
| Cancel rồi 2 giây sau tự vào Arena | Late callback vẫn bật Ready/LoadScene | Revoke generation và kiểm sau yield |
| UI đứng khi tải | `WaitForCompletion` trên main thread | Coroutine/yield hoặc async phù hợp target |
| Addressables requests bị treo trong update | `UpdateCatalogs` chặn các request khác | Update ở Menu trước khi load remote content |
| Prefab/material của bản cũ vẫn đang giữ | Content update giữa gameplay, stale handles | Unload/release theo lifetime, update trước load |
| Lỗi CRC lặp lại | Bundle corrupt/cache/CDN inconsistency | Xác minh checksum/hash/CDN, cache repair có kiểm soát |
| 403 signed CDN URL liên tục | Credential hết hạn hoặc URL bị cache | Refresh quyền/URL, không retry vô hạn |
| CORS lỗi trên Web nhưng Android OK | Browser security/content headers | Kiểm Access-Control-Allow-Origin, MIME, HTTPS |
| Android báo hết storage | Bundle nén/giải nén/cache cần thêm dung lượng | Storage budget/consent/error UI |
| Scene load success nhưng màn đen | Scene active/UI/camera/script initialization | SetActiveScene, profiler/log, test scene lifecycle |
| Content schema mới nhưng Player cũ crash | Chưa có compatibility gate | Manifest schema version + Player update |
| Chuyển Single làm mất Menu khi lỗi | Loading unload scene cũ | Dùng Additive và chỉ ẩn Menu sau success |
| `Release` scene ngay sau load | Quản lý sai scene lifetime | Giữ scene handle và `UnloadSceneAsync` lúc thoát |
| Cache wipe làm người dùng phải tải lại toàn bộ | Dùng `Caching.ClearCache` bừa bãi | Dọn cache theo key/version và có consent |
| CDN chỉ upload catalog mới, bundle chưa có | Deployment không atomic | Upload bundle trước, publish catalog/hash sau |

## 17. Tổng kết và tài liệu Unity chính thức

**Màn lỗi tải catalog cần tồn tại độc lập với catalog đang lỗi.** Cơ chế mở Arena đúng được thiết kế theo các bước có thể kiểm tra:

1. Giữ **Boot/MainMenu/Error/Retry UI local** trong Player; khi thất bại không bỏ người chơi ở màn trống.
2. Bật **manual catalog update** nếu cần điều khiển từng trạng thái lỗi và thời điểm cập nhật.
3. Chỉ xem `CheckForCatalogUpdates` và `UpdateCatalogs` là kiểm/sửa **locator**, không phải bằng chứng bundle đã tải.
4. Dùng manifest/schema, verify **từng required key**, `GetDownloadSizeAsync` và `DownloadDependenciesAsync`.
5. Preload dữ liệu trọng yếu với `LoadAssetAsync<T>`, giữ/release handles đúng lifetime, rồi mới bật **Open**.
6. Load Arena bằng **Additive** và chỉ ẩn Menu sau thành công; mọi failure/Cancel/late result phải để lại đường quay về.
7. Test trên Player thật với offline, CDN 404/403/CORS, CRC, thiếu storage, cache và schema không tương thích; không chỉ test Editor Use Asset Database.
8. Dùng build/content revision và nhật ký an toàn để kiểm rollout/rollback, không xóa cache toàn bộ như biện pháp mặc định.

### Tài liệu Unity chính thức

- [Addressables 2.9 — InitializeAsync và các tùy chọn update catalog khi khởi tạo](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/InitializeAsync.html)
- [Addressables 2.9 — CheckForCatalogUpdates API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.CheckForCatalogUpdates.html)
- [Addressables 2.9 — Check và Update catalog bằng script](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/content-update-builds-check.html)
- [Addressables 2.9 — Manage content catalogs](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/LoadContentCatalogAsync.html)
- [Addressables 2.9 — Remote catalog, hash và AssetBundles distribution](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/remote-content-intro.html)
- [Addressables 2.9 — Pre-download remote content, GetDownloadSize, WebGL cache caveat](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/remote-content-predownload.html)
- [Addressables 2.9 — DownloadDependenciesAsync API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.DownloadDependenciesAsync.html)
- [Addressables 2.9 — LoadResourceLocationsAsync API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.LoadResourceLocationsAsync.html)
- [Addressables 2.9 — LoadSceneAsync API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.LoadSceneAsync.html)
- [Addressables 2.9 — UnloadSceneAsync API](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.UnloadSceneAsync.html)
- [Addressables 2.9 — Addressables initialization and content update builds](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/ContentUpdateWorkflow.html)
- [Addressables 2.9 — AsyncOperationHandle/DownloadStatus](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.ResourceManagement.AsyncOperations.AsyncOperationHandle.html)
