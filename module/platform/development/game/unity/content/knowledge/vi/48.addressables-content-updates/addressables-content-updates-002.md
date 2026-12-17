# Tạo bản phát hành đầu tiên rồi lưu catalog và addressables_content_state.bin theo nền tảng

> **Chương:** Cập nhật Addressables  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một nhóm phát hành trò chơi Unity phiên bản **1.0.0** cho **Android** và **Windows x64**. Menu được đóng cùng player, nhưng trang phục và bản đồ phụ tải qua Unity Addressables từ CDN. Hai tuần sau, nhóm muốn cập nhật trang phục mà **không bắt người chơi tải lại toàn bộ app**.

Nếu chỉ lưu APK/EXE rồi xóa output content build, nhóm có thể mất **catalog, các AssetBundles và file `addressables_content_state.bin`** của bản thật sự phát hành. Một lần build lại từ source đã đổi **không thay thế** trạng thái cũ; tệ hơn, catalog mới có thể trỏ đến bundle trên CDN đã bị xóa hoặc ghi đè.

Bài này thực hiện **initial Addressables content build**, kiểm tra **local/remote catalog, file hash, AssetBundles**, lưu `addressables_content_state.bin` riêng theo target, lưu hồ sơ phiên bản và kiểm thử từ player build. Nội dung phù hợp cho quy trình đóng gói game GAME_UNITY có prefab, scene, C#, đồ họa, âm thanh và tài nguyên tải khi cần.

**Phạm vi:** tạo và lưu **baseline của lần phát hành đầu tiên**. Không chạy `Update a Previous Build` trong bài này; đó là bước sau, cần chọn đúng trạng thái của một release trước. Các tên menu/output path có thể khác theo **Unity/Addressables package version** và custom build scripts. Đường dẫn minh họa không thay thế việc kiểm tra log và output thực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Addressables groups, AssetBundles, local catalog, remote catalog, catalog hash và content-state.
2. Thiết lập local/remote groups phù hợp nội dung tải khi chơi.
3. Cấu hình Profile với `RemoteBuildPath`, `RemoteLoadPath` và Build Remote Catalog.
4. Chọn đúng **Build Target** trước khi build Addressables content.
5. Thực hiện **New Build → Default Build Script** để tạo baseline.
6. Xác minh `addressables_content_state.bin` do chính lượt build này tạo ra.
7. Lưu artifacts riêng theo **release, target, build ID và source commit**.
8. Giải thích vì sao không dùng file state Android cho Windows dù tên giống nhau.
9. Lưu catalog JSON, catalog hash và các bundle còn được client cũ tham chiếu.
10. Chứng minh provenance bằng manifest/log và integrity bằng SHA-256 riêng.
11. Triển khai remote content lên server/CDN theo thứ tự an toàn.
12. Kiểm thử trên **player thật**, không chỉ Editor Asset Database mode, và sẵn sàng cho update về sau.

## 2. Sáu thành phần cần phân biệt

```mermaid
flowchart TD
  A["Assets / Addressables Groups / Profiles"] --> B["Initial Addressables Build"]
  B --> C["Local content + catalog"]
  B --> D["Remote AssetBundles"]
  B --> E["Remote catalog JSON + hash"]
  B --> F["addressables_content_state.bin"]
  C --> G["Player build / StreamingAssets"]
  D --> H["CDN / remote host"]
  E --> H
  F --> I["Archive nội bộ theo release + platform"]
  G --> J["Thiết bị người chơi"]
  H --> J
```

| Artifact | Công dụng | Lưu ở đâu khi release? |
| --- | --- | --- |
| **Addressables Settings/Groups/Profiles** | Định nghĩa asset address, label, packing và build/load paths. | Source control tại đúng revision. |
| **Local content và catalog** | Cho player tìm nội dung cần có ngay, thường đi cùng bản cài. | Player artifact và bản ghi build. |
| **Remote catalog JSON** | Ánh xạ key/address tới locations/dependencies của remote assets. | CDN và immutable release archive. |
| **Remote catalog `.hash`** | Hỗ trợ cơ chế kiểm tra thay đổi catalog theo Addressables package. | CDN cùng catalog, archive cặp chính xác. |
| **AssetBundles** | Chứa bytes asset/dependencies được load ở runtime. | Player local hoặc CDN; archive mọi bundle đã publish. |
| **`addressables_content_state.bin`** | Snapshot build state phục vụ **content update sau này**. | **Kho nội bộ bất biến**, gắn đúng platform/player release. |

Ngoài sáu thành phần trên, luôn giữ **player build (APK/AAB/EXE/app), build log, manifest và checksums**. Không có player artifact thì khó xác nhận catalog đã lưu có thực sự đi cùng binary mà người chơi cài.

### 2.1. Local khác remote ở luồng tải

**Local group:** asset phục vụ khởi động/menu hoặc nội dung bắt buộc offline; được đưa vào player theo build pipeline. Thay dữ liệu local đã ship thường không được giải quyết chỉ bằng upload một bundle mới.

**Remote group:** asset được build vào bundles nằm ở một folder trên máy build rồi **deploy lên HTTP(S)/CDN**. Runtime tải lần đầu qua network và có thể sử dụng cache sau đó, tùy cài đặt/thiết bị.

**Remote catalog:** giúp player phát hiện và ánh xạ tới nội dung remote. Bật remote catalog không đồng nghĩa có server; cần publish đúng files để URL thực hoạt động.

**Content-state:** file phục vụ **công cụ Addressables build**, không phải file runtime player cần tải mỗi lần. Không đổi tên catalog JSON thành `.bin` hoặc upload .bin thay bundles.

### 2.2. Catalog hash khác SHA-256 archive

File `catalog*.hash` do Addressables tạo cho cơ chế quản lý catalog. SHA-256 do CI tính cho từng artifact để kiểm tra integrity **là phép kiểm độc lập**. Không giả định `.hash` phải chứa đúng SHA-256 của JSON và **không ghi đè nội dung .hash bằng một checksum tự tính**.

Một baseline đúng cần cả **catalog JSON**, **.hash** (khi remote catalog bật) và **checksum của chính hai file đó**.

### 2.3. File nào phải giữ, file nào không đủ?

