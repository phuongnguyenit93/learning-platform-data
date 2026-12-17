# Đo dung lượng tải lại và kiểm tra handle còn giữ tài nguyên cũ sau khi rời màn

Một trò chơi Unity phát hành thêm một gói hình ảnh nhân vật qua **Addressables**. Người chơi đã tải gói cũ, cập nhật content catalog, trở lại màn chọn nhân vật rồi ngạc nhiên vì vẫn phải tải hàng chục MiB. Sau khi thoát màn, ảnh nhân vật cũ không còn hiển thị nhưng **AssetBundle và texture vẫn chiếm bộ nhớ**. Đây là hai vấn đề liên quan nhưng không giống nhau: **dung lượng tải lại phụ thuộc catalog/bundle/cache**, còn **thời điểm giải phóng khỏi RAM phụ thuộc handle, reference count, AssetBundle dependencies và lifetime GameObject**.

Bài thuộc chương **Cập nhật Addressables** của **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject, Prefab, lập trình hành vi với C#/MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta dựng thí nghiệm có **content version A/B**, đo số byte Addressables cho rằng cần tải, đo đường tải thật, đóng màn có/không có thao tác đang chạy, và kiểm **handle/dependency của nội dung cũ** trong Addressables Profiler.

**Giới hạn:** Các API, UI Package Manager và cấu trúc content update có thể đổi giữa Addressables 1.21, 2.x và 3.x. Ví dụ mã sử dụng những API phổ biến `GetDownloadSizeAsync`, `DownloadDependenciesAsync`, `CheckForCatalogUpdates`, `UpdateCatalogs`, `LoadAssetAsync`, `Release`. Trước khi copy mã vào dự án hãy đối chiếu package cài thực tế. Tất cả kích thước và ngưỡng trong bảng lab là **giá trị tự đặt để minh họa**, **không phải kết quả benchmark đã chạy**.

> **Điểm cốt lõi:** `GetDownloadSizeAsync` báo **số byte Addressables dự kiến cần tải theo catalog và cache hiện tại**; nó **không** phải byte thực tế đã truyền trên mạng. `Addressables.Release` hạ **reference count**; việc ref-count về 0 **không** bảo đảm tổng bộ nhớ hệ điều hành giảm tức thì, đặc biệt khi AssetBundle vẫn được dependency khác giữ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **remote catalog**, **AssetBundle trên CDN**, **disk cache**, **loaded AssetBundle**, **asset/Prefab instances** và **AsyncOperationHandle**.
2. Tạo hai phiên bản nội dung đúng **Content Update workflow** để file không đổi được sử dụng lại thay vì tải lại toàn bộ.
3. Dùng `GetDownloadSizeAsync` đo **download-needed bytes**, `DownloadDependenciesAsync` để preload và `GetDownloadStatus` theo dõi tiến độ.
4. Đọc số liệu **MiB vs MB**, tỷ lệ giảm dung lượng tải và phân biệt ước tính với **HTTP/CDN/network bytes**.
5. Nêu đúng điều kiện chạy `CheckForCatalogUpdates`/`UpdateCatalogs` và vì sao **mid-session catalog update** cần quản lý nội dung đã tải.
6. Phân biệt **Unique Bundle IDs** (cho phép song song bundle cũ/mới trong tình huống phù hợp) với hậu quả **bản build lớn hơn và dùng thêm bộ nhớ**.
7. Xây component **sở hữu handle theo vòng đời màn**: không instantiate sau khi rời màn, không double release, không để callback cũ làm hiện asset lỗi phiên bản.
8. Dùng **Addressables Profiler** để đối chiếu cột **Handles/ref count, status, AssetBundle dependencies** trước và sau khi đóng màn.
9. Hiểu vì sao **disk cache còn** không chứng minh **memory leak**, và vì sao **Release không làm resident memory giảm ngay**.
10. Thiết kế ma trận thử **warm/cold cache, update A→B, late callback, retry, offline, shared dependencies và reconnect UI**, có số liệu và tiêu chí PASS.

## 2. Bốn tầng cần quan sát riêng

```mermaid
flowchart TD
    C["Remote catalog + hash<br/>asset keys / bundle locations"]
    D["CDN / hosting<br/>compressed AssetBundle bytes"]
    K["Device disk cache<br/>downloaded bundle versions"]
    B["Runtime loaded AssetBundles<br/>reference counts"]
    A["Loaded assets / instances<br/>Textures, Meshes, Prefabs"]
    H["AsyncOperationHandle owners<br/>screens / managers / pools"]
    C --> D --> K --> B --> A
    H --> B
    H --> A
```

| Tầng | Câu hỏi | Phép đo/công cụ |
| --- | --- | --- |
| **Catalog** | Key `hero-card` trỏ bundle **phiên bản nào** sau update? | Build content report, remote catalog/hash, catalog version trong log. |
| **Download/cache** | Có bao nhiêu byte **cần tải theo cache** và thực tế đã lấy bao nhiêu qua mạng? | `GetDownloadSizeAsync`, `GetDownloadStatus`, CDN/network recorder. |
| **Bundle/runtime** | Bundle cũ còn active? Còn owner hoặc shared dependency nào? | Addressables Profiler **Handles/Status**, dependency tree, instrumentation ownership. |
| **Memory thực tế** | Texture/Mesh/Native Memory/Managed Memory có còn resident? | Unity Memory Profiler, platform memory tool, Player Profiler. |

**Trường hợp 1:** `GetDownloadSizeAsync` trả **0** nhưng Addressables Profiler còn **2 handles** cho một bundle: bundle đã có trên disk cache, vẫn được một hoặc nhiều màn/hệ thống giữ ở runtime. Đây không phải lỗi đếm byte.

**Trường hợp 2:** số handles về **0** nhưng Memory Profiler vẫn thấy một phần memory: Addressables quản lý **reference counts**, còn Unity có thể chưa giải phóng asset cho tới khi **cả AssetBundle không còn reference**; allocator/cache và GPU driver cũng không nhất thiết trả RAM ngay.

**Trường hợp 3:** sau update catalog, `GetDownloadSizeAsync` báo **18 MiB** dù người dùng đã tải v1: bundle v2 có **hash/URL mới**, cache v1 không thay thế bundle mới. Điều này không tự chứng minh tải “thừa”.

### 2.1. Ba đơn vị thường bị lẫn

- **Bytes**: kết quả `GetDownloadSizeAsync` là **số nguyên `long` theo byte**.
- **MiB**: `bytes / 1.048.576` (2^20) là đơn vị nhị phân, thường dùng trong tooling.
- **MB**: `bytes / 1.000.000` là đơn vị thập phân; không dùng lẫn vào cùng bảng nếu muốn so chính xác.

Công thức tỷ lệ giảm dung lượng **so hai kịch bản có cùng bộ dữ liệu cần dùng**:

\[
\text{Tiết kiệm tải lại (\%)} =
\frac{\text{Full download bytes} - \text{Incremental download bytes}}
{\text{Full download bytes}} \times 100\%.
\]

**Không** trừ `GetDownloadSizeAsync` trước và sau preload rồi gọi đó là “số bytes mạng đã tải thực tế”: giá trị có thể giảm do **cache**, trong khi HTTP retries, catalog/hash, headers, proxy hoặc preload từ nguồn khác làm lưu lượng thật khác.

## 3. Chuẩn bị hai phiên bản nội dung có khả năng so sánh

Để phép đo có ý nghĩa, cần **một Player build cố định** tương thích với **hai phiên bản remote content**. Thay toàn bộ binary Player giữa A và B có thể làm thay cache, code, AssetBundle packing và download baseline, khiến kết quả khó quy nguyên nhân.

### 3.1. Sơ đồ assets thực hành

```text
Assets/
└── ContentLab/
    ├── HeroCard.prefab             <-- Addressable key: hero-card
    │   └── Sprite + Material refs
    ├── HeroCardV2Source.png        <-- dùng thay đổi source texture v2
    ├── SharedBackground.prefab     <-- Addressable key: bg-shared
    └── AudioTheme.wav              <-- Addressable key: theme-audio

Scenes/
├── Lobby
└── HeroPreview                   <-- open / close màn xem nhân vật

Addressables Groups:
├── RemoteHero                    <-- thay đổi giữa v1, v2
├── RemoteShared                  <-- giữ nguyên
└── RemoteAudio                   <-- giữ nguyên
```

**Lưu ý về dependency duplication:** asset tham chiếu **chung** có thể bị bundle hóa theo quy tắc group/packing. Nếu mỗi group chứa bản copy dependency riêng, đổi asset nhỏ có thể làm nhiều bundle thay đổi. Chạy **Analyze/Build Layout Report** để xác định vị trí bundle và phụ thuộc thật, không chỉ nhìn thư mục trong Unity.

### 3.2. Build v1 (mốc gốc)

1. Cài package **Addressables** thích hợp qua Package Manager. Mở **Window > Asset Management > Addressables > Groups**.
2. Thiết lập Profile/Group **Remote Build Path** và **Remote Load Path** trỏ đúng staging/CDN thử nghiệm; bật **Build Remote Catalog**.
3. Chọn Update Restriction cho nhóm remote theo chính sách (ví dụ **Cannot Change Post Release** cho nội dung hạn chế đổi, hoặc **Can Change Post Release** khi nhóm chấp nhận rebuild bundle theo chiến lược riêng). Đọc ý nghĩa theo package version.
4. Chọn **Build > New Build > Default Build Script** (hoặc menu build tương ứng package). Tạo Player v1 từ project đó.
5. **Lưu bản `addressables_content_state.bin` của Player v1** ở artifact store có version và backup; file này là dữ kiện quan trọng cho **Update a Previous Build**. Đừng lấy state file của v2/v3 ngẫu nhiên để cập nhật build gốc v1.
6. Ghi lại **Build Layout Report**, catalog/hash và tên/bundle sizes. Tải một lần toàn bộ nhóm nội dung liên quan trên Player v1 để có baseline warm cache.
7. Publish **bundles trước**, xác minh URL/checksum, rồi mới publish catalog/hash phù hợp môi trường nhằm tránh Player nhận catalog trỏ vào bundle chưa có.