Chỉ giữ catalog nhưng xóa bundles thì rollback không đầy đủ. Chỉ giữ bundles nhưng mất catalog thì không còn chắc chắn address nào trỏ file nào. Chỉ giữ `addressables_content_state.bin` mà không biết **player release/target** thì update có thể so với sai baseline.

Vì thế cả ba nhóm **metadata runtime**, **bytes assets** và **build state** phải cùng được gắn một **release identity**.

## 3. Đóng băng đầu vào cho bản phát hành đầu

### 3.1. Những giá trị bắt buộc ghi lại

Trước khi build bản 1.0.0:

- Unity Editor version và **Addressables package version**.
- Git commit/tag, `Packages/manifest.json`/lockfile và build scripts.
- Build Target (Android, StandaloneWindows64…) và kiến trúc/player settings.
- `Active Profile`: ví dụ Production.
- `Build Remote Catalog` bật/tắt.
- `RemoteBuildPath`/`RemoteLoadPath` và những profile variables đã resolve.
- Các Groups, schemas, addresses, labels, bundle packing, content update restrictions.
- Chất lượng đồ họa, texture import/graphics API nếu làm output khác theo target.
- CI build ID, build log, release candidate và người duyệt.

Một thư mục có tên `latest` chỉ thể hiện **output hiện tại**, không có nghĩa nó còn chứa bytes đã ship trong tuần trước. Archive phải được sao lưu **trước khi chạy build khác có thể ghi đè**.

### 3.2. Ví dụ cấu trúc dự án

```text
Assets/
├── Scenes/
│   └── Bootstrap.unity
├── UI/
│   └── MainMenu.prefab
├── Maps/
│   └── HarborMap.prefab
├── Cosmetics/
│   └── PilotSkin.prefab
└── Scripts/
    └── ReleaseContentSmokeTest.cs

Addressables Groups:
  BuiltInUI        local
  MapsRemote       remote
  CosmeticsRemote  remote

Example addresses:
  ui.main-menu
  maps.harbor
  cosmetics.pilot
  release.probe.remote
```

Đây chỉ là **ví dụ học tập**, không phải asset đã có sẵn. Trong project thực, cần mark asset Addressable, gán address đúng type và giữ `Bootstrap.unity` ở Scenes In Build nếu đó là scene đầu player.

### 3.3. Những điều không nên làm giữa content/player build

1. Đổi Addressables Profile từ Production sang Staging mà không tạo lại baseline.
2. Thay asset/address/labels hoặc reserialize hàng loạt scene sau khi content đã build.
3. Chạy hai job cùng xuất vào một `RemoteBuildPath`.
4. Thay Unity/Addressables version mà vẫn dùng file state trước đó không ghi chú.
5. Publish một nửa output (catalog mới nhưng bundles chưa đủ).
6. Sao chép meta/GUID từ một asset khác để sửa link lỗi.
7. Build lại nhiều candidate rồi chỉ giữ file `addressables_content_state.bin` mới nhất.

Mỗi build candidate cần **source+profile+target+artifact ID riêng**. Chỉ candidate thực sự được phát hành mới được đánh dấu `shipped baseline`.

## 4. Tổ chức Addressables Groups và Profiles

### 4.1. Chọn local và remote

Mở menu tương đương **Window → Asset Management → Addressables → Groups**, tạo Addressables Settings nếu project chưa có. Với demo:

| Group | Nội dung | Build Path | Load Path |
| --- | --- | --- | --- |
| `BuiltInUI` | Menu, icon khởi động | `LocalBuildPath` | `LocalLoadPath` |
| `MapsRemote` | Bản đồ phụ | `RemoteBuildPath` | `RemoteLoadPath` |
| `CosmeticsRemote` | Trang phục | `RemoteBuildPath` | `RemoteLoadPath` |

**Build Path** là nơi **máy build ghi file**; **Load Path** là nơi **player đọc/tải**; **Archive Path** là kho release riêng để lưu bản bất biến. Không đánh đồng ba khái niệm.

Một Profile Production có thể chứa giá trị minh họa:

```text
RemoteBuildPath:
  ServerData/[BuildTarget]

RemoteLoadPath:
  https://cdn.example.test/sky-harbor/1.0.0/[BuildTarget]
```

`cdn.example.test` không phải domain production; thay bằng URL HTTPS thật. Addressables không tự upload bundles khi bạn cấu hình `RemoteLoadPath`. Cần vận hành server/CDN và kiểm tra biến `[BuildTarget]` được resolve như mong đợi.

### 4.2. Bundle dependencies và address

- Địa chỉ không nên bị trùng không chủ ý.
- Xem các dependency của prefab, material, audio và shader để không thiếu bundle.
- Tránh đưa cùng texture vào nhiều bundles gây duplication ngoài ý muốn.
- Chọn bundle packing theo hành vi tải/unload, không nhét cả game vào một bundle lớn.
- Với remote scene, dùng `Addressables.LoadSceneAsync`; với remote prefab, `LoadAssetAsync<GameObject>`/`InstantiateAsync`.
- Kiểm tra asset trong local group không phụ thuộc remote asset trước khi xuất hiện UI fallback offline.
- Không dùng trực tiếp reference tới asset gốc trong scene test để “chứng minh” remote load path hoạt động.

### 4.3. Content Update Restriction nên được xét ngay bản đầu

Trong `Bundled Asset Group Schema`, các chính sách tương đương **Can Change Post Release** và **Cannot Change Post Release** ảnh hưởng cách Addressables xử lý nội dung đã publish khi tạo update về sau.

Với nhóm không muốn bundle baseline bị đổi, cần chọn policy phù hợp; với nhóm cập nhật thường xuyên, cân nhắc packing/update strategy. Tên setting và chi tiết content-update workflow phụ thuộc package version.

**Không coi một restriction setting là hệ thống bảo vệ file trên CDN**: bundle cũ vẫn có thể bị xóa nếu deploy job không có policy retention.

## 5. Bật và xác minh Remote Catalog

### 5.1. Quy trình