**Không để các package content update đang ở staging ghi đè production CDN paths** khi đo; dùng URL/namespace có version riêng, chỉ chuyển pointer catalog/hash khi gói được xác nhận. Immutable bundle URLs/hash giúp tránh lỗi cache/CDN và rollback thiếu artifact.

### 3.3. Build v2 — chỉ sửa nhóm Hero

1. Giữ **Player v1** (cùng code và Addressables initialization/config) để đo remote content update.
2. Sửa source texture/material chỉ thuộc **RemoteHero**; kiểm **GUID/Address** còn đúng.
3. Trong Addressables Groups chạy **Check for Content Update Restrictions** nếu workflow/version dùng, rồi **Build > Update a Previous Build**.
4. Chỉ tới **`addressables_content_state.bin` của Player v1**; lưu artifact output và build layout riêng cho update v2.
5. So bundle hashes/sizes của v1 và v2: bundle nào không đổi phải được tái sử dụng khi cache đã có; bundle đổi cần tải mới. Nếu do dependency/packing thay đổi làm phát sinh bundle ngoài dự kiến, báo rõ.
6. Publish v2 lên **staging CDN**, dùng Player v1 cập nhật catalog ở thời điểm được kiểm soát và tải gói mới.
7. Chỉ đẩy production khi đã kiểm đúng **download delta, memory, handle release, màn hình mới, nền tảng và mạng yếu**.

**Content update workflow không phù hợp mọi nền tảng**: console/PC store với hệ patch riêng, hoặc nền tảng không cho remote content update, có thể yêu cầu **full content rebuild/store update**. Kiểm chính sách nền tảng/host; không áp cơ chế tải catalog ngoài lên nơi bị cấm.

### 3.4. Vì sao một sửa đổi nhỏ vẫn gây redownload lớn?

| Nguyên nhân | Dấu hiệu | Hướng kiểm |
| --- | --- | --- |
| Bundle packing **Pack Together** gom nhiều assets vào một bundle. | Đổi một texture làm hash cả bundle lớn thay đổi. | Build Layout, chia groups/packing theo tần suất update. |
| Shared dependency bị đưa vào nhiều bundle hoặc đổi import settings. | Nhiều bundle references/rebuilt. | Analyze duplicate dependencies, AssetDatabase GUID/importer changes. |
| Đổi Group settings, compression, Internal Asset Naming Mode hoặc naming hashes. | Nhiều hashes đổi dù asset ít thay đổi. | Diff Addressables settings/config + layout build. |
| Dùng **New Build** thay vì **Update a Previous Build**. | Player tải nhiều remote bundles tưởng như mới. | Xem `addressables_content_state.bin` base và workflow. |
| Bật **Unique Bundle IDs** trên pipeline cần update mid-session. | Nhiều referencing bundles bị rebuild. | Xem content update build settings và mục 6. |
| Remote catalog/hash URL không nhất quán CDN. | Catalog mới nhưng bundles chưa sẵn, 404 hoặc tải lại. | CDN headers/ETag/cache, publish order và rollback plan. |
| Clear cache hoặc app reinstall trước mỗi lần đo. | Warm-cache scenario biến thành cold-cache. | Kiểm cache state và run ID, không so không cùng điều kiện. |

## 4. Kịch bản đo định lượng: tải lần đầu, warm cache và patch

Bài đặt **ba bundle remote** có kích thước **minh họa sau compression**:

| Nhóm | Bundle v1 | Kích thước ví dụ | Tình trạng ở v2 |
| --- | --- | ---: | --- |
| Hero | `hero_v1` | **18 MiB** | Đổi source, bundle v2 cũng giả định **18 MiB**. |
| Shared | `shared_v1` | **32 MiB** | Không đổi hash/URL. |
| Audio | `audio_v1` | **10 MiB** | Không đổi hash/URL. |
| **Tổng** |  | **60 MiB** | Chỉ Hero phải redownload trong scenario đã cache đủ v1. |

**Các số này là dữ kiện bài tập**; build thật hiếm khi tạo đúng số byte tròn. Nếu v2 Hero có kích thước khác v1, phải lấy **bytes của v2 thực** khi tính.

| Lượt đo | Cache đầu lượt | Catalog đang áp | Dự kiến `GetDownloadSizeAsync` cho cả nhóm | Ý nghĩa |
| --- | --- | --- | ---: | --- |
| **R0** | Trống hoặc chưa có 3 bundles | v1 | **60 MiB** | Cold-download baseline. |
| **R1** | Đã tải đủ v1 | v1 | **0 MiB** | Warm cache, không cần tải lại v1. |
| **R2** | Đã tải v1, vừa cập nhật catalog | v2 | **18 MiB** | Chỉ Hero v2 mới; Shared/Audio từ cache. |
| **R3** | Sau khi preload thành công Hero v2 | v2 | **0 MiB** | Warm cache v2 theo keys đang xét. |
| **R4** | Cache trống ở thiết bị khác | v2 | **60 MiB** | Cold v2, không được so như patch từ v1. |

Tỷ lệ tiết kiệm giữa **full v2 60 MiB** và **incremental v2 18 MiB**:

\[
\frac{60-18}{60}\times 100\% = 70\%.
\]

Điều này **chỉ đúng nếu** Shared/Audio đã có đúng cache và không bị rebuild, Hero v2 thực dài 18 MiB. Nếu Build Layout cho thấy các bundle rebuild hoặc size khác, **tính lại từ dữ liệu thật**.

### 4.1. Ghi rõ điều kiện để không làm sai phép đo

Một run cần lưu **playerBuildId, catalogVersion, packageVersion, device/OS, network type, cacheState, runId, assetKey/label, expectedBytes, downloadedBytes, durationMs, outcome**. `runId` phải khác giữa R0–R4; không dùng số thứ tự frame như ID bền vững.

- **Cold cache** chỉ trên thiết bị/test app đã chủ động chuẩn bị, có xác nhận dữ liệu cache đã bị dọn; **không xóa toàn bộ cache của người chơi production** để thử.
- **Warm cache** chỉ có ý nghĩa khi **cùng keys/dependencies**, cùng catalog và cache được xác nhận. `GetDownloadSizeAsync==0` không nghĩa toàn bộ game đã có mọi gói khác.
- Nếu có nhiều Addressables labels trùng dependency, **đo tổng từ một key/label set duy nhất**, không cộng từng `GetDownloadSizeAsync` (có thể double count bundle chung).
- **Bytes mạng thật** nên đối chiếu CDN logs, HTTP response bodies/transport counters hoặc proxy trong test; cần phân biệt **catalog/hash requests, retries, TLS/headers, bundle payload**.
- Một số CDN/OS có cache ngoài phạm vi Addressables. Đây là lý do **giá trị Addressables predicted không tự bằng cellular data usage**.

## 5. API đo dung lượng: dùng theo đúng ngữ nghĩa

| API | Trả về/đo gì | Sai lầm thường gặp |
| --- | --- | --- |
| `Addressables.GetDownloadSizeAsync(key)` | `AsyncOperationHandle<long>` chứa **bytes cần download** cho key/dependencies theo catalogs/cache. | Gọi kết quả là bytes đã tải thực. |
| `Addressables.DownloadDependenciesAsync(key)` | Operation bảo đảm dependencies cần thiết đã có trên máy khi thành công. | Giữ operation handle suốt phiên sau khi xong, hoặc không Release. |
| `handle.GetDownloadStatus()` | `DownloadedBytes`, `TotalBytes`, `Percent` cho operation cùng dependencies. | Coi mọi byte ở đây là payload HTTP duy nhất/không trùng giữa operations. |
| `CheckForCatalogUpdates(false)` | Danh sách **catalog locator IDs** cần update; handle giữ cho caller release. | Hiểu nhầm thành danh sách bundles changed. |
| `UpdateCatalogs(ids, false)` | Cập nhật catalogs/locators; cần Release operation handle. | Gọi giữa lúc asset cũ đang active mà không kiểm bundle ID collisions. |
| `Addressables.Release(handle)` | Giảm reference count handle đã sở hữu. | Hiểu là xóa cả disk cache và trả toàn bộ RAM ngay. |
| `Addressables.ClearDependencyCacheAsync` | Dọn cache bundles của keys được chỉ định. | Dùng như phương pháp chuẩn “giải phóng RAM” hoặc xóa cache bừa bãi. |

**Lưu ý về handle tự giải phóng:** nhiều API có tham số `autoReleaseHandle`. Nếu cần đọc `Status`/`Result` **sau khi operation hoàn tất**, dùng `autoReleaseHandle=false` rồi **tự Release sau khi đọc**. Một handle được auto-released có thể không còn hợp lệ khi bạn cố lấy result.

### 5.1. Lỗi chia đôi tiến trình không đúng

Nếu log sau update:
- `GetDownloadSizeAsync("hero-card") = 18 MiB`;
- `DownloadDependenciesAsync("hero-card")` hoàn tất;
- `GetDownloadSizeAsync("hero-card") = 0`;

thì có thể nói **Addressables không còn cần download dependencies cho key đó theo cache hiện hành**. Để nói **người dùng thực sự tốn 18 MiB dữ liệu mạng**, cần đo luồng tải thật; kiểm retries, catalog/hash và HTTP response. `DownloadStatus.DownloadedBytes` cung cấp tiến độ operation, nhưng không thay số đếm byte vật lý của networking stack.

## 6. Update catalog giữa phiên: xử lý old/new bundles và handles

Một **remote catalog mới** đổi mapping của key sang bundle v2 **không tự thay thế asset/Prefab mà Client đã instantiate từ v1**. Đối tượng v1 có thể vẫn được giữ qua:
- `LoadAssetAsync` handle chưa Release;
- `InstantiateAsync` instance chưa `ReleaseInstance`;
- Addressable Scene/`LoadSceneAsync` chưa `UnloadSceneAsync`;
- một singleton/pool/manager lưu reference hoặc giữ dependency;
- asset khác chia sẻ cùng AssetBundle.

**Quan trọng:** gọi `UpdateCatalogs` khi bundle cũ **đang loaded** có thể gặp **internal AssetBundle ID conflicts**. Unity khuyến nghị một trong hai chiến lược:

1. **Cập nhật tại ranh giới an toàn** như Lobby/khởi động, sau khi các hệ thống **đã Release old content** và không còn load operation liên quan.
2. Dùng **Unique Bundle IDs** khi thiết kế bắt buộc tải v2 song song v1 trong cùng runtime. Đổi lại **nhiều referencing bundles phải rebuild, download update lớn hơn và memory có thể tăng** do bundle cũ chưa unload.

**Bài này chọn chiến lược 1 làm đường mặc định**: đóng màn và đợi owner handles về 0 rồi mới cập nhật catalog. Chiến lược 2 được kiểm trong một **ca stress có kiểm soát**, không dùng làm giải pháp mặc định cho memory leak.

### 6.1. Trình tự an toàn trước khi cập nhật

```mermaid
flowchart TD
    L["Lobby: request content update"]
    O{"All registered content owners<br/>fully released?"}
    W["Wait / ask user to close screens"]
    C["CheckForCatalogUpdates"]
    N{"Changed catalog IDs?"}
    U["UpdateCatalogs<br/>blocks other Addressables ops"]
    S["GetDownloadSizeAsync on updated keys"]
    D["DownloadDependenciesAsync<br/>progress"]
    V["Reopen screen and load v2"]
    L --> O
    O -->|"No"| W --> O
    O -->|"Yes"| C --> N
    N -->|"No"| S
    N -->|"Yes"| U --> S
    S --> D --> V
```

- `UpdateCatalogs` **chặn các Addressables requests khác trong thời gian nó chạy**; đặt ở màn loading/Lobby và hiển thị UI phù hợp.
- Nếu Content Update được tự kiểm lúc **Addressables.InitializeAsync**, đừng vừa auto-update vừa manual-update mà không hiểu thứ tự; với thí nghiệm manual, chọn **Only update catalogs manually** theo phiên bản package.
- `CheckForCatalogUpdates`/`UpdateCatalogs` có thể báo lỗi offline, timeout, CDN version không có; cần đường giữ **catalog/content cũ còn khả dụng** nếu game cho phép, hoặc thông báo không thể cập nhật.
- Dù mọi owner do bài tạo đã Release, **một hệ thống ngoài registry** như pool/audio/scene additively loaded vẫn có thể giữ bundle. **Kế toán owner phải phủ hết hệ thống** trước khi coi màn an toàn.
- `autoCleanBundleCache=true` trong overload tương ứng có thể dọn bundle cache **không còn được catalog tham chiếu**, nhưng đây là **disk cache cleanup**, **không phải nút fix memory leak**; chỉ dùng khi cân nhắc offline fallback/rollback và package version hỗ trợ.

## 7. Thiết kế Scene và hai phiên bản content để thực hành

```text
ContentDeltaLab
├── Bootstrap
│   ├── ContentCatalogGate             (mục 8)
│   └── DownloadSizeProbe              (mục 9)
├── LobbyCanvas
│   ├── CheckCatalogButton
│   ├── MeasureAndPreloadButton
│   ├── EstimatedMiBLabel
│   └── ConnectionStatusLabel
└── PreviewScreen                       (tắt khi đang ở Lobby)
    ├── HeroCardSlot
    ├── OwnedPrefabScreen              (mục 10)
    ├── OpenButton
    └── LeaveButton
```

Cần cài Addressables, build remote content và tạo **Prefab Addressable `hero-card`** (một `GameObject` với SpriteRenderer hoặc UI Image), một nhãn nhóm `content-lab-all` gồm các key cần đo. `ContentCatalogGate` chỉ được gọi từ **Lobby khi `OwnedPrefabScreen` đã đóng**, còn `DownloadSizeProbe` chỉ chạy khi không có catalog update đang thực hiện.

### 7.1. Chuỗi thử nghiệm tối thiểu

1. **A/v1:** chạy Player v1 trên thiết bị sạch, đo `content-lab-all` và preload; ghi R0 (cold) và R1 (warm).
2. **Build v2:** thay asset trong RemoteHero, tạo update từ `addressables_content_state.bin` đúng của v1, publish lên staging.
3. **Về Lobby:** đóng PreviewScreen, quan sát Addressables Profiler handles (đặc biệt Hero v1), rồi gọi `CheckForCatalogUpdates`/`UpdateCatalogs`.
4. **B/v2:** đo `GetDownloadSizeAsync` trước preload (R2), preload, đo lại (R3).
5. **Mở preview:** kiểm prefab hiển thị **nội dung mới**; đóng màn và quan sát handles/dependency; so memory snapshots.
6. **Thiết bị cold v2 khác:** không có v1 cache, đo R4 để có mẫu số full download.
7. **Race test:** mở màn, nhấn Back khi tải chưa hoàn tất, sau đó để network callback về; không được instantiate asset cũ.
8. **Stress:** đổi màn 20–50 lượt, kiểm số handles **không tăng đơn điệu**, memory sau quãng settle không tăng liên tục vì owner handles.

## 8. Code 1 — `ContentCatalogGate.cs`: chặn cập nhật khi còn owner

Tạo `Assets/Scripts/ContentLab/ContentCatalogGate.cs`. Mã dùng coroutine và **không tự chạy update lúc `Awake`**. Nó kiểm các owner được đăng ký, làm update catalog bằng handle chưa auto-release rồi giải phóng ngay sau khi đọc. Component chỉ là **gate cho bài lab**, không phải giao dịch atomic trên tất cả dịch vụ.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class ContentCatalogGate : MonoBehaviour
{
    [SerializeField] private OwnedPrefabScreen[] screenOwners;
    private bool busy;

    public bool Busy => busy;

    // Gắn vào Button chỉ khi Lobby đang active.
    public void RefreshCatalogAtLobby()
    {
        if (!busy)
            StartCoroutine(RefreshRoutine());
    }

    private IEnumerator RefreshRoutine()
    {
        if (!AllOwnersReleased())
        {
            Debug.LogWarning(
                "Content update blocked: a screen still owns a handle.");
            yield break;
        }

        busy = true;

        // Chúng ta cần đọc Result, nên autoRelease=false.
        var check = Addressables.CheckForCatalogUpdates(false);
        yield return check;

        if (check.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogWarning("Catalog check failed.");
            Addressables.Release(check);
            busy = false;
            yield break;
        }

        List<string> ids = check.Result == null
            ? new List<string>()
            : new List<string>(check.Result);
        Addressables.Release(check);

        // Không đồng thời chạy preload/new asset loads.
        if (ids.Count == 0)
        {
            Debug.Log("CATALOG_UP_TO_DATE");
            busy = false;
            yield break;
        }

        // Precondition có thể thay đổi khi coroutine yield.
        if (!AllOwnersReleased())
        {
            Debug.LogWarning(
                "A screen opened during catalog check; postpone update.");
            busy = false;
            yield break;
        }

        var update = Addressables.UpdateCatalogs(ids, false);
        yield return update;

        bool ok = update.Status == AsyncOperationStatus.Succeeded;
        Addressables.Release(update);

        Debug.Log(ok
            ? "CATALOG_UPDATE_OK changedCatalogs=" + ids.Count
            : "CATALOG_UPDATE_FAILED");
        busy = false;
    }

    private bool AllOwnersReleased()
    {
        if (screenOwners == null)
            return true;

        foreach (var owner in screenOwners)
            if (owner != null && !owner.IsFullyReleased)
                return false;

        return true;
    }
}
```

**Giới hạn cố ý của lab:**

- Chỉ kiểm những `screenOwners` được gán trong Inspector; **pool, audio manager, scene loader, pending download, asset references khác vẫn có thể giữ nội dung cũ**.
- `busy` ngăn hai lần refresh catalog **trong cùng component**, nhưng **không ngăn** script khác gọi `Addressables.LoadAssetAsync` trong lúc refresh. Production cần **một coordinator/service owner toàn cục** khóa entry points của content API.
- Check + Update là các **asynchronous operations**; nếu một hệ thống khác mở màn sau check và trước/during update, lab không có locking xuyên hệ. Để thí nghiệm ổn định, **khóa nút Open/Preload** khi `Busy=true` hoặc thiết kế shared gate có acquire/release.
- Nếu Addressables đã được khởi tạo và tự cập nhật catalog ở startup, manual check có thể không thấy catalog mới. Bật **Only update catalogs manually** khi chạy thí nghiệm theo version.
- Không nhận `CATALOG_UPDATE_OK` làm bằng chứng đã tải toàn bộ asset bundles mới: **catalog update chỉ đổi locations**, việc tải dependencies được đo riêng ở mục 9.

## 9. Code 2 — `DownloadSizeProbe.cs`: đo trước/sau preload và tiến độ

Mã dưới đây thực hiện một lần đo cho **label `content-lab-all`**, in số byte cần tải **trước**, theo dõi `GetDownloadStatus` trong lúc `DownloadDependenciesAsync`, rồi kiểm **số byte còn cần tải sau**. Nó **không gọi trực tiếp CDN/proxy**, nên chỉ đo theo logic Addressables. Dữ liệu mạng thật cần một bộ đo bên ngoài.

Tạo `Assets/Scripts/ContentLab/DownloadSizeProbe.cs`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class DownloadSizeProbe : MonoBehaviour
{
    [SerializeField] private string groupLabel = "content-lab-all";
    [SerializeField] private ContentCatalogGate catalogGate;

    private bool busy;
    private int nextRunId;

    public void StartMeasurement()
    {
        if (busy || (catalogGate != null && catalogGate.Busy))
            return;

        StartCoroutine(MeasureAndPreload());
    }

    private IEnumerator MeasureAndPreload()
    {
        busy = true;
        int runId = ++nextRunId;
        double started = Time.realtimeSinceStartupAsDouble;

        var beforeHandle =
            Addressables.GetDownloadSizeAsync(groupLabel);
        yield return beforeHandle;

        if (beforeHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogWarning("SIZE_ERROR run=" + runId);
            Addressables.Release(beforeHandle);
            busy = false;
            yield break;
        }

        long expectedBefore = beforeHandle.Result;
        Addressables.Release(beforeHandle);

        Debug.Log("DOWNLOAD_EXPECTED_BEFORE run=" + runId +
                  " bytes=" + expectedBefore +
                  " mib=" + Mib(expectedBefore));

        var download = Addressables.DownloadDependenciesAsync(
            groupLabel, false);

        double nextLogAt = 0;
        while (!download.IsDone)
        {
            double now = Time.realtimeSinceStartupAsDouble;
            if (now >= nextLogAt)
            {
                var progress = download.GetDownloadStatus();
                Debug.Log("DOWNLOAD_PROGRESS run=" + runId +
                          " downloaded=" + progress.DownloadedBytes +
                          " total=" + progress.TotalBytes +
                          " percent=" + progress.Percent);
                nextLogAt = now + 1.0; // Chỉ log mỗi ~1 giây.
            }
            yield return null;
        }

        // Đọc status TRƯỚC khi release operation handle.
        var finalProgress = download.GetDownloadStatus();
        bool succeeded =
            download.Status == AsyncOperationStatus.Succeeded;

        double elapsedMs =
            (Time.realtimeSinceStartupAsDouble - started) * 1000.0;

        Debug.Log("DOWNLOAD_FINISHED run=" + runId +
                  " success=" + succeeded +
                  " reportedBytes=" + finalProgress.DownloadedBytes +
                  " elapsedMs=" + elapsedMs);

        Addressables.Release(download);
        if (!succeeded)
        {
            // Retry phải tạo lượt đo/attempt rõ ràng.
            busy = false;
            yield break;
        }

        var afterHandle =
            Addressables.GetDownloadSizeAsync(groupLabel);
        yield return afterHandle;

        if (afterHandle.Status == AsyncOperationStatus.Succeeded)
            Debug.Log("DOWNLOAD_EXPECTED_AFTER run=" + runId +
                      " bytes=" + afterHandle.Result);
        else
            Debug.LogWarning("SIZE_AFTER_ERROR run=" + runId);

        Addressables.Release(afterHandle);
        busy = false;
    }

    private static double Mib(long bytes)
    {
        return bytes / (1024.0 * 1024.0);
    }
}
```