1. Mở Addressables Settings, chọn **Production Profile**.
2. Bật **Build Remote Catalog** nếu app cần tải catalog mới về sau.
3. Kiểm tra remote catalog build/load paths.
4. Kiểm tra HTTPS/domain, platform subfolder và file permissions.
5. Ghi thiết lập này vào release manifest.
6. Chạy initial content build rồi xác minh **JSON/hash** đúng lần build.

Nếu không bật từ bản đầu, không nên mặc định một app đã ship có thể tự biết catalog remote mới chỉ bằng cách bạn upload files lên CDN.

### 5.2. Catalog JSON và hash cùng phiên bản

Output có thể có dạng:

```text
catalog_<actual>.json
catalog_<actual>.hash
```

`<actual>` chỉ là placeholder. Tên file có thể có suffix version do Addressables chọn, và custom build có thể dùng quy tắc khác. **Lưu tên thật từ build output**; đừng hard-code `catalog.json` khi output là tên khác.

Để tránh thời điểm client nhận metadata mới nhưng download 404, khi deploy thường cần **bundles trước → JSON tương ứng → công bố hash/version cuối cùng** và cơ chế cache/atomic promotion phù hợp.

### 5.3. Stable URL không đồng nghĩa được ghi đè tùy ý

Có hệ thống dùng URL metadata ổn định để cập nhật catalog, nhưng các bundle cũ vẫn phải tồn tại khi player/catalog cũ còn dùng. **Kho archive nội bộ** cần immutable; endpoint CDN có thể dùng chiến lược switch metadata, song không được phá compatibility với phiên bản đã phát hành.

Nếu 1.0.0 sử dụng `https://cdn.example.test/sky-harbor/1.0.0/Android`, đừng đổi cả thư mục thành bundle Windows hoặc nội dung không tương thích chỉ vì người chơi đã nhận app.

## 6. Tạo initial Addressables content build

### 6.1. Quy trình riêng cho Android

1. Chọn **Android Build Target** trong Build Settings/Build Profiles.
2. Xác nhận module Android, architecture, texture compression và Player Settings.
3. Mở Addressables Groups/Settings, chọn **Production Profile**.
4. Rà lại local/remote groups, path variables, restrictions và Build Remote Catalog.
5. Chạy **Build → New Build → Default Build Script** hoặc initial builder tương đương.
6. Đọc build log; không bỏ qua lỗi hoặc warning ảnh hưởng nội dung.
7. Xác định local content, remote bundles, catalog JSON/hash và **addressables_content_state.bin** từ chính lần build.
8. **Lưu artifacts ngay** trước khi chạy build khác có thể ghi đè output.
9. Upload bundles/catalog lên remote host đúng cấu hình.
10. Build **player Android** từ cùng revision/settings/baseline.
11. Clean install trên thiết bị Android và thử tải remote assets.

Đối với Windows x64, phải **chuyển Build Target sang Windows64 rồi thực hiện một content build riêng**. Không đổi tên output Android thành Windows hoặc dùng bản .bin Android để thay state của Windows. iOS/WebGL/console/XR cũng cần output target tương ứng.

### 6.2. Hai kiểu build phục vụ hai mục tiêu

| Lệnh tương đương trong Addressables | Khi dùng | Dữ kiện cần có |
| --- | --- | --- |
| **New Build / Default Build Script** | Tạo nội dung cho bản phát hành gốc hoặc một full build được chủ động chốt. | Assets, groups, profile, target và builder hiện tại. |
| **Update a Previous Build** | Tạo cập nhật nội dung so với một bản đã ship. | **Content-state của previous published build** và workflow/restrictions phù hợp. |

Lần đầu chưa có previous published baseline hợp lệ. Đừng chọn bừa một file state còn trong project từ thử nghiệm trước chỉ vì file tên giống nhau.

### 6.3. Đường dẫn thực phải được đọc từ output

Những ví dụ về họ đường dẫn thường gặp:

```text
Library/com.unity.addressables/...
ServerData/<BuildTarget>/...
Assets/AddressableAssetsData/<PlatformName>/...
StreamingAssets/aa/<PlatformName>/...
```

Đây **không phải cam kết cả bốn thư mục đều tồn tại hoặc chứa mọi artifact** trên mọi Unity version. Vị trí content-state và catalogs phụ thuộc Addressables version, Profiles, group schemas và custom build scripts.

Sau build, luôn:

- Đọc log/result và đường dẫn BuildPath được resolve.
- Tìm **addressables_content_state.bin do chính lượt build tạo**, xác nhận thời điểm/job ID và target.
- Xác định catalog local cho player và remote JSON/hash nếu đã bật.
- Liệt kê bundles và dependencies ở remote output.
- Nếu file state thiếu, **dừng release để điều tra**; không tạo file rỗng hoặc sao chép từ platform khác.
- Kiểm tra liệu custom player-build pipeline có tự chạy lại Addressables content build, khiến output bị thay đổi.

### 6.4. Content build và player build phải khớp

Một kịch bản sai:

1. Build content Android từ commit A.
2. Rename Addressable hoặc đổi Profile trong commit B.
3. Build player từ B và giữ state từ A làm baseline.

Dù player có thể mở menu, đó **không phải cặp artifacts đã được xác minh**. Cần pin source/config, build content + player nhất quán và lưu build ID/checksums của đúng candidate đã ship.

## 7. Giữ addressables_content_state.bin như một snapshot

### 7.1. Tác dụng và nguyên tắc bảo quản

Content-state là kết quả của Addressables build pipeline, dùng làm đầu vào cho công cụ so sánh và build content update. Nó **khác catalog runtime** và không phải một AssetBundle để client tải.

Các quy tắc:

- Không chỉnh tay, không đổi tên JSON thành .bin, không dựng lại file từ suy đoán.
- Giữ **bản gốc thuộc player đã ship**, không phải bản gần nhất ở máy dev.
- Ghi **release, target, build ID, source commit và Profile** cùng file.
- Lưu ở kho artifacts có backup/versioning; không chỉ trong Library hoặc cache tạm của CI.
- Không dùng file Android cho Windows.
- Không để một build candidate mới ghi đè snapshot bản cũ.
- Tính checksum ngay sau copy để phát hiện file thay đổi.

### 7.2. Tình huống release candidate

Giả sử Android có ba lần build:

| Candidate | Nội dung | Kết quả |
| --- | --- | --- |
| **rc.1** | Texture/Material cũ. | QA fail, không phát hành. |
| **rc.2** | Đã sửa material, build content và player mới. | **Phát hành cho người chơi**. |
| **rc.3** | Thử một shader mới sau đó. | Chỉ internal test. |

Baseline của player 1.0.0 là **file state rc.2** cùng catalog/bundles/player rc.2. File rc.1/rc.3 có thể được giữ như artifacts thử nghiệm, nhưng không được ghi đè file rc.2 đã ship.

### 7.3. Vì sao phải lưu theo nền tảng?

| Target | Nguy cơ khác biệt | Cách lưu |
| --- | --- | --- |
| **Android** | Texture compression, platform-specific shaders/import. | 1.0.0/Android/state và bundle/catalog Android. |
| **Windows64** | Standalone graphics APIs, variants và import output. | 1.0.0/Windows64 riêng. |
| **iOS** | Xcode/iOS target, graphics/texture constraints. | 1.0.0/iOS riêng. |

Cùng tài nguyên nguồn và cùng tên filename **không đảm bảo content build output tương thích hoặc byte-identical**. Để cập nhật Android player, cần baseline **Android đã ship**.

### 7.4. Nội dung update trong tương lai dùng file nào?

Các workflow content update có thể tạo hoặc quản lý state khác theo Addressables version và loại build. Đừng áp một quy tắc tuyệt đối như **luôn lấy file mới nhất** hoặc **một file đầu tiên dùng mãi cho mọi app versions**.

Điều bắt buộc ở bài này là **bảo tồn file đúng của initial published player**, kèm release lineage. Khi bước vào Update a Previous Build ở bài khác, cần xác định **previous published state** theo phiên bản công cụ thực đang dùng.

## 8. Kho lưu artifacts cho từng release và platform

### 8.1. Cây thư mục minh họa

```text
Releases/
└── SkyHarbor/
    └── 1.0.0/
        ├── Android/
        │   ├── player/
        │   │   └── SkyHarbor-1.0.0.aab
        │   ├── addressables/
        │   │   ├── addressables_content_state.bin
        │   │   ├── catalog/
        │   │   │   ├── catalog_<actual>.json
        │   │   │   └── catalog_<actual>.hash
        │   │   └── bundles/
        │   │       └── <files-from-output>
        │   ├── manifest.yml
        │   └── SHA256SUMS.txt
        └── Windows64/
            ├── player/
            │   └── SkyHarbor-1.0.0.zip
            ├── addressables/
            │   ├── addressables_content_state.bin
            │   ├── catalog/
            │   │   ├── catalog_<actual>.json
            │   │   └── catalog_<actual>.hash
            │   └── bundles/
            │       └── <files-from-output>
            ├── manifest.yml
            └── SHA256SUMS.txt
```

Các tên trong dấu ngoặc nhọn góc là **placeholders**, không phải output Addressables thật. Nếu không có remote catalog thì không bịa cặp JSON/hash; nếu yêu cầu cập nhật remote catalog thì cần bật nó và xác minh output trước khi chốt baseline.

Archive nội bộ cần lưu **player artifact, local catalog/content metadata khi cần, remote catalog/hash, bundles, state, logs và checksum**. Archive này **không bắt buộc trùng** RemoteBuildPath hoặc CDN URL.

### 8.2. Release manifest do team định nghĩa

```yaml
release: "1.0.0"
platform: Android
buildTarget: Android
buildId: "ci-1842"
sourceCommit: "0123456-example"
unityVersion: "<from-build-agent>"
addressablesVersion: "<from-package-lock>"
profile: Production
remoteCatalogEnabled: true
remoteLoadPath: "https://cdn.example.test/sky-harbor/1.0.0/Android"
artifacts:
  player: "player/SkyHarbor-1.0.0.aab"
  contentState: "addressables/addressables_content_state.bin"
  catalogJson: "addressables/catalog/<actual>.json"
  catalogHash: "addressables/catalog/<actual>.hash"
  bundles: "addressables/bundles/"
verification:
  checksumAlgorithm: SHA-256
  checksumFile: "SHA256SUMS.txt"
  contentBuild: "PASS"
  playerSmoke: "NOT_RUN"
```

Đây là format **minh họa do nhóm tự lập**, không phải YAML Addressables bắt buộc tạo. Các giá trị PASS/NOT_RUN **không phải kết quả đã chạy** của phiên viết bài. Trong release thật, điền values/paths/checksums thực tế và kết quả QA theo device/build ID.

### 8.3. Checksum không thay thế build provenance

SHA-256 chứng minh integrity của bytes; nó **không chứng minh file state thuộc rc.2** nếu chỉ có filename và hash mà thiếu build log. Cần cả:

1. **Provenance:** commit, job ID, Unity/package version, target/profile.
2. **Integrity:** SHA-256/size đúng byte sau copy.
3. **Compatibility:** player và bundles/catalog load đúng.
4. **Retention:** file còn được bảo vệ, không bị ghi đè hoặc xóa.

Giữ archive ở storage có versioning/backup và quyền hạn hợp lý; đừng để cache CI hết hạn là bản sao duy nhất. Git có thể giữ manifest/scripts; bundles và state binary có thể để artifact storage hoặc Git LFS theo policy.

## 9. Editor C# kiểm tra artifacts trước khi archive

Script Editor dưới đây **chỉ đọc file**: người dùng chọn content-state và remote catalog JSON, script tìm file .hash cùng tên, in byte size/SHA-256 phục vụ manifest. Nó **không tự tìm provenance hay sao lưu**.

File ví dụ Assets/Editor/AddressablesReleaseArtifactAudit.cs:

```csharp
#if UNITY_EDITOR
using System;
using System.IO;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

public static class AddressablesReleaseArtifactAudit
{
    [MenuItem("Tools/GAME_UNITY/Inspect Release Artifacts")]
    private static void Inspect()
    {
        string statePath = EditorUtility.OpenFilePanel(
            "Chọn content-state của build đã chốt", "", "bin");

        if (string.IsNullOrEmpty(statePath))
            return;

        if (Path.GetFileName(statePath) !=
            "addressables_content_state.bin")
        {
            Debug.LogError("File được chọn sai tên content-state.");
            return;
        }

        string catalogPath = EditorUtility.OpenFilePanel(
            "Chọn remote catalog JSON cùng build", "", "json");

        if (string.IsNullOrEmpty(catalogPath))
            return;

        string hashPath =
            Path.ChangeExtension(catalogPath, ".hash");

        if (!File.Exists(statePath) ||
            !File.Exists(catalogPath) ||
            !File.Exists(hashPath))
        {
            Debug.LogError(
                "Thiếu content-state, catalog JSON hoặc .hash.");
            return;
        }

        ShowFile("content-state", statePath);
        ShowFile("catalog-json", catalogPath);
        ShowFile("catalog-hash", hashPath);

        Debug.Log(
            "Đã xem file và checksum. PHẢI so thêm " +
            "build ID, platform, bundles và player release.");
    }

    private static void ShowFile(string label, string path)
    {
        FileInfo info = new FileInfo(path);

        using (SHA256 sha = SHA256.Create())
        using (FileStream file = File.OpenRead(path))
        {
            string checksum = BitConverter.ToString(
                sha.ComputeHash(file))
                .Replace("-", "")
                .ToLowerInvariant();

            Debug.Log(
                "[Artifact] " + label +
                "; name=" + info.Name +
                "; size=" + info.Length +
                "; sha256=" + checksum);
        }
    }
}
#endif
```

### 9.1. Cách dùng đúng

1. Đặt code trong Editor-only folder/assembly, không đưa UnityEditor vào runtime.
2. Sau content build, **không chạy build khác có thể ghi đè state**.
3. Dùng menu Tools/GAME_UNITY/Inspect Release Artifacts.
4. Chọn đúng state .bin và catalog .json thuộc target/release này.
5. Ghi checksum/size; đối chiếu build log và bundle list.
6. Copy các file gốc vào archive qua CI/release workflow và kiểm checksum sau copy.

**Giới hạn:** script không chứng minh hai file cùng build, không xác minh catalog dependencies/remote URL và không tự upload/sao lưu. Thậm chí hai file của hai builds khác nhau vẫn có checksum hợp lệ, nên **không bỏ kiểm tra build ID/target/profile**.

## 10. Deploy remote content lên server/CDN

### 10.1. Một quy trình publish an toàn

Với mỗi build target:

1. **Archive** source/build metadata, content-state, catalog/hash và bundles trước.
2. Upload **tất cả remote AssetBundles** vào đúng đường dẫn mà profile chỉ tới.
3. Kiểm size, checksums hoặc remote object integrity; xác nhận dependencies đủ.
4. Upload **remote catalog JSON** tương ứng.
5. Công bố **catalog hash/version** sau khi files đã sẵn, theo cache/atomic promotion policy.
6. Kiểm tra HTTPS URL trên thiết bị/đường mạng ngoài máy build.
7. Chạy smoke test player với **cache rỗng**.
8. Giữ catalog và bundles cũ theo policy hỗ trợ client/rollback.

Một build output nằm trong `ServerData/Android` của máy CI **không tự trở thành URL mà Android player tải được**. Server/object storage cần map đường dẫn đúng; remote host phải thực sự trả bundle bytes chứ không phải HTML báo lỗi.

### 10.2. Những thứ phải kiểm tra ở CDN

- `RemoteLoadPath` đã resolve đúng target subfolder chưa?
- Tên file bundle và URL có phân biệt hoa/thường không?
- Host trả 200, không phải 403/404/redirect tới trang đăng nhập?
- HTTPS/TLS, certificates, access policy và network permission đúng chưa?
- Catalog hash và JSON có cùng build version không?
- Có bundle dependency nào bị thiếu hoặc upload chưa xong?
- CDN cache có thể đưa catalog mới nhưng bundle chưa đồng bộ đến edge không?
- Có runtime token/secret bị nhúng trực tiếp vào catalog hoặc AssetBundle không?
- Có chính sách giữ old bundles cho player dùng cached catalog cũ không?

**Không đổi URL của player đã ship tùy tiện.** Nếu app 1.0.0 vẫn trỏ một URL cụ thể, sửa Profile trong Editor không làm player cũ tự biết URL mới. Để migrate sang endpoint khác cần hợp đồng đường dẫn, redirect/compatibility hoặc player update.

### 10.3. Archive và endpoint công bố có thể khác nhau

Một số hệ thống dùng **URL catalog ổn định** rồi thay metadata để báo content update, trong khi tên bundle có hash/version. Archive nội bộ vẫn phải giữ **snapshot của từng lần publish**.

Để rollback, cần **catalog + hash + tất cả bundles mà catalog đó tham chiếu**; chỉ giữ JSON cũ nhưng xóa bundles cũ sẽ không phục hồi được người chơi.

## 11. Build player từ đúng baseline

Một quy trình dễ audit:

```text
Freeze source revision + target + Profile
    ↓
Addressables New Build
    ↓
Validate output + archive state/catalog/hash/bundles
    ↓
Upload remote bundles → catalog → hash/version
    ↓
Build player đúng target và baseline
    ↓
Clean-install trên thiết bị, smoke test remote
    ↓
Chốt release ID / retention / backup
```

**Nếu pipeline player build tự gọi content build lần nữa:** phải xem log và hashes của artifacts cuối, bởi vì content-state có thể vừa bị thay. Không dùng file state trước đó làm baseline nếu player ship đã được ghép với output khác.

### 11.1. Android, Windows, iOS không dùng chung state

| Nền tảng | Điều khác nhau có thể gặp | Quy định release |
| --- | --- | --- |
| Android | Texture compression, build target, platform shader/import settings. | Build content Android và lưu state/catalog/bundles Android. |
| Windows x64 | Standalone graphics API, shader variants và importer output. | Build content Windows riêng. |
| iOS | iOS target, textures/graphics, Xcode player pipeline. | Build iOS content nếu app phát hành iOS. |

Một số assets có thể giống bytes ở hai platform; **điều đó không chứng minh toàn bộ bundle catalog/content-state hoán đổi được**. Khi content update, chọn previous published state đúng platform.

### 11.2. Phân biệt player release và remote content release

App store version 1.0.0 và remote catalog version có thể theo hai chuỗi phiên bản khác nhau. Ghi rõ:

- app version / build number;
- content release ID và build job;
- remote catalog URL/version;
- target/profile;
- danh sách player builds có thể dùng content release đó.

Nếu remote content mới cần C# API/serialized schema chỉ có trong player 1.1.0, **player 1.0.0 không tự nhận mã mới bằng catalog**. Cần backward-compatible content hoặc phát hành player mới với strategy tương thích.

## 12. Runtime smoke test: tải prefab remote từ player

Để kiểm tra đường đi thật, tạo một Addressable prefab `ReleaseProbe.prefab` trong remote group với address `release.probe.remote`. Cho prefab một Sprite hoặc Material nhỏ làm dependency, tránh demo prefab rỗng luôn “thành công” dù dependencies của game thật chưa được kiểm.

Tạo mã ví dụ `Assets/Scripts/ReleaseContentSmokeTest.cs` trong project học tập:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class ReleaseContentSmokeTest : MonoBehaviour
{
    [SerializeField]
    private string remotePrefabAddress = "release.probe.remote";

    private AsyncOperationHandle<GameObject> handle;
    private bool hasInstance;

    private IEnumerator Start()
    {
        // Có thể tự khởi tạo Addressables khi cần.
        handle = Addressables.InstantiateAsync(
            remotePrefabAddress, transform);

        yield return handle;

        if (handle.Status == AsyncOperationStatus.Succeeded &&
            handle.Result != null)
        {
            hasInstance = true;
            Debug.Log("[Smoke] Remote prefab loaded.");
        }
        else
        {
            Debug.LogError(
                "[Smoke] Load failed: kiểm tra key, " +
                "catalog, bundle/dependencies và URL.");

            if (handle.IsValid())
                Addressables.Release(handle);
        }
    }

    private void OnDestroy()
    {
        if (hasInstance && handle.IsValid())
        {
            Addressables.ReleaseInstance(handle);
            hasInstance = false;
        }
    }
}
```

### 12.1. Trình tự chạy

1. Mark `ReleaseProbe.prefab` Addressable, gán `release.probe.remote`, đặt đúng remote group.
2. Initial content build → upload catalog/hash/bundles tương ứng.
3. Gắn script vào Bootstrap scene **được đưa vào player build**.
4. Cài **APK/EXE đã build**, không dùng Editor Use Asset Database để thay thế.
5. Chạy trên máy có thể truy cập CDN, xóa app cache/cài sạch khi cần.
6. Quan sát instance được tạo và Sprite/Material dependency hiện đúng.
7. Dùng network logging/CDN access log để xác nhận remote download thật.
8. Đóng scene, kiểm refcount/handles, thử vào lại nhiều lần.
9. Thử offline và server 404: application phải báo lỗi/retry hợp lý.

**Giới hạn mã demo:** xử lý một instance một lần tải. Trong production, cần quản lý cancellation khi object bị hủy trước khi operation hoàn tất, nhiều handles/instances, retry, progress UI và timeout theo chính sách platform. Không release asset handles quá sớm khi UI/scene còn dùng chúng.

### 12.2. Điều smoke test không chứng minh

Một remote prefab tải thành công **không** đảm bảo tất cả nhóm, keys và assets load được. Test thêm:

- ít nhất một entry ở **mỗi remote group**;
- phụ thuộc texture/material/audio/shader/asset reference;
- cache mới và cache đã dùng;
- thiết bị với graphics/API khác;
- scene transitions và release handles;
- network interruption, disk space và failure UX.

Dữ liệu `addressables_content_state.bin` cũng không được runtime script trên xác minh; **đó là trách nhiệm release archive/build provenance**.

## 13. Ma trận kiểm thử phát hành đầu

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| R1 | Android clean install, mạng tốt | Menu local và prefab remote hoạt động. |
| R2 | Windows clean install, mạng tốt | Nội dung Windows tải, không dùng nhầm bundle Android. |
| R3 | Cache rỗng | Có network request thật tới CDN. |
| R4 | Mất mạng trước remote load đầu | Không soft-lock; có fallback hoặc hướng dẫn retry. |
| R5 | Mất mạng giữa download | Operation lỗi được báo, UI phục hồi. |
| R6 | CDN cố ý trả 404 trong staging | Phát hiện đúng lỗi bundle/dependency. |
| R7 | Catalog có nhưng hash sai/thiếu | Validation chặn hoặc điều tra release metadata. |
| R8 | Texture/Material dependency thiếu | Smoke test phát hiện hiển thị sai. |
| R9 | Content build Android rồi Windows | Có hai bộ state/catalog/bundles độc lập. |
| R10 | Player build từ commit khác content build | Manifest chặn mismatch. |
| R11 | Không có content-state .bin trong archive | **Không** đóng dấu baseline đủ dữ liệu update. |
| R12 | Build rc.3 sau khi ship rc.2 | File/hash archived rc.2 vẫn bất biến. |
| R13 | Scene unload/load nhiều lần | Không leak Addressables handles. |
| R14 | CDN edge/cache khác nhau | Catalog và bundles tải nhất quán. |
| R15 | Editor Asset Database mode hoạt động | Không coi đó là bằng chứng tải remote thật. |
| R16 | Android texture variant, Windows shader khác | Asset được render đúng trên từng target. |
| R17 | Player cũ còn dùng catalog cũ | Không bị xóa bundle mà nó cần. |
| R18 | Ứng dụng tắt âm/máy thiếu dung lượng | UX vẫn hướng dẫn người dùng khi download thất bại. |

Mỗi ca cần ghi **build ID, device/OS, target, profile, network/cache state, log, PASS/FAIL/NOT_RUN**. Không đánh dấu PASS trước khi thực sự chạy build và kiểm chứng.

## 14. Lỗi phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Khắc phục |
| --- | --- | --- |
| Không tìm thấy content-state .bin | Chưa chạy đúng builder hoặc output path khác. | Đọc Addressables build log; không tạo file giả. |
| Không có remote catalog JSON/hash | Chưa bật Build Remote Catalog hoặc xem sai output. | Kiểm settings/profile, build lại baseline đúng. |
| Remote load được trong Editor, fail trên phone | Editor Asset Database không dùng CDN. | Build player/packed mode và clean cache. |
| Catalog tải nhưng bundle 404 | Server path/bundles/dependency chưa upload. | Kiểm URL/path/case/HTTP responses. |
| Android dùng Windows bundles | Deploy/archive trộn platform. | Tách output và release IDs theo target. |
| State cũ bị ghi đè | Chỉ dùng output latest. | Archive bất biến ngay sau build. |
| State tên giống nhau nên nghĩ dùng chung | Tên file không chứng minh target/bytes. | Check build ID + platform + hash. |
| Player khác revision với content | Cấu hình/asset thay sau content build. | Rebuild nhất quán và ghi manifest. |
| .hash không giống SHA-256 JSON | Nhầm catalog version hash với integrity hash. | Giữ .hash gốc; SHA-256 lưu riêng. |
| CDN public catalog trước bundles | Metadata nhìn thấy content chưa sẵn. | Bundles trước, catalog/hash atomic promotion. |
| CDN xóa bundles cũ | Client còn catalog cũ. | Retention theo các phiên bản còn được hỗ trợ. |
| Download offline đầu tiên không chạy | Asset remote chưa có cache. | UX/fallback/retry, preload theo yêu cầu. |
| Texture hiển thị sai | Bundle target/shader/import/dependency lỗi. | Build đúng platform, test graphics target. |
| Memory tăng sau nhiều lượt tải | Không release handles/instances. | Profile Addressables refs/Unity Memory Profiler. |
| Remote prefab mới đòi C# mới | Player cũ thiếu script API/serialized fields. | Content backward-compatible hoặc player update. |
| Build lại từ source cũ ra file hash khác | Toolchain/settings/dependencies không giống. | So provenance; không giả mạo bản đã ship. |
| Cache CI hết hạn làm mất .bin | Không có artifact archive lâu dài. | Kho release có backup, versioning và phân quyền. |

### 14.1. Trình tự chẩn đoán

1. **Provenance**: player, content-state, catalog, bundles cùng commit/job/target/profile?
2. **Catalog**: đúng JSON/hash, đã bật remote catalog?
3. **URL**: RemoteLoadPath resolved, host trả bytes hợp lệ?
4. **Bundles**: đủ dependencies, đúng platform?
5. **Player**: clean-cache test, player logs và network trace?
6. **Lifecycle**: handle leaks, unload, cache integrity?
7. **Release storage**: có file bị overwrite hoặc xóa trước khi hết retention?

Không dùng “xóa Library rồi build lại” để giả định đã tái tạo đúng baseline đã ship. Một build mới từ project hiện tại là **một build mới**, không tự là bản content-state lịch sử.

## 15. Chuẩn bị cho content update sau release 1.0.0

### 15.1. Những gì release tiếp theo cần biết

Khi nhóm muốn cập nhật `CosmeticsRemote` sau hai tuần:

1. Xác định **player versions, platforms và catalogs** còn được hỗ trợ.
2. Chọn content-state của **đúng previous published baseline** theo Addressables package/workflow.
3. Xem Content Update Restrictions và dependencies của các assets được sửa.
4. Chạy bước kiểm tra thay đổi sau phát hành khi công cụ Addressables version có hỗ trợ.
5. Thực hiện update build theo quy trình riêng, không dùng New Build vô ý thay thế baseline.
6. Lưu catalog/hash/bundles/state/metadata của **mỗi bản content đã publish**.
7. Test hai nhóm: **người chơi có cache cũ** và **người cài mới**.
8. Giữ bundles của các catalogs/client versions còn sống; có phương án rollback.

**Chưa làm bước Update a Previous Build ở bài này.** Chưa có baseline đã thực sự phát hành trong project của người học thì không được chọn một file test bất kỳ làm previous state. Cách lựa chọn state sau nhiều content updates có thể đổi theo phiên bản Addressables; hãy đối chiếu đúng package khi thực hiện.

### 15.2. Giới hạn của content update

Content update có thể phân phối nhiều data/prefabs/textures/AudioClips tương thích code hiện có, nhưng **không tự cài C# assemblies mới** vào player cũ. Nếu prefab mới yêu cầu method/field chỉ có trong app 1.1.0, người chơi app 1.0.0 có thể bị missing behavior hoặc lỗi serialized references.

Các thay đổi như scripting assemblies, native plugins, major Player Settings, runtime API/serialized schema breaking thường đòi **player release mới** hoặc chiến lược backward compatibility rõ. Đừng nhầm remote catalog với hệ patch mọi hành vi game.

### 15.3. Điều cần giữ lâu dài

- Initial content-state của từng player baseline đã ship.
- Catalog/hash và bundle outputs theo platform/content release.
- Player build và local catalog/content liên quan.
- Source commit, Unity/package version, build scripts/config.
- Hashes/logs, approval và devices đã test.
- Remote URL mapping, CDN cache/retention và rollback plan.

Nếu lưu file state mà xóa catalog/bundles, team vẫn không thể bảo đảm tái dựng môi trường runtime. Nếu chỉ giữ bundle mà mất state, quy trình update không còn có cơ sở đáng tin cho baseline đó.

## 16. Bài tập tự luyện

### Bài 1 — Catalog, bundle và content-state

Game có `BuiltInUI` local, `MapsRemote` và `CosmeticsRemote`. Người chơi tải từng nhóm từ đâu? Phân biệt ba vai trò: catalog JSON, AssetBundle và `addressables_content_state.bin`.

### Bài 2 — Trộn platform

Android và Windows build đều có file `addressables_content_state.bin`. Một kỹ sư copy state Android vào folder Windows rồi archive catalog Windows thật để trông “đủ file”. Sai ở đâu? Làm lại ra sao?

### Bài 3 — Candidate đã ship

Team build ba candidate Android: rc.1, rc.2 và rc.3. Chỉ **rc.2** được upload store; rc.3 build sau đó để thử nội bộ. File state nào là baseline 1.0.0? Cần bằng chứng gì để xác nhận?

### Bài 4 — Catalog hợp lệ nhưng asset 404

Server có remote JSON và .hash, nhưng Android player `Addressables.InstantiateAsync("cosmetics.pilot")` báo download 404. Editor vẫn hiển thị prefab. Hãy liệt kê năm nơi cần kiểm tra.

### Bài 5 — Sai file .hash và thứ tự deploy

Một người tự tính SHA-256 của JSON rồi ghi đè file .hash do Addressables tạo. Họ upload JSON/hash trước các bundles. Hai vấn đề là gì và nên publish theo thứ tự nào?

### Bài 6 — Release Android và Windows

Bạn có CI, artifact storage và CDN. Hãy đề xuất ít nhất mười điều phải làm từ lúc freeze source đến nghiệm thu player, bao gồm content-state/catalog, checksum, tests và retention.

### Bài 7 — Remote prefab yêu cầu mã mới

Player 1.0.0 dùng `ShipController` cũ, còn prefab remote mới chỉ hoạt động với `ShipController` 1.1.0. Có thể chỉ upload bundle và catalog để cập nhật mọi người chơi 1.0.0 không? Vì sao?

### Gợi ý tự đối chiếu

**Bài 1:** BuiltInUI đi cùng local player; hai nhóm remote được load theo catalog và remote URL. Catalog là mục lục key/location/dependencies, bundle là bytes assets, content-state là snapshot cho build/update tools chứ không phải file runtime download.

**Bài 2:** Cùng tên không chứng minh cùng output/platform; Android và Windows có texture/shader/importer khác. Phải build đúng Windows target, archive state Windows thật cùng Windows catalog/hash/bundles/player và metadata, không copy state Android để che thiếu.

**Bài 3:** Baseline là **rc.2**. Lấy state/catalog/bundles/player từ chính rc.2, đối chiếu source revision, CI build ID, Profile, Build Target, checksums, build log và approval. rc.3 không được ghi đè archive rc.2.

**Bài 4:** Kiểm URL RemoteLoadPath đã resolve trên Android; case/path/permissions/HTTPS; bundle tồn tại hay trả 404/403; catalog hash và bundle dependency mapping; remote asset address và target content; cache sạch/player version/network logs. Editor Use Asset Database có thể load trực tiếp không kiểm CDN.

**Bài 5:** File .hash là artifact riêng của Addressables, không nên bị thay bằng SHA-256 tự tính; và publish metadata trước bundles tạo cửa sổ client fail khi tải. Giữ file hash nguyên, SHA-256 nằm trong release manifest; upload bundles trước, JSON/hash sau theo atomic promotion và cache policy.

**Bài 6:** Freeze commit/Unity package version; tách target builds; chọn Profile; bật remote catalog; New Build theo platform; archive state/catalog/hash/bundles; checksum + build IDs; deploy bundles trước metadata; build player khớp; clean-cache smoke trên Android/Windows; test network lỗi; lưu logs/backup; retention/rollback và release approval.

**Bài 7:** Catalog không cài mã C# mới. Serialized fields, script references hoặc API thiếu ở player 1.0.0 có thể làm prefab hoạt động sai. Phải tạo content tương thích code cũ hoặc phát hành player 1.1.0 có code mới và xác định catalog/bundles nào dùng cho từng app version.

## 17. Checklist chốt baseline 1.0.0

### Chuẩn bị cấu hình

- [ ] Khóa source commit, Unity Editor và Addressables package version.
- [ ] Chọn Build Target/architecture đúng cho từng platform.
- [ ] Active Profile và Local/Remote BuildPath/LoadPath đã được kiểm.
- [ ] Groups, addresses, labels, dependencies và Content Update Restrictions đã review.
- [ ] Build Remote Catalog được bật nếu có yêu cầu remote catalog updates.
- [ ] Không thay asset/config giữa content build và player build mà không tạo candidate mới.

### Build và lưu trữ

- [ ] New Build/Default Build Script thành công, có log.
- [ ] Local content/catalog đúng và được gắn với player.
- [ ] Remote catalog JSON và .hash đúng cặp, tên file lấy từ output thật.
- [ ] Remote bundles cùng dependencies đầy đủ và đúng target.
- [ ] **addressables_content_state.bin của đúng published build** đã được tìm và sao lưu.
- [ ] Không dùng file .bin của target khác hoặc output candidate chưa ship.
- [ ] Archive riêng Android/Windows/iOS theo release ID và build ID.
- [ ] Player artifact và remote bundles/catalog/state cùng được lưu.
- [ ] Manifest ghi source commit, Profile, resolved URL, tool versions và build logs.
- [ ] SHA-256 và size được kiểm sau copy, không thay nội dung Addressables .hash.
- [ ] Artifact repository có backup/versioning, quyền sửa/xóa và retention phù hợp.

### Publish và nghiệm thu

- [ ] Remote bundles upload xong và được kiểm integrity trước khi công bố catalog/hash.
- [ ] CDN URL/path/case/HTTPS và cache policy được test thực.
- [ ] Không xóa bundle cũ khi catalog/client cũ còn cần.
- [ ] Player cuối được build đúng target/profile/content baseline.
- [ ] Clean install/cache rỗng trên thiết bị đích đã load remote group thực.
- [ ] Đã test key/dependencies đại diện cho mỗi remote group.
- [ ] Offline, interrupted download, retry và lỗi server có UX rõ.
- [ ] Addressables handles/instances release đúng khi unload/chuyển scene.
- [ ] Có test/report riêng từng platform, không dùng Editor mode thay player.
- [ ] Cần thiết thì có CPU/GPU/GC/memory profile trong phiên tải nội dung.
- [ ] Release owner đã approve, có cách phục hồi catalog/bundles/metadata nhất quán.
- [ ] Bản state/archive đã ship không bị build sau này ghi đè.

**Kết luận:** bản phát hành Addressables đầu tiên không chỉ là một lần bấm Build. Nó tạo **hợp đồng nội dung** giữa player, catalog local/remote, bundles trên CDN và snapshot `addressables_content_state.bin` cho các bản cập nhật tương lai. Với GAME_UNITY, hãy tạo content theo **đúng platform và Profile**, lưu catalog/hash/bundles cùng state **đúng bản đã phát hành**, gắn build ID và checksums, chạy test trên player thật rồi khóa archive. Đây là điều kiện quan trọng để phát hành các đợt content update sau này mà vẫn bảo toàn trải nghiệm người chơi ở phiên bản cũ.