### 9.1. Đọc kết quả và giới hạn đo

- `DOWNLOAD_EXPECTED_BEFORE` phải là số byte **cần tải theo catalog/cache của key/label** ở thời điểm gọi; trước cập nhật catalog có thể **0**, sau cập nhật mới là **18 MiB**.
- `DOWNLOAD_PROGRESS` dùng `GetDownloadStatus`, **không dùng `PercentComplete` để đại diện tỷ lệ bytes**. `PercentComplete` có thể tính số operation con hoàn thành, mỗi operation có kích thước khác nhau.
- `DOWNLOAD_FINISHED.reportedBytes` là **số byte theo download operation/dependencies**, **không mặc nhiên** bằng tổng network interface bytes hoặc CDN billing. Nếu callback tải trùng key từ một manager khác, phải ngăn hai operation đua nhau làm sai thí nghiệm.
- `DOWNLOAD_EXPECTED_AFTER` **0** ở tình huống preload đầy đủ và không có mutation catalog mới. Nếu còn khác 0, kiểm status, remote host, cache write, key dependencies và event khác đang xóa cache.
- `elapsedMs` ở trên bao gồm **lấy size, tải dependencies, coroutine scheduling**, không phải thuần network download duration. Khi phân tích hiệu năng, dùng timestamps riêng cho từng bước.
- `StartMeasurement` phải chạy trên GameObject **không bị destroy hoặc SetActive(false)** trong lúc coroutine đang sở hữu operation handles. Nếu bị dừng giữa `yield`, cleanup có thể không chạy. Production cần service bền vững với `try/finally`/callback ownership hoặc một `MonoBehaviour` persistent có quy tắc teardown rõ.
- Muốn so R0–R4, cần lưu **run IDs gắn build/catalog/cache state** vào log trên thiết bị thật. `nextRunId` trong ví dụ chỉ là số đếm trong process, **không toàn cục hoặc ổn định qua restart**.

### 9.2. Đo băng thông thực bằng cách nào?

Để xác minh **redownload bytes thật**, cấu hình môi trường test có thể dùng:

- **CDN/server access logs** có request path/AssetBundle hash, HTTP status 200/206/304, response body bytes, retries; lưu theo test build và phiên, tránh chứa credentials.
- **Proxy có quyền sử dụng** hoặc capture trên thiết bị thử, tách Bundle URL khỏi catalog/hash/auth requests, phân biệt HTTP body compressed với overhead giao thức.
- **OS/app network counters** nếu có API phù hợp: ghi delta trong khoảng tải, lưu ý còn background traffic và uploads khác.
- **Addressables Build Layout Report**: đối chiếu bundle v1/v2 tên/hash/size; đây là **planned content bytes**, không phải tất cả bytes thực truyền.

Trong báo cáo, đặt **ba cột riêng**: `expectedDownloadBytes`, `operationReportedBytes` và `observedNetworkBytes`. Không cộng `DownloadedBytes` từ nhiều operation chung dependency vì có thể **đếm lặp**.

## 10. Code 3 — `OwnedPrefabScreen.cs`: giữ một handle, rời màn là giải phóng

Đây là phần quan trọng thứ hai của chủ đề. Một màn xem nhân vật tải Prefab bằng `LoadAssetAsync<GameObject>`, tạo instance bằng `UnityEngine.Object.Instantiate`, và **sở hữu một handle** trong suốt lúc Prefab còn dùng. Khi rời màn:

- Đánh dấu session/epoch hiện tại **không còn hợp lệ**.
- Hủy instance đã tạo.
- Release đúng **một lần** handle của Prefab đã thành công.
- Nếu đang chờ async load, **không Instantiate khi callback tới muộn**; callback tự Release handle.
- Không dùng `Resources.UnloadUnusedAssets` trong mỗi nút Back để che lỗi quản lý owner.

Tạo `Assets/Scripts/ContentLab/OwnedPrefabScreen.cs`:

```csharp
using System;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class OwnedPrefabScreen : MonoBehaviour
{
    [SerializeField] private string prefabAddress = "hero-card";
    [SerializeField] private Transform contentRoot;

    private AsyncOperationHandle<GameObject> pendingHandle;
    private AsyncOperationHandle<GameObject> loadedHandle;
    private GameObject liveInstance;

    private bool pending;
    private bool loaded;
    private bool opened;
    private int epoch;

    public bool IsFullyReleased => !pending && !loaded;

    // Gọi từ nút mở khi GameObject vẫn active.
    public void Open()
    {
        if (!isActiveAndEnabled || pending || loaded)
            return;

        opened = true;
        int ownerEpoch = ++epoch;

        try
        {
            pendingHandle =
                Addressables.LoadAssetAsync<GameObject>(
                    prefabAddress);
            pending = true;

            Debug.Log("HANDLE_ACQUIRE_PENDING addr=" +
                      prefabAddress + " epoch=" + ownerEpoch);

            pendingHandle.Completed += op =>
                OnLoadCompleted(op, ownerEpoch);
        }
        catch (Exception)
        {
            opened = false;
            pending = false;
            Debug.LogWarning("LOAD_START_FAILED");
        }
    }

    private void OnLoadCompleted(
        AsyncOperationHandle<GameObject> handle,
        int ownerEpoch)
    {
        pending = false;

        // Close()/OnDisable() invalidates ownerEpoch.
        // Không truy cập transform nếu screen đã đóng.
        if (!opened || ownerEpoch != epoch ||
            handle.Status != AsyncOperationStatus.Succeeded ||
            handle.Result == null)
        {
            Addressables.Release(handle);
            Debug.Log("HANDLE_RELEASE_STALE_OR_FAILED epoch=" +
                      ownerEpoch);
            return;
        }

        try
        {
            Transform parent = contentRoot != null
                ? contentRoot : transform;

            // Normal Instantiate does NOT increase
            // the Addressables reference count.
            liveInstance = Instantiate(handle.Result, parent);

            // Giữ handle tới lúc Destroy instance.
            loadedHandle = handle;
            loaded = true;

            Debug.Log("HANDLE_OWNED_ACTIVE epoch=" +
                      ownerEpoch);
        }
        catch (Exception)
        {
            if (liveInstance != null)
                Destroy(liveInstance);

            liveInstance = null;
            Addressables.Release(handle);
            Debug.LogWarning("INSTANTIATE_FAILED_RELEASED");
        }
    }

    public void Leave()
    {
        opened = false;
        epoch++; // Làm mọi callback của epoch cũ stale.

        if (liveInstance != null)
        {
            Destroy(liveInstance);
            liveInstance = null;
        }

        if (loaded)
        {
            Addressables.Release(loadedHandle);
            loaded = false;
            Debug.Log("HANDLE_RELEASE_OLD_PREFAB");
        }

        // Pending operation chưa được hủy thực sự.
        // OnLoadCompleted sẽ Release sau khi xong.
    }

    private void OnDisable()
    {
        Leave();
    }

    private void OnDestroy()
    {
        Leave(); // Idempotent: không double-release.
    }
}
```

### 10.1. Vì sao mã giữ `loadedHandle` cho tới khi rời màn?

`Addressables.LoadAssetAsync` tăng reference count cho asset/bundle dependency; `Instantiate(handle.Result)` thông thường **không tự tăng Addressables reference count**. Nếu Release ngay sau Instantiate, prefab instance có thể vẫn dùng Texture/Mesh/Material từ bundle mà Addressables tưởng không còn owner. **Đúng hơn:** giữ handle trong suốt lifetime instance do màn quản lý; khi đóng thì Destroy instance và Release handle.

**Phân biệt API khác:**

| Cách tạo | Ai giữ handle? | Khi kết thúc |
| --- | --- | --- |
| `LoadAssetAsync<T>` rồi `Instantiate(asset)` | Caller giữ **load handle**; Unity Instantiate không tự tăng Addressables refcount. | Destroy instance, Release load handle khi không còn instance nào cần. |
| `Addressables.InstantiateAsync(key)` | Addressables quản lý **instance operation**; caller giữ instance/handle. | `Addressables.ReleaseInstance(instanceOrHandle)` theo API/trackHandle đã dùng. |
| `Addressables.LoadSceneAsync(key)` | Scene loader/manager giữ scene handle theo lifecycle. | `Addressables.UnloadSceneAsync` hoặc quy tắc scene unload tương ứng. |
| `AssetReference.LoadAssetAsync` | Owner quản lý handle theo `AssetReference` contract. | `AssetReference.ReleaseAsset` hoặc Release handle tương ứng, tránh song song hai cách release. |
| `DownloadDependenciesAsync` | Chỉ operation tải/caching; **không phải** Prefab owner. | Release download operation khi đã đọc status. |

### 10.2. Callback đến sau khi rời màn

Giả sử:
- `t=0`: mở Preview, gọi `LoadAssetAsync("hero-card")`, `epoch=1`.
- `t=0,5 s`: người chơi bấm Back, `Leave()` làm `epoch=2`, đánh dấu `opened=false`.
- `t=2 s`: download hoàn tất, `OnLoadCompleted(..., 1)` được gọi.

Điều kiện `ownerEpoch != epoch` **đúng**, nên script **Release handle**, **không Instantiate**, không đưa Prefab cũ vào Scene khác. Đây là **chặn callback muộn ở tầng quyền sở hữu**, khác với xóa cache.

**Cảnh báo về `Open` khi pending chưa xong:** script từ chối mở lượt mới cho tới khi callback cũ hoàn tất, nhờ vậy không có hai loads cùng sửa `pending`. UI nên hiển thị trạng thái “Đang hủy lượt cũ”, sau khi xong mới cho mở. Production có thể cho tải song song, nhưng mỗi operation cần **record/epoch/handle riêng**, không dùng một biến pending chung.

**Bản thân `Addressables.LoadAssetAsync` không được “Cancel” hoàn toàn chỉ vì rời màn.** Nếu mạng vẫn truyền bundle, callback sau đó vẫn phải cleanup. `Leave` không Release pending handle ngay vì callback đang sở hữu trách nhiệm cleanup; nếu vừa Release ngay vừa Release khi callback về sẽ **double-release**.

### 10.3. Test khi đối tượng MonoBehaviour bị destroy

`OnDestroy` gọi `Leave` và để callback `Completed` đã đăng ký giữ trách nhiệm release pending khi operation xong. Trong C#, delegate có thể giữ managed instance của component dù Unity object native đã bị destroy; code kiểm `opened=false` trước khi truy cập `transform`, nên nhánh stale chỉ gọi `Addressables.Release(handle)` và log. Trong sản phẩm với màn/scene lifecycle phức tạp, nên đưa registry pending operations vào **một service sống lâu hơn Scene** để cleanup không phụ thuộc behavior đã hủy.

**Nếu một nhiều UI panel cùng dùng Prefab:** không giao quyền Release cho panel A trong khi panel B vẫn dùng asset qua handle của A. Mỗi owner có handle hợp lệ hoặc có một shared asset service với reference counting riêng; tránh “service cache giữ vĩnh viễn” không có quy tắc eviction.

## 11. Kiểm bằng Addressables Profiler: handles cũ còn vì ai?

Addressables có **Profiler module** cho phép xem bundles, assets, scene/catalog và **status/handles/refs**. Với Addressables 1.22, mở **Window > Analysis > Profiler**, trong **Profiler Modules** chọn **Addressable Assets**. Để xem chi tiết, cần môi trường Editor/package hỗ trợ và **Debug Build Layout/build report** phù hợp bản build; trong một số nhánh cũ giao diện là **Addressable Event Viewer** với option **Send Profiler Events**. Luôn kiểm theo package đang dùng.

### 11.1. Các cột quan trọng

| Cột/tín hiệu | Cách đọc | Hiểu sai thường gặp |
| --- | --- | --- |
| **Name** | Tên group, bundle, address hoặc asset path. | Không phải lúc nào tên giống file trong Project window. |
| **Handles** | Số Addressables handles đang giữ nội dung; tương đương một phần ref-count. | Không phải số GameObject trực tiếp trong Scene. |
| **Status = Active** | Bundle/asset đang loaded và in use. | Không chứng minh tất cả refs đến từ màn đang xem. |
| **Status = Released** | Không còn active handle; content **có thể vẫn resident**. | Không đồng nghĩa AssetBundle đã bị unload hết. |
| **Source = Cache** | Bundle được load từ disk cache. | Không có nghĩa asset đang giữ trong RAM trước khi load. |
| **Source = Download** | Bundle chưa có cache, đã tải qua mạng. | Không tự bằng số byte thực truyền ở adapter khác. |
| **Refs By / Refs To** | Phụ thuộc vào/bị phụ thuộc bởi bundle/asset khác. | Chỉ nhìn row Hero mà bỏ quên bundle shared. |

**Refcount theo đường tham chiếu:** một bundle có thể vẫn active vì **AudioManager**, một additive Scene, một Prefab pool hoặc asset khác giữ shared dependency — **không phải do PreviewScreen leak**. Lọc đúng **bundle v1** và mở dependency tree để biết owner nào còn sống.

### 11.2. Chụp snapshot theo những mốc nào?

| Mốc | Thao tác | Điều kiểm |
| --- | --- | --- |
| **P0** | Mở Player v1, trước load Hero. | Hero v1 chưa active, cache state đã ghi. |
| **P1** | Mở Preview v1. | Có handle asset/bundle Hero, possibly shared refs. |
| **P2** | Rời Preview v1; đợi pending callback nếu có. | Script owner `IsFullyReleased=true`; handles do owner tạo phải giảm về 0. |
| **P3** | Về Lobby, update catalog v2 sau khi P2 PASS. | Không có bundle ID collision; catalog mapping v2. |
| **P4** | Preload + mở Preview v2. | Bundle Hero v2 được dùng; UI hiển thị source mới. |
| **P5** | Rời Preview v2. | Handles của screen v2 giảm; các refs còn lại có owner được giải thích. |

Không yêu cầu “total memory bằng P0 ngay tại P2” làm điều kiện tuyệt đối. AssetBundle chỉ unload sau khi **tất cả ref-count liên quan** phù hợp, Unity MemoryAllocator/GPU cache có thể giữ reserved memory; cần quan sát Memory Profiler snapshots hoặc dùng thời gian settle thống nhất trước khi so.

### 11.3. Dương tính giả và âm tính giả khi đo

- **Profiler = Released nhưng native memory vẫn cao**: có thể do AssetBundle còn dependency khác, renderer/texture refs ngoài hệ Addressables, Unity allocator hoặc GPU memory; phải đào sâu.
- **Profiler = Active sau khi rời màn**: có thể thật sự leak, nhưng cũng có **owner khác có chủ đích**. Cần đối chiếu code path, Scene, pool và reference provenance.
- **Memory giảm nhưng handle vẫn giữ**: OS/driver có thể trim ở chỗ khác, không có nghĩa handle đã Release đúng.
- **Disk cache vẫn chứa v1** sau khi hết handle: đó là cơ chế tăng tốc tải, không có nghĩa v1 đang dùng RAM.
- **Update với Unique Bundle IDs**: old v1 và new v2 có thể cùng active vì game vẫn giữ old handle; đây có thể là **tồn tại đồng thời có chủ đích**, nhưng phải có chính sách transition/release.

## 12. Thí nghiệm có kiểm soát: giữ handle cũ và quan sát v1/v2

Chạy **hai ca riêng**, không dùng dữ liệu trạng thái sót từ ca trước:

**Ca A — đường an toàn/khuyến nghị:**
1. Tải Hero v1, ghi P1.
2. Rời màn, đợi pending hoàn tất, P2 phải có owner handles = 0.
3. Update catalog ở Lobby, preload v2, mở Hero v2.
4. Ghi P4/P5; kiểm không còn references từ màn cũ và không tăng handles sau 20 lượt Open/Leave.

**Ca B — cố tình giữ old handle để chứng minh nguyên nhân:**
1. Trên **test build riêng**, bật **Unique Bundle IDs** và chấp nhận chi phí rebuild/bộ nhớ đã đo (hoặc sử dụng cơ chế content version isolation tương thích).
2. Tải Hero v1 vào một **owner thử nghiệm có quản lý**; lưu handle và **cố ý chưa Release**, ghi trạng thái.
3. Update catalog và load Hero v2 **chỉ khi pipeline/version cho phép đồng tồn tại**, ghi Profiler bundles v1/v2, memory và số byte tải. Không áp thao tác này lên game đang dùng mà **chưa cấu hình Bundle IDs**.
4. Release **cả handle v1/v2**, phá các instances liên quan, đợi state settle; so ref-count và memory.
5. Kết luận: **có handle giữ tài nguyên cũ** nếu owner còn giữ v1, không phải một bug chỉ của CDN hay hash cache.

**Cấm dùng dọn cache thay thế Release**: `ClearDependencyCacheAsync` chỉ nhắm disk cache cho dependencies; đang giữ handle/runtime bundle thì việc xóa cache không buộc unload asset khỏi RAM. Ngược lại `Release` không xóa remote bundle khỏi disk cache; sau khi rời màn, mở lại có thể **0 bytes mạng** và vẫn phải load texture từ disk vào RAM.

## 13. Tiêu chí nghiệm thu đo lường: byte, handle, memory và thời gian

| KPI | Đơn vị | Cách lấy | PASS ví dụ |
| --- | --- | --- | --- |
| `downloadNeededBefore` | bytes | `GetDownloadSizeAsync` ngay sau catalog v2. | So với Build Layout của changed bundles (18 MiB scenario). |
| `downloadNeededAfter` | bytes | `GetDownloadSizeAsync` sau preload thành công. | 0 cho đúng label/catalog/cache. |
| `reportedDownloadBytes` | bytes | `GetDownloadStatus().DownloadedBytes`. | Có số hợp lý; không gọi là network ground truth. |
| `observedNetworkBytes` | bytes | Proxy/CDN/network counters của test. | Ghi riêng catalog/hash/retries/payload. |
| `redownloadSavingPct` | % | `(full−incremental)/full×100`. | 70% ở giả định 60→18 MiB. |
| `ownerHandleCount` | count | `OwnedPrefabScreen` + registry của app. | 0 sau Leave và pending complete. |
| `Bundle v1 Active` | count/status | Addressables Profiler/Refs By. | Không do màn cũ giữ khi đã rời. |
| `Used native/managed/GPU memory` | MiB | Memory Profiler và tools nền tảng. | Không tăng vô hạn qua Open/Leave; chưa đòi giảm tức thì. |
| `load/update duration` | ms | Đo đúng stage với monotonic clock. | So baseline theo device/network, không trộn load CPU với download. |

**Ngưỡng số học R2:** nếu dự kiến **18 MiB**, actual measured content **19 MiB** do bundles/các yếu tố hợp lệ, chưa thể gọi thất bại chỉ từ khác biệt 1 MiB. **Phải so Build Layout và HTTP requests**: nếu actual tải **60 MiB** vì group packing rebuild, đó là dấu hiệu nghiên cứu content update strategy, không phải “GetDownloadSize bị sai”. Nếu `GetDownloadSizeAsync=0` vì cache đã có v2, đó là **warm-run**, không thể so với cold scenario.

### 13.1. Không đánh đổi bandwidth lấy RAM mà không đo

Bật **Unique Bundle IDs** có thể làm content update an toàn hơn khi cần old/new cùng tồn tại, nhưng có **hai chi phí có thể đồng thời tăng**:
- Nhiều referencing bundles bị rebuild, khiến **downloadSize v2 tăng**.
- Old v1 và new v2 bundles cùng được load, khiến **peak memory tăng**.

Nếu thiết bị đích là điện thoại RAM thấp, một bản update “nhỏ trên CDN” nhưng cần giữ hai texture atlas lớn đồng thời vẫn có thể gây **OS kill/stutter**. Tốt nhất đo **download delta + peak RAM + content update pause time** trên đúng device tier.

## 14. Ma trận kiểm thử chấp nhận

Những ca sau dùng **Build/Content A/B có version và run ID riêng**. Không chạy cùng một ca rồi coi cache còn lại là trạng thái đầu vào của ca kế tiếp. Đối với thời gian và byte thực, dùng thiết bị Player/build có remote hosting thật, không đo bằng chế độ **Use Asset Database (Fastest)** trong Editor.

| ID | Tình huống | Kỳ vọng bắt buộc |
| --- | --- | --- |
| **U01** | Player v1, cache trống, label gồm Hero/Shared/Audio. | `GetDownloadSizeAsync` xấp xỉ tổng bundles v1; ví dụ **60 MiB**. |
| **U02** | Preload thành công v1, giữ cache, đo lại cùng label. | Bytes cần download = **0**. |
| **U03** | Update v2 chỉ đổi Hero, Shared/Audio không đổi. | Sau cập nhật catalog, cần tải **Hero v2**; ví dụ **18 MiB**, không 60. |
| **U04** | Sau khi preload Hero v2 thành công. | Size cho cùng label về **0**; không tải lại khi mở lại ngay. |
| **U05** | Thiết bị v2 mới không có v1 cache. | Cold bytes xấp xỉ tổng v2, không so như patch từ v1. |
| **U06** | Cache v1 còn nhưng CDN trả lỗi khi tải bundle v2. | Preload **Failed**, giữ/error state; không báo 0 hoặc hoàn tất giả. |
| **U07** | Hash/catalog update xong nhưng bundle URL chưa publish. | Test phát hiện 404/invalid content, rollback/publish order được điều tra. |
| **U08** | Đổi một texture nhưng quá nhiều bundles rebuild. | Build Layout xác nhận groups/dependencies gây tải lại nhiều. |
| **U09** | `CheckForCatalogUpdates` không có cập nhật. | Không gọi `UpdateCatalogs` không cần thiết; giữ cached content. |
| **U10** | Màn Preview còn giữ `loadedHandle`. | `ContentCatalogGate` từ chối update khi owner chưa release. |
| **U11** | Mở Preview, tải hoàn tất, Leave. | Destroy instance, Release đúng một handle; không giữ Hero old handle do màn. |
| **U12** | Back trong khi `LoadAssetAsync` chưa hoàn tất. | Callback muộn **không Instantiate**, Release handle một lần. |
| **U13** | Mở lại khi một pending load cũ chưa kết thúc. | Không tạo hai requests cùng ghi một biến pending; cho thử lại khi sạch. |
| **U14** | Bấm Back nhiều lần và OnDisable→OnDestroy. | Không double-release, owner vẫn clean. |
| **U15** | Load key không tồn tại. | Status Failed, Release failed operation, hiển thị fallback UI. |
| **U16** | Prefab được mở/đóng 30 lần. | Handles của màn về 0 sau mỗi lần; memory không tăng theo lượt do retain leak. |
| **U17** | Hai màn cùng dùng shared material/bundle. | Shared bundle có thể Active sau khi đóng **một** màn; xác định owner còn lại. |
| **U18** | Mỗi màn dùng `InstantiateAsync` thay vì `LoadAssetAsync`. | Gọi `ReleaseInstance` theo trackHandle/instance contract, không trộn release. |
| **U19** | Additive Addressable Scene giữ assets cũ. | Unload Scene/scene handle đúng, không nghĩ đóng UI là unload Scene. |
| **U20** | Clear disk cache khi có loaded AssetBundle. | Không tuyên bố RAM giải phóng; kiểm runtime refs riêng. |
| **U21** | Update catalog mid-session với v1 còn active và **không Unique Bundle IDs**. | **Không áp cho production**; test phải chặn để tránh bundle ID conflict. |
| **U22** | Test mid-session có Unique Bundle IDs. | Không bundle ID collision, nhưng báo **extra rebuild/download + peak memory**. |
| **U23** | Addressables Profiler thiếu rows/details. | Kiểm build report/Debug Build Layout/mode hỗ trợ thay vì kết luận không có handles. |
| **U24** | Rời màn, profiler status Released nhưng Memory Profiler chưa giảm. | Đánh giá dependency/allocator/GC/GPU, không kết luận vội leak. |
| **U25** | Player offline, warm cache đủ bundle v2. | Có thể load từ cache; catalog update/download có thể fail theo policy, hiển thị rõ. |
| **U26** | Player chuyển wifi→mobile trong lúc tải. | Retry/byte counters có attribution rõ; không đếm operation trùng. |
| **U27** | Content update dùng build state file không khớp Player. | Pipeline báo mismatch/version; không đưa build sai lên CDN. |
| **U28** | Build release target Android/PC, Editor Asset Database vẫn đúng. | Chạy lại trên Player/remote hosting, không coi Asset Database mode chứng minh download. |

### 14.1. Bằng chứng nên lưu cho mỗi lượt

```json
{
  "runId": "R2-warm-v1-to-v2",
  "playerBuildId": "lab-player-v1",
  "catalogVersion": "content-v2",
  "cacheState": "v1-bundles-present",
  "addressLabel": "content-lab-all",
  "expectedDownloadBytes": 18874368,
  "operationReportedBytes": 18874368,
  "observedNetworkBytes": null,
  "ownerHandlesAfterLeave": 0,
  "profilerBundleStatus": "released-or-owned-by-other",
  "outcome": "measured"
}
```

Đây là **JSON report mô phỏng**; `18.874.368 bytes = 18 MiB`. `observedNetworkBytes=null` nghĩa là **chưa đo networking**, tuyệt đối không gán bằng expected để báo đã kiểm. `ownerHandlesAfterLeave=0` chỉ là **kết quả giả định của ca đã release đúng**, không tự phản ánh tất cả hệ thống.

**Khi đo release thật**, thêm build target, device model/OS, package Addressables version, CI artifact ID, bundle hashes, connection type, test start/end, known retries và **Memory Profiler screenshot/diff**.

## 15. Troubleshooting: phân biệt tải lại do content và giữ lại do handle

| Hiện tượng | Khả năng cần kiểm | Hướng xác minh |
| --- | --- | --- |
| `GetDownloadSizeAsync` về **0** ngay khi mong 18 MiB. | Catalog chưa update, v2 đã cached, key sai, auto catalog update lúc startup. | In catalog IDs/version, kiểm URL/hash và cacheState. |
| Sau sửa một asset, size gần bằng full 60 MiB. | Rebuilt bundles ngoài ý muốn, group Pack Together, Unique Bundle IDs. | Diff build layouts/hashes/dependencies. |
| Preload hoàn tất, đo lại vẫn cần tải. | Lỗi cache write, manifest/cat mismatch, dependencies thay đổi liên tục, operation fail. | Kiểm Status, CDN, key group, disk/OS storage. |
| Download progress dừng ở 95%. | Một sub-operation/IO/deserialize đang chạy, không nhất thiết còn 5% bytes mạng. | `GetDownloadStatus`, operation tree và network logs. |
| `PercentComplete` nhanh hơn progress bytes. | Nó tính hoàn tất các sub-operations, không theo trọng số byte. | Dùng `GetDownloadStatus().Percent` cho payload progress. |
| HTTP thực tải nhiều hơn `GetDownloadSizeAsync`. | Catalog/hash, retries, headers, downloads khác, proxy/OS overhead. | Phân loại URL/request/status/body bytes. |
| Không cần tải lại nhưng vẫn thấy texture trong RAM. | Cached asset/bundle đang loaded hoặc allocator chưa trả RAM. | Addressables Profiler + Memory Profiler, không xóa disk cache mù quáng. |
| Preview đóng nhưng Hero bundle Active. | Owner quên Release, pending callback, shared dependency, pool hoặc additive scene. | Handles/Refs By, log ACQUIRE/RELEASE và owner registry. |
| Preview đã Close, Prefab vẫn xuất hiện vài giây sau. | Async callback đến muộn không check epoch/opened. | Chặn callback stale, chỉ Instantiate khi owner hợp lệ. |
| Crash/invalid handle khi bấm Back hai lần. | Double Release hoặc hai component cùng sở hữu handle. | One-owner rule, idempotent Leave, handle validity. |
| Model/texture bị missing sau khi Instantiate. | `LoadAssetAsync` handle đã Release quá sớm. | Giữ handle trong lifetime instance hoặc dùng `InstantiateAsync` đúng cách. |
| `ReleaseInstance` trả false. | Object không tạo bởi tracked `InstantiateAsync`, sai instance/handle. | So cách tạo/trackHandle và release API tương ứng. |
| Active bundle cũ, new bundle báo ID collision. | Catalog update khi v1 vẫn loaded, Unique Bundle IDs không phù hợp. | Update ở Lobby sau Release hoặc thiết kế Unique Bundle IDs có trade-off. |
| Memory tăng ở ca Unique Bundle IDs. | Old/new bundles cùng loaded hoặc shared refs chưa dọn. | Profiler bundle versions + peak memory; Release old owners. |
| Addressables Profiler không hiển thị tên bundle. | Thiếu Debug Build Layout/report tương ứng hoặc không hỗ trợ mode. | Kiểm Project Editor prefs + build reports/mode package. |
| Rời Scene nhưng old audio vẫn nghe. | AudioSource/persistent singleton sống ngoài Scene, load handle giữ sound. | Service ownership và explicit unload/release theo vòng đời. |
| `ClearDependencyCacheAsync` không giải quyết memory. | Nó dọn cache ở disk, không hủy live owner refs. | Release handles trước, Memory Profiler đo sau. |
| Sau khi xóa cache, lần sau phải tải nhiều hơn. | Vừa bỏ cache bundle còn dùng lần sau. | Dùng cache eviction policy đúng, không clear indiscriminately. |
| Build v2 báo bundle missing trên CDN. | Catalog/hash được publish trước bundle hoặc stale CDN. | Kiểm publish order, immutable URLs, invalidation/rollback. |
| Đo Editor thấy 0 bytes dù Player phải tải. | Mode Use Asset Database thay vì Use Existing Build/remote. | Test trên Player build thật và remote staging. |

### 15.1. Một quy trình điều tra ngắn

1. **Chốt build/catalog/cache state** trước, để không so các lượt khác điều kiện.
2. Kiểm **Bundle Layout/hashes** xem v2 đổi những bundle nào.
3. Ghi **GetDownloadSizeAsync** trước/after, success/failure và download status; tách **network actual** nếu có.
4. Xem **Addressables Profiler Handles/Refs By** ở P1/P2/P4/P5.
5. Nếu còn Active, tìm **owner thực**: màn, Scene, pool, audio, shared dependency hoặc pending callback.
6. Nếu handles 0 mà RAM vẫn cao, dùng **Memory Profiler** so native/managed/GPU allocations sau quãng settle.
7. Sửa nguyên nhân **đúng tầng**: packing/CDN, content update ordering, lifecycle ownership hoặc memory budget. Không dùng xóa cache như giải pháp chung.

## 16. Unit tests cho phép tính và phép chặn callback

Hai phép tính thuần C# giúp tránh sai kết luận trong report. Mã dưới đây độc lập Addressables, đặt trong `Assets/Scripts/ContentLab/ContentDeltaMetrics.cs`:

```csharp
using System;

public static class ContentDeltaMetrics
{
    public const long BytesPerMiB = 1024L * 1024L;

    public static double ToMiB(long bytes)
    {
        if (bytes < 0)
            throw new ArgumentOutOfRangeException(nameof(bytes));
        return bytes / (double)BytesPerMiB;
    }

    public static double SavedPercent(
        long fullBytes, long incrementalBytes)
    {
        if (fullBytes <= 0 ||
            incrementalBytes < 0)
            throw new ArgumentOutOfRangeException();

        return 100.0 * (fullBytes - incrementalBytes) /
               fullBytes;
    }

    public static bool IsStale(
        int callbackEpoch, int currentEpoch,
        bool ownerStillOpen)
    {
        return !ownerStillOpen ||
               callbackEpoch != currentEpoch;
    }
}
```

`IsStale` dùng cùng logic với `OwnedPrefabScreen` nhưng dưới dạng pure function để test dễ dàng; trong production có thể gọi trực tiếp helper thay vì viết lại expression. NUnit Edit Mode tests:

```csharp
using NUnit.Framework;

public sealed class ContentDeltaMetricsTests
{
    [Test]
    public void Cold60Incremental18_Saves70Percent()
    {
        long full = 60 * ContentDeltaMetrics.BytesPerMiB;
        long delta = 18 * ContentDeltaMetrics.BytesPerMiB;

        Assert.AreEqual(60.0,
            ContentDeltaMetrics.ToMiB(full), 0.000001);
        Assert.AreEqual(70.0,
            ContentDeltaMetrics.SavedPercent(full, delta),
            0.000001);
    }

    [Test]
    public void EmptyDownloadCanBeWarmCache()
    {
        long full = 60 * ContentDeltaMetrics.BytesPerMiB;
        Assert.AreEqual(100.0,
            ContentDeltaMetrics.SavedPercent(full, 0),
            0.000001);
    }

    [Test]
    public void WrongEpochOrClosedScreenIsStale()
    {
        Assert.IsTrue(
            ContentDeltaMetrics.IsStale(1, 2, false));
        Assert.IsTrue(
            ContentDeltaMetrics.IsStale(1, 1, false));
        Assert.IsFalse(
            ContentDeltaMetrics.IsStale(3, 3, true));
    }

    [Test]
    public void InvalidFullSizeIsRejected()
    {
        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => ContentDeltaMetrics.SavedPercent(0, 5));
    }
}
```

**Giới hạn:** unit tests này xác nhận số học và logic stale đơn giản, **không** tải một bundle, không chạy `UpdateCatalogs`, không kiểm lifetime của AssetBundle trên Android. Điều kiện nghiệm thu thực chất vẫn là **Play Mode/integration test với content build thật và Memory/Addressables Profiler**.

### 16.1. Tự động hóa acceptance theo từng lớp

| Lớp | Có thể tự động kiểm | Cần kiểm trực tiếp |
| --- | --- | --- |
| **Pure C# / NUnit** | MiB/bytes, saved%, stale epoch, dedup run IDs. | Không suy có CDN hay Unity runtime. |
| **Edit Mode Addressables build** | Bundle layout diff, changed hashes, content_state file, naming rules. | Không chứng minh bytes thực tải qua mạng. |
| **Play Mode Use Existing Build** | Load/Release, pending callback, memory graph trong Editor. | Timing/caching có thể khác Player thiết bị thật. |
| **Player Android/iOS/PC** | `GetDownloadSizeAsync`, DownloadStatus, CDN requests, memory snapshot. | Phải kiểm quyền SDK/profiling và điều kiện mạng/cache. |
| **CI remote staging** | Publish order, missing bundle 404, basic update compatibility. | Lỗi cache/thermal/low storage thực vẫn cần device lab. |

## 17. Bài tập tự kiểm tra

Các tình huống **độc lập**; tất cả con số MiB là giả định của lab. Tự trả lời trước khi đọc phần đối chiếu.

### Bài 1 — Chọn phép đo đúng

Bạn thấy `GetDownloadSizeAsync("hero-card") = 18 MiB`. Có thể thông báo với nhóm rằng “người dùng chắc chắn đã tốn 18 MiB dữ liệu di động” không? Cần thêm bằng chứng gì?

### Bài 2 — Warm và cold cache

Thiết bị A đã tải tất cả bundles v1 (18 + 32 + 10 MiB), thiết bị B chưa có cache. Sau v2 chỉ Hero đổi, dự kiến A cần tải bao nhiêu, B cần tải bao nhiêu (giả sử bundle sizes v2 không đổi)?

### Bài 3 — Phần trăm tiết kiệm

Full download 60 MiB, patch 18 MiB. Tính tỷ lệ giảm byte phải tải, nêu rõ mẫu số.

### Bài 4 — Release và disk cache

Sau khi đóng PreviewScreen, handles của Hero giảm về 0 nhưng lần mở sau không phải download. Đây có nhất thiết là lỗi RAM leak không? Vì sao?

### Bài 5 — Release nhưng memory không giảm

`Addressables.Release` đã gọi cho Hero, status = Released nhưng Memory Profiler vẫn thấy texture có footprint. Nêu hai nguyên nhân có thể, và bước kiểm tiếp theo.

### Bài 6 — Stale callback

Màn mở ở epoch 4, user bấm Back tăng lên epoch 5, callback `LoadAssetAsync` của epoch 4 đến muộn. Script có nên Instantiate asset không? Ai Release handle?

### Bài 7 — Mid-session update

Bạn đang giữ Hero v1 handle và muốn gọi `UpdateCatalogs` để load v2. Vì sao có thể gặp bundle ID collision? Có những hướng xử lý nào, và trade-off?

### Bài 8 — Đo nhầm do nhiều labels

Nhóm đo `GetDownloadSizeAsync("hero")` = 18 MiB và `GetDownloadSizeAsync("shared")` = 32 MiB rồi cộng; hai labels cùng tham chiếu một bundle 10 MiB đã cache. Cộng riêng các phép đo có luôn cho số chính xác của tập hợp không?

### Bài 9 — Content update build

Một dev sửa một texture trong Hero nhưng dùng **New Build** rồi xuất bản toàn bộ catalog/bundles, khiến mọi người tải lại gần 60 MiB. Cần kiểm build artifact nào và quy trình nào để chỉ cập nhật bundle đổi?

### Bài 10 — Rời màn và memory lifecycle

Màn Prefab tạo bằng `Addressables.InstantiateAsync`, nhưng code chỉ gọi `Destroy(gameObject)` và không `ReleaseInstance`. Hậu quả gì? Có thể dùng `ClearDependencyCacheAsync` làm “sửa nhanh” không?

### Tự đối chiếu

1. **Bài 1:** Chưa thể. 18 MiB là **download-needed estimate theo catalog/cache**, chưa chắc byte mạng thực. Dùng CDN/network capture/proxy và logs retries/catalog/hash.
2. **Bài 2:** A **18 MiB** (Hero v2; Shared và Audio từ cache); B **60 MiB** nếu chưa có bất kỳ bundle v2/các dependency nào và sizes như giả định.
3. **Bài 3:** `(60−18)/60×100%=70%`. Mẫu số là **full download 60 MiB** của cùng tập nội dung.
4. **Bài 4:** Không. Bundle v2 có thể vẫn nằm **disk cache**, nên download cần **0** trong khi runtime handles và RAM là vấn đề khác.
5. **Bài 5:** Shared dependency/bundle còn owner hoặc Unity/native/graphics allocator chưa trả reserved memory ngay. Kiểm **Refs By + Addressables Profiler + Memory Profiler** sau quãng settle.
6. **Bài 6:** **Không Instantiate** vì callback epoch 4 khác epoch 5. Callback sở hữu **pending handle** phải Release đúng một lần; nút Back không release cả lần hai.
7. **Bài 7:** Bundle nội bộ cũ/mới có thể trùng ID. **Release toàn bộ content cũ rồi update tại Lobby** là đường mặc định; hoặc **Unique Bundle IDs** nếu cần đồng tồn tại, chấp nhận rebuild/download/memory overhead.
8. **Bài 8:** Không luôn. Labels/dependencies chung có thể bị double-count hoặc cache state thay đổi. Đo một **tập keys/label gộp** trong một operation với điều kiện cố định.
9. **Bài 9:** Kiểm **`addressables_content_state.bin` của original Player build**, Build Layout/hashes và **Update a Previous Build / Content Update workflow**; kiểm dependency packing và publish.
10. **Bài 10:** Instance/operation reference count có thể vẫn active vì thiếu release theo **`InstantiateAsync` ownership**; dùng `Addressables.ReleaseInstance` đúng. **ClearDependencyCacheAsync** dọn disk cache, không thay việc Release live object.

## 18. Checklist, tài liệu Unity và tổng kết

### 18.1. Checklist trước khi đưa content update lên production

- [ ] Có **Player build ID, catalog/content version, Addressables package version và build layout** của cả v1/v2.
- [ ] `addressables_content_state.bin` được lưu đúng **original Player build** và dùng khi Update a Previous Build.
- [ ] **Remote catalog/hash** được publish sau khi bundles cần thiết đã tồn tại, có kiểm staging/rollback và immutable paths.
- [ ] Đã phân biệt **cold download, warm cache, incremental patch** trên cùng tập keys/dependencies.
- [ ] Số byte trong `GetDownloadSizeAsync` được ghi là **needed bytes theo cache**, không gắn nhãn bytes mạng thật.
- [ ] Đã đo `GetDownloadStatus`, success/failure, retries, catalog/hash/CDN transfer tách nhau.
- [ ] Không cộng nhiều label sizes khi có shared bundles nếu chưa loại trừ double count.
- [ ] Đã so **Build Layout/hashes/group packing**, tránh rebuild toàn bộ bundles vì thay đổi nhỏ.
- [ ] `CheckForCatalogUpdates` và `UpdateCatalogs` chạy ở điểm an toàn, xử lý status và Release operation handles.
- [ ] **Không tự update mid-session khi còn bundles cũ** nếu chưa có chiến lược Bundle IDs/lifetime rõ.
- [ ] Unique Bundle IDs được đánh giá **download delta + peak RAM + build cost**, không bật chỉ để “sửa leak”.
- [ ] Mỗi `LoadAssetAsync` có **owner handle + Release** khi asset và instances không còn dùng.
- [ ] `InstantiateAsync`/`LoadSceneAsync`/`AssetReference` được Release theo **đúng API/lifetime** của chúng.
- [ ] Back/OnDisable/OnDestroy **invalidate epoch**, không instantiate sau màn đóng, không double-release.
- [ ] Đã đợi **pending callback** hoàn tất/release trước khi ghi kết quả “fully released”.
- [ ] Addressables Profiler có build report/mode phù hợp, kiểm **Handles, Refs By, Status và bundle v1/v2**.
- [ ] Memory Profiler/Player test phân biệt **RAM resident, retained handles và disk cache**, không mong Release làm giảm RAM ngay.
- [ ] Có test **offline/slow network/cache old**, CDN 404, low storage, content mismatch và retry.
- [ ] Giao thức đo có **run ID, cacheState, catalogVersion, expected/actual bytes, time và ownership snapshot**.
- [ ] Có acceptance tests cho Player trên **thiết bị đích**; không kết luận từ Editor Asset Database mode.
- [ ] Không clear cache người dùng vô tội vạ; dọn cache theo chiến lược disk quota/rollback/offline phù hợp.

### 18.2. Tài liệu Unity chính thức theo phiên bản

- [Unity Addressables 2.0 — Preload dependencies](https://docs.unity.cn/Packages/com.unity.addressables%402.0/manual/DownloadDependenciesAsync.html): `GetDownloadSizeAsync`, `DownloadDependenciesAsync`, `GetDownloadStatus`.
- [Unity Addressables 2.1 — DownloadStatus](https://docs.unity.cn/Packages/com.unity.addressables%402.1/api/UnityEngine.ResourceManagement.AsyncOperations.DownloadStatus.html): `DownloadedBytes`, `TotalBytes`, `Percent`.
- [Unity Addressables 2.0 — Manage catalogs at runtime](https://docs.unity.cn/Packages/com.unity.addressables%402.0/manual/LoadContentCatalogAsync.html): `UpdateCatalogs` blocking behavior và catalog lifecycle.
- [Unity Addressables 1.21 — Check for content updates](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/content-update-builds-check.html): `CheckForCatalogUpdates` và stale assets.
- [Unity Addressables 2.11 — UpdateCatalogs API](https://docs.unity.cn/Packages/com.unity.addressables%402.11/api/UnityEngine.AddressableAssets.Addressables.UpdateCatalogs.html): catalogs, auto-release, cache cleanup, bundle ID conflicts.
- [Unity Addressables 2.0 — Build a content update](https://docs.unity.cn/Packages/com.unity.addressables%402.0/manual/content-update-build-create.html): Update a Previous Build và content-state file.
- [Unity Addressables 3.0 — Content update build settings](https://docs.unity.cn/Packages/com.unity.addressables%403.0/manual/content-update-build-settings.html): Unique Bundle IDs trade-off.
- [Unity Addressables 2.3 — Memory management](https://docs.unity.cn/Packages/com.unity.addressables%402.3/manual/MemoryManagement.html): reference count, bundle dependencies, Release khác unload ngay.
- [Unity Addressables 1.22 — Addressables Profiler module](https://docs.unity.cn/Packages/com.unity.addressables%401.22/manual/ProfilerModule.html): Handles, Status, Refs By, Source và Debug Build Layout.
- [Unity Addressables 2.9 — Unload Addressable assets](https://docs.unity.cn/Packages/com.unity.addressables%402.9/manual/UnloadingAddressableAssets.html): release instances, assets và scenes.
- [Unity Addressables 2.0 — Download cache](https://docs.unity.cn/Packages/com.unity.addressables%402.0/manual/DownloadDependenciesAsync.html): dependency cache và `ClearDependencyCacheAsync`.

**Ghi nhớ:** **cập nhật catalog** thay đổi **nơi tìm phiên bản content**, **tải lại** phụ thuộc **bundle hashes và disk cache**, còn **giữ asset cũ trong RAM** phụ thuộc **handles/dependencies/instances**. `GetDownloadSizeAsync=0` không chứng minh màn không giữ bộ nhớ; `Release` không chứng minh user đã xóa cache; một lần preload success không chứng minh không còn old bundle.

Trong **GAME_UNITY**, quy trình đáng tin là **lưu original content state → build/update v1→v2 → so bundle hashes → đo `GetDownloadSizeAsync`/CDN bytes ở warm/cold cache → chỉ update tại ranh giới an toàn → đóng màn và Release đúng owner handles → xem Addressables Profiler + Memory Profiler → lặp lại trên thiết bị đích**. Khi cả **download delta** và **old-handle lifetime** có dữ liệu độc lập, nhóm mới có thể kết luận cập nhật thực sự tiết kiệm lưu lượng và không vô tình giữ tài nguyên cũ sau khi người chơi rời màn.




