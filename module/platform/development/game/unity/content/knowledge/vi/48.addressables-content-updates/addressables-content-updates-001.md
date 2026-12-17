# Tách nội dung cài sẵn và gói màn chơi tải từ xa bằng nhóm và profile của Addressables

## 1. Một game nhỏ khi cài đặt nhưng vẫn có nhiều màn chơi

Giả sử nhóm phát triển một game phiêu lưu bằng Unity. Bản cài đầu tiên cần có màn hình khởi động, menu, hướng dẫn và màn đầu để người chơi có thể bắt đầu ngay. Chương 2 và chương 3 chứa nhiều Scene, texture, prefab quái, animation và AudioClip; nếu nhét hết vào APK/IPA hoặc gói PC, bản tải đầu tiên sẽ lớn và mỗi lần sửa một texture ở chương 3 có thể phải phát hành lại Player.

**Addressables** giúp mô tả nội dung bằng **địa chỉ/nhãn/AssetReference**, gom chúng thành **groups**, build thành **AssetBundles** và ánh xạ tới **đường tải local hoặc remote** thông qua **Profiles**. Với các nhóm tải từ xa, game có thể lấy nội dung qua CDN sau khi được cài, cập nhật tài nguyên mà không nhất thiết phát hành lại executable — miễn là nội dung vẫn tương thích với code/schema của Player đang chạy.

Bài thuộc chương **Cập nhật Addressables** của module `GAME_UNITY`, tập trung vào cách tổ chức Scene, GameObject/Prefab, C# và `MonoBehaviour`, hình ảnh, âm thanh và quản lý tài nguyên trong vòng phát triển/phát hành Unity. Mục tiêu cụ thể là **tách nội dung cài sẵn và gói màn chơi tải từ xa bằng nhóm và profile**; không chỉ bấm một checkbox Remote rồi coi hệ phân phối đã hoàn chỉnh.

### Sau bài này, bạn có thể

1. Phân biệt **Player build**, **Addressables catalog**, **local bundle**, **remote bundle**, **cache** và **content update**.
2. Thiết kế groups dành cho **bootstrap/local** và **chapter/remote**, chọn cách đóng gói theo tính tái sử dụng asset.
3. Cấu hình `LocalBuildPath`/`LocalLoadPath`, `RemoteBuildPath`/`RemoteLoadPath` theo Profiles **Dev, Staging, Production**, hiểu giá trị được resolve lúc build.
4. Build Addressables, xuất Player và **đăng tải bundle/catalog/hash** theo quy trình có phiên bản, không upload nhầm target hoặc môi trường.
5. Kiểm tra kích thước tải, tải dependencies, mở/đóng Scene remote bằng `Addressables` và giải phóng handle đúng lifecycle.
6. Thiết kế bản cập nhật nội dung bằng `addressables_content_state.bin`, Content Update Restriction và cơ chế cập nhật catalog.
7. Thử cài mới, cập nhật, offline/cache, CDN lỗi, thiếu dung lượng và nhiều phiên Player trên thiết bị thật.

**Phạm vi phiên bản:** các tên cửa sổ/menu của Unity Editor, `Addressables Groups`, `Profiles`, `Build Remote Catalog`, `Content Update Restriction` và API có thể thay đổi giữa các phiên bản Unity/Addressables package. Các đoạn C# sử dụng API phổ biến của package Addressables và được đánh dấu những phần cần điều chỉnh theo phiên bản dự án; đây là tài liệu kỹ thuật, **không phải kết quả biên dịch hoặc QA trên một Unity project cụ thể**.

## 2. Bức tranh hệ thống: bản cài, catalog và nội dung từ xa

```mermaid
flowchart LR
    Editor[Unity Editor: Scenes, Prefabs, textures, audio] --> Groups[Addressables Groups]
    Groups --> Local[Local bundles + local catalog/runtime data]
    Groups --> Remote[Remote bundles + catalog/hash nếu bật]
    Local --> Player[Player cài trên máy]
    Remote --> CDN[CDN / object storage theo platform + version]
    Player --> Runtime[Addressables runtime]
    CDN --> Runtime
    Runtime --> Cache[AssetBundle cache / persistent storage]
    Runtime --> Scene[LoadSceneAsync + prefab/assets]
    Cache --> Scene
```

| Khái niệm | Nó là gì? | Nó **không phải** |
| --- | --- | --- |
| **Player build** | Executable/gói cài chứa Unity runtime, C# đã build, bootstrap scene và tài nguyên được đóng gói | Không tự cập nhật code chỉ vì catalog thay đổi. |
| **Addressable entry** | Một asset/Scene có key hoặc AssetReference được catalog định vị | Không nhất thiết tương ứng một file bundle riêng. |
| **Group** | Tập asset entries có schema điều khiển cách đóng gói, build/load path và content update | Không phải Scene hoặc thư mục runtime trên thiết bị. |
| **AssetBundle** | Container Unity tạo ra chứa asset data và dependencies theo cách build | Không phải “một màn chơi = một file” trong mọi cấu hình. |
| **Catalog** | Dữ liệu ánh xạ address/label/key sang locations và dependencies | Không mang nội dung texture/mesh/audio như bundle. |
| **RemoteLoadPath** | URL/runtime path mà Player dùng để tải bundle từ server | Không phải nơi Unity Editor ghi bundle trong quá trình build. |
| **Cache** | Dữ liệu tải xuống được giữ để dùng lại theo cơ chế AssetBundle/Addressables | Không phải kho dữ liệu vĩnh viễn được bảo đảm không bị OS/ứng dụng xóa. |
| **Content update** | Build/publish catalog + bundle tương ứng với nội dung mới, theo luật compatibility | Không tự sửa C#, native plugin, shader code cần Player mới. |

Một quyết định group ảnh hưởng **download size, khả năng tái sử dụng asset, granularity của lần cập nhật và mức bộ nhớ**. Một quyết định Profile ảnh hưởng **đích build và nơi tải**. Hai lớp này liên quan nhưng **không thay thế nhau**: Profile Production không tự biến mọi group thành remote, cũng không tự giữ một asset chỉ trong một bundle.

## 3. Vạch ranh giới: nội dung nào cài sẵn, nội dung nào remote?

Không có một công thức áp dụng mọi trò chơi. Bài chọn game ví dụ với ba chương và yêu cầu: **cài xong vào được menu và chơi chương 1 trong điều kiện không có mạng**; chương 2–3 tải theo nhu cầu và có thông báo tiến trình.

| Nội dung | Đề xuất | Lý do và điểm cần kiểm tra |
| --- | --- | --- |
| Bootstrap Scene, hệ Save/Settings, màn loading | **Local / Player** | Phải chạy được khi chưa có mạng, khôi phục lỗi tải và cập nhật catalog. |
| UI font chính, icon thông báo mạng, error dialog | **Local** | Nếu lỗi CDN, vẫn phải hiện được trạng thái để người chơi quyết định. |
| Chương 1, texture/âm thanh tối thiểu cho lần chơi đầu | **Local** | Phục vụ mục tiêu offline-first ban đầu; cân đối kích thước gói. |
| Chương 2/3, boss assets, cutscene riêng | **Remote** | Không bắt người mới tải hết từ lần cài đầu; có thể cập nhật riêng. |
| Vũ khí/nhân vật dùng ở cả chương 1 và 3 | **Shared group** được sở hữu rõ | Tránh bundle duplication và đảm bảo dependency tải đúng chỗ. |
| Cấu hình UX/số dư/tiến trình game | **Save data**, không phải Addressable content | Không coi catalog update là cơ chế đồng bộ dữ liệu người chơi. |
| C# gameplay logic, network protocol, plugin/native code | **Player release** | Không thể phát mã C# mới chỉ bằng thay remote Scene/Prefab. |

**Bootstrap luôn phải tự cứu được nó:** nếu menu, font, hình lỗi mạng hoặc UI nút Retry đều là remote, lần đầu tải thất bại có thể khiến game không có cách giải thích hoặc tiếp tục. Nội dung local đủ để mở game, hiển thị loading/progress, thông báo thiếu dung lượng và quay về menu.

### Khi nội dung remote cũng cần tải trước

Một game chỉ cho chơi online có thể chọn phần lớn level remote nhưng vẫn nên có **preload screen rõ ràng**. Một game có chế độ máy bay cần **offline fallback** hoặc phải giải thích từ trước rằng chương mới chưa tải sẽ không chơi được. Thiết kế trải nghiệm phù hợp với hợp đồng sản phẩm, không để người dùng gặp màn đen không rõ vì sao `LoadSceneAsync` đang tải.

## 4. Thiết kế nhóm Addressables cho game ba chương

Một layout dễ kiểm soát:

```text
Addressables Groups (ví dụ khái niệm)
├── BuiltIn Data                         (do package quản lý)
├── Local_Bootstrap
│   ├── UI/LoadingPanel.prefab
│   ├── Fonts/MainFallback.asset
│   └── Icons/ConnectionError.png
├── Local_Chapter01
│   ├── Scenes/Chapter01.unity
│   ├── Enemies/CommonEnemy.prefab
│   └── Audio/Chapter01Intro.wav
├── Shared_Gameplay
│   ├── Materials/EnemyShared.mat
│   ├── VFX/CommonHit.prefab
│   └── Textures/CommonAtlas.png
├── Remote_Chapter02
│   ├── Scenes/Chapter02.unity
│   ├── Prefabs/Chapter02Boss.prefab
│   └── Audio/Chapter02Music.wav
└── Remote_Chapter03
    ├── Scenes/Chapter03.unity
    └── VFX/Chapter03Finale.prefab
```

Đây là **sơ đồ nội dung**, không phải danh sách Unity tự sinh hoặc yêu cầu group có tên chính xác như vậy. Trong một project thật, `Shared_Gameplay` có thể là local hay remote theo ai cần asset đó và khi nào. Nếu Chapter01 dùng chung atlas, đặt chung ở remote sẽ khiến người chơi cần mạng để vào Chapter01, trái yêu cầu offline; lúc này atlas nên **được đóng gói local** và bundle remote tham chiếu dependency local đã tồn tại.

### Các trường quan trọng của mỗi group

| Trường / schema | Local_Bootstrap | Remote_Chapter02 |
| --- | --- | --- |
| **BundledAssetGroupSchema: Build Path** | `LocalBuildPath` | `RemoteBuildPath` |
| **BundledAssetGroupSchema: Load Path** | `LocalLoadPath` | `RemoteLoadPath` |
| **Bundle Mode** | Theo kích thước và số lượng entries | Theo nhu cầu cập nhật riêng asset/chương |
| **Include in Build** | Bật cho nội dung cần dùng | Bật để catalog biết remote bundles |
| **Content Update Restriction** | Thường là `Cannot Change Post Release` nếu cài theo Player đã phát | Chọn theo chiến lược cập nhật, không dựa duy nhất tên “remote” |
| **Labels** | `bootstrap`, `offline-first` | `chapter-02`, `optional-download` |

**Không nhầm `Include in Build` với “đóng vào APK”.** Nếu group dùng Remote Build/Load paths và tham gia Addressables build, catalog có thể tham chiếu remote bundle; việc đưa file remote lên server là bước deployment riêng. Ngược lại, local bundle được xử lý bởi Player packaging tùy nền tảng.

### Address, label và AssetReference

- **Address:** key ổn định như `scene.chapter02`, thuận tiện cho điều phối bằng dữ liệu và debug.
- **Label:** nhóm nhiều entries theo tính chất như `chapter-02` hoặc `preload-combat`, có thể dùng `DownloadDependenciesAsync(label)`; chú ý label có thể bao gồm nhiều bundle phụ thuộc.
- **AssetReference:** reference được serialize trong Inspector vào prefab/config, giảm lỗi gõ nhầm address string; vẫn phải kiểm `RuntimeKeyIsValid()` và đúng catalog/asset.

**Chọn một quy ước và không thay tùy tiện sau khi release**: đổi key/address hoặc bỏ entry có thể khiến Player cũ không tìm thấy nội dung, ngay cả khi file bundle mới tồn tại trên CDN.

## 5. Hai đường Build/Load: hiểu trước khi sửa Profile

Addressables cần biết **Editor ghi file ở đâu** và **Player tìm file ở đâu**. Hai đường này có thể không giống nhau.

| Biến | Vai trò | Ví dụ khái niệm |
| --- | --- | --- |
| `LocalBuildPath` | Nơi pipeline tạo local bundles để Player đóng gói | Đường output local do Addressables build quản lý. |
| `LocalLoadPath` | Nơi Player tìm local Addressables content lúc chạy | Đường runtime trong dữ liệu StreamingAssets/Addressables tương ứng. |
| `RemoteBuildPath` | Nơi build pipeline tạo remote bundles **trên máy build** | `ServerData/[BuildTarget]`. |
| `RemoteLoadPath` | URL/đường mà **Player thật** dùng tải remote bundles | `https://cdn.example.invalid/game/v42/[BuildTarget]`. |

Đường ví dụ `https://cdn.example.invalid` là **tên miền minh họa không phải server đang hoạt động**. Trong dự án thật, cần HTTPS, phân phối CDN/object storage và policy về cache/version. Không nhét API secret, private key hoặc token quản trị vào `RemoteLoadPath` được serialize trong Player.

### Profile variables thường gặp

Trong Addressables **Profiles** có thể khai báo:

```text
Profile: Dev
  RemoteBuildPath = ServerData/Dev/[BuildTarget]
  RemoteLoadPath  = https://dev-cdn.example.invalid/game/Dev/[BuildTarget]

Profile: Staging
  RemoteBuildPath = ServerData/Staging/[BuildTarget]
  RemoteLoadPath  = https://staging-cdn.example.invalid/game/R42/[BuildTarget]

Profile: Production
  RemoteBuildPath = ServerData/Production/[BuildTarget]
  RemoteLoadPath  = https://cdn.example.invalid/game/R42/[BuildTarget]
```

**Lưu ý về biến thể:** dấu `[BuildTarget]` là dạng profile variable thường được Addressables dùng để chia output theo target. Các đường `LocalBuildPath`/`LocalLoadPath` mặc định nên giữ theo cấu hình package trừ khi có lý do rõ và đã QA Player runtime. Tên biến, cú pháp expression và resolved paths phải kiểm trong **Profiles window của phiên bản package đang dùng**.

### Tại sao không sửa đường tải bằng một string trong C# là đủ?

Profile là cấu hình **khi build**, dùng resolve bundle locations và catalog. Chuyển dropdown từ Staging sang Production **sau khi đã build Player** không tự đổi URL được serialize trong catalog của Player đó. Nếu cần chuyển môi trường ở runtime, phải thiết kế cơ chế riêng qua Addressables runtime properties/internal ID transform theo khả năng package, **trước khi các locations liên quan được load**, có validation và chính sách an toàn; đó là giải pháp nâng cao, không thay thế cấu hình build đúng.

**Sai lầm phổ biến:** build remote bundles với profile Staging rồi upload vào Production, nhưng binary Player đã build vẫn trỏ Staging. Phải đọc **resolved URL trong catalog/build output**, không chỉ nhìn tên Profile trên máy một developer.

## 6. Kết hợp groups và profiles: một bảng đủ để triển khai

| Group | Address/Label ví dụ | Build Path | Load Path | Có sẵn lúc cài? |
| --- | --- | --- | --- | --- |
| Local_Bootstrap | `ui.loading`, `bootstrap` | `LocalBuildPath` | `LocalLoadPath` | Có, theo cách đóng gói Player. |
| Local_Chapter01 | `scene.chapter01`, `offline-first` | `LocalBuildPath` | `LocalLoadPath` | Có. |
| Shared_Gameplay | `shared.gameplay` | Local hoặc Remote được chọn rõ | Tương ứng quyết định Build Path | Phụ thuộc thiết kế shared dependencies. |
| Remote_Chapter02 | `scene.chapter02`, `chapter-02` | `RemoteBuildPath` | `RemoteLoadPath` | Không mặc nhiên; phải phân phối bundle từ server. |
| Remote_Chapter03 | `scene.chapter03`, `chapter-03` | `RemoteBuildPath` | `RemoteLoadPath` | Không mặc nhiên; có thể được cache sau khi tải. |

**Điều kiện quan trọng:** nếu chapter remote chứa reference sang một asset không được đánh Addressable rõ ràng, Addressables có thể coi nó là **implicit dependency** và đóng vào bundle phụ thuộc. Một dependency local trong Player còn có thể bị bundle remote chứa bản sao nếu kiến trúc nhóm/cách tham chiếu không đúng. Phải kiểm **Build Layout Report/Analyze** để phát hiện duplicate assets và actual dependencies, không dựa chỉ vào tên group.

## 7. Pack Together, Pack Separately và tài nguyên dùng chung

`BundledAssetGroupSchema.BundleMode` quyết định cách nhiều entries trong một group thành bundles:

| Kiểu | Ưu điểm | Trade-off |
| --- | --- | --- |
| **Pack Together** | Ít bundles, tải một nhóm nội dung lớn có thể đơn giản hơn | Chỉnh một asset có thể làm bundle lớn phải tải lại; thay đổi lớn về phân phối. |
| **Pack Separately** | Có thể thay/tải một số entries độc lập, tận dụng cache tốt nếu asset ít liên quan | Nhiều bundles và dependencies, overhead quản lý/requests. |
| **Pack Together By Label** | Có thể gom entries theo bộ label để cân bằng granularity | Cách gán label ảnh hưởng nội dung bundle; dễ tạo nhóm ngoài dự kiến. |

**Không có kiểu tốt nhất tuyệt đối.** Scene chương 2 dùng toàn bộ nội dung cùng lúc có thể hợp với một tập bundles cỡ vừa. Các character skins được cập nhật độc lập có thể hợp với groups/chia bundles khác. Hãy đo **download bytes, số requests, cache hit, build duration, disk footprint và memory** trên thiết bị.

### Asset dùng chung và duplication

```text
Chapter01.scene ──► CommonEnemy.prefab ──► EnemyAtlas.png
Chapter02.scene ──► CommonEnemy.prefab ──► EnemyAtlas.png

Nếu Chapter01 và Chapter02 được pack không quản lý dependency:
  có nguy cơ EnemyAtlas bị copy nhiều lần.

Nếu EnemyAtlas / CommonEnemy thuộc group shared được quản lý rõ:
  hai scene có thể tham chiếu tới dependency bundle chung.
```

**Shared local hay shared remote?** Nếu offline Chapter01 phải hoạt động khi chưa tải gì từ CDN, mọi dependency bắt buộc của Chapter01 phải có **đường local hoạt động**; một shared bundle remote phá yêu cầu offline. Nếu Chapter02/03 chỉ dùng prefab từ một shared remote group, phải tải dependency remote đó trước khi vào Scene.

Trong Unity, reference trực tiếp từ **Scene nằm trong Player Build Settings** tới asset Addressables có thể khiến asset đó được đóng thêm vào Player build theo dependency graph. Do vậy kiểm **built-in Scene references, Resources folders, Addressables groups và serialized dependencies** để tránh copy asset hai nơi.

## 8. Scene bootstrap trong Player và Scene remote trong Addressables

Một chiến lược dễ kiểm:

1. **Bootstrap/MainMenu Scene** nằm trong Player Scenes In Build và tự có loading UI.
2. **Chapter01** có thể là local Addressable Scene, nếu yêu cầu offline-first và cách đóng gói local đã được thử; hoặc là built-in Scene, miễn không vô tình đóng trùng.
3. **Chapter02/Chapter03** được đánh dấu Addressable và **không đồng thời cho vào Player Scenes In Build** nếu mục tiêu là chỉ tải từ remote.
4. Các Scene remote được mở bằng `Addressables.LoadSceneAsync`, không phải `SceneManager.LoadScene("Chapter02")` theo cách dựa vào Scene list Player.
5. Scene được unload qua **Addressables scene handle**, không tự bỏ handle hoặc chỉ `Destroy` một vài GameObject.

### Cạm bẫy “Scene đã đánh Addressable nhưng APK vẫn to”

Có thể Scene vẫn được đánh dấu trong **Build Settings Scenes list**, hoặc assets của Scene bị reference bởi prefab trong Scene bootstrap, hoặc được copy trong Resources/StreamingAssets. Chỉ di chuyển file asset vào group Remote **không đủ** nếu dependency/đường đưa vào Player còn tồn tại.

**Kiểm tra bằng artifact:** so kích thước Player trước/sau, Build Layout/Analyze và nội dung bundles; chạy Player không mạng để xác minh chapter remote thực sự **không load khi chưa có cache**, còn bootstrap/local chapter vẫn chạy.

## 9. Cấu hình Remote Catalog và vì sao cần file hash

Catalog ánh xạ key → location → bundle dependencies. Nếu muốn **phát hành content updates** cho Player đã cài, thường cần bật **Build Remote Catalog** trong Addressables settings theo workflow được hỗ trợ và đưa catalog/hash lên host.

```text
Player R42 cài trên máy:
  bootstrap runtime data / local catalog
  biết remote catalog URL + hash endpoint (nếu cấu hình)

CDN Production/R42/<platform>/:
  catalog_<id>.json
  catalog_<id>.hash
  bundle_<hash>.bundle
  ...

Player khởi chạy / update theo policy:
  kiểm remote catalog version/hash khi được phép
  tải catalog mới nếu có
  theo catalog tải bundle cần thiết
  dùng cache nếu đúng version/hash
```

Tên file catalog/bundle và cấu trúc thư mục trên chỉ là **mô hình**; output thực phụ thuộc Addressables build/version, profile paths và naming mode. **File `.hash` không phải chữ ký bảo mật**. Nó giúp xác định thay đổi/phiên bản của catalog theo cơ chế package, không thay TLS, kiểm soát quyền publish hoặc kiểm tra integrity của hệ phân phối.

### Những gì không được phép bỏ qua

- Nếu chỉ publish bundles mới nhưng Player/catalog **vẫn tham chiếu bundles cũ**, người chơi sẽ không tự biết địa chỉ mới.
- Nếu publish catalog trỏ bundle chưa upload, người chơi có thể gặp **404/không tải được chapter**.
- Nếu ghi đè/xóa bundles cũ quá sớm, **Player cũ hoặc cache miss** có thể bị hỏng.
- Nếu Player R41 và R42 dùng cùng đường dẫn catalog không phân tách compatibility, catalog mới có thể tham chiếu asset/serialization mà Player cũ không đọc được.
- Nếu đặt `RemoteLoadPath` không có HTTPS hoặc CDN cấu hình sai certificate/CORS/cache, lỗi có thể chỉ xuất hiện trên một platform.

## 10. Quy trình build đầu tiên: Local Player + Remote Content

Đây là một chuỗi có thể giao cho nhóm Build/CI:

```mermaid
flowchart TD
    Config[Chọn platform + profile + group schema] --> Validate[Validate địa chỉ, asset deps, remote catalog]
    Validate --> AddrBuild[Build Addressables Player Content]
    AddrBuild --> SaveState[Lưu content state file của build gốc]
    AddrBuild --> LocalArtifacts[Local bundles/catalog runtime]
    AddrBuild --> RemoteArtifacts[Remote bundles/catalog/hash]
    RemoteArtifacts --> Stage[Upload vào staging CDN]
    Stage --> Verify[GET real URLs + content bytes + cache headers]
    LocalArtifacts --> PlayerBuild[Build Player cùng cấu hình]
    PlayerBuild --> Test[Install Player + smoke offline/online]
    Verify --> Test
    Test --> Gate{Pass?}
    Gate -->|Có| Publish[Promote artifacts sang production có kiểm soát]
    Gate -->|Không| Fix[Fix group/profile/dependencies]
    Fix --> Config
```

### Từng bước cụ thể

1. **Khóa nguồn:** Git revision, Unity Editor/package versions, platform, Build Profile/Player Settings, Addressables profile và group settings.
2. Chọn profile `Staging` hoặc `Production` **trước** khi build Addressables và Player; lưu resolved values của RemoteBuild/Load.
3. Kiểm Local group và Remote groups: đúng keys, labels, bundle mode, content update settings, bootstrap không phụ thuộc mạng.
4. Chạy Addressables **New Build / Default Build Script / Build Player Content** theo giao diện package đang dùng. Khi dùng CI, không dựa vào dữ liệu “Use Asset Database” của Editor để thay build thực.
5. Lưu Addressables **content state file** do build tạo ra cùng artifacts của **Player release tương ứng** (chi tiết ở phần 16).
6. Xác định thư mục output **RemoteBuildPath** theo target/profile; deploy **đúng tất cả bundles và catalog/hash được yêu cầu**, cùng cache/Content-Type policies.
7. Xác minh từ phía client bằng **HTTP GET thực**, không chỉ nhìn “upload successful”. Kiểm 200, file bytes, certificate, CORS nếu WebGL, CDN propagation và caching.
8. Build **Player** có đúng local runtime content + catalog bootstrap theo workflow package/version; không nhặt output Addressables từ build target khác.
9. Chạy Player **không mạng**: boot/menu/chapter local phải hoạt động đúng yêu cầu. Mở chapter remote chưa cache cần báo tải không được, có Retry/quay lại menu.
10. Bật mạng và tải chapter remote; đo bytes, thời gian, progress, Scene start, memory/disk và khả năng load lại từ cache.
11. Nếu qua QA, publish/promote remote artifacts + Player theo release policy, lưu hash và evidence của bundle/catalog/deployment.

**Thứ tự quan trọng:** khi cập nhật catalog đang được Player sử dụng, nên đảm bảo **bundle mới đã được upload/kiểm chứng trước khi catalog mới trở thành bản được phục vụ**. Việc “đăng catalog trước rồi đợi upload bundle” tạo cửa sổ lỗi giữa phiên.

## 11. Editor Play Mode không phải bằng chứng CDN hoạt động

Addressables thường có các chế độ **Play Mode Script** khác nhau (tên chính xác tùy version):

| Chế độ | Phù hợp cho | Không chứng minh |
| --- | --- | --- |
| **Use Asset Database** | Lặp Scene/prefab nhanh trong Editor, không cần rebuild bundles mỗi lần | Không xác minh bundle layout, CDN URLs, compression/cache hoặc byte download. |
| **Simulate Groups** | Xem giả lập group/dependency mà không build thật | Không xác minh HTTP, remote catalog update hay file bundle release. |
| **Use Existing Build** | Thử built Addressables content gần Player hơn | Chưa thay thế Player build/cold CDN test, đặc biệt target khác. |
| **Player trên thiết bị** | Xác minh runtime/platform, network, disk/cache, Scene và memory | Vẫn cần test release-like distribution và trạng thái offline/upgrade. |

**Một lỗi kinh điển:** Asset Database mode vẫn load Chapter02 dù server chưa có bundles. QA chỉ nhìn Editor và kết luận “remote đã hoạt động”. Thử từ **Player build với cache sạch** và ghi request tới đúng RemoteLoadPath mới trả lời được.

## 12. Runtime: kiểm tra dung lượng trước khi tải Chapter02

Với một nút “Tải chương 2”, UI nên:

1. Đảm bảo **catalog đã được khởi tạo/kiểm tra theo policy** ở thời điểm an toàn.
2. Gọi `Addressables.GetDownloadSizeAsync` theo **key hoặc label của chapter** để biết số byte còn cần tải đối với cache hiện tại.
3. Nếu size > 0, báo dung lượng cho người chơi và kiểm kết nối/khả năng ghi disk theo hệ hỗ trợ.
4. Gọi `Addressables.DownloadDependenciesAsync`; cập nhật tiến trình bằng `GetDownloadStatus()` thay vì suy bytes từ `PercentComplete` nếu cần progress tải thật.
5. Sau khi dependencies đã tải xong, gọi `Addressables.LoadSceneAsync` để mở Chapter02.
6. Khi rời chapter, gọi `Addressables.UnloadSceneAsync` với **handle SceneInstance hợp lệ** để giải phóng reference đúng.

**GetDownloadSizeAsync trả 0 không nhất thiết có nghĩa “không có chapter”**; thường nghĩa là các dependencies cần thiết đã có sẵn theo cache/locations hiện tại. Asset có thể load từ local bundle hoặc cache remote. Nếu key không tồn tại, operation có thể thất bại; phải kiểm `Status` và debug catalog/keys.

### Ví dụ C# — `RemoteChapterLoader.cs`

Đây là mẫu **một Scene remote tại một thời điểm**, dùng Additive loading để giữ bootstrap UI và thực hiện unload an toàn. Nó không tự quản lý tất cả scene transitions, không dùng trong một popup tạm có thể bị Destroy giữa download.

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.ResourceManagement.ResourceProviders;
using UnityEngine.SceneManagement;

public sealed class RemoteChapterLoader : MonoBehaviour
{
    [SerializeField] private AssetReference chapterScene;

    private AsyncOperationHandle<SceneInstance> sceneHandle;
    private bool hasScene;
    private bool busy;

    public void OpenChapter()
    {
        if (!busy && !hasScene)
            StartCoroutine(DownloadThenOpen());
    }

    public void CloseChapter()
    {
        if (!busy && hasScene)
            StartCoroutine(UnloadCurrentScene());
    }

    private IEnumerator DownloadThenOpen()
    {
        if (chapterScene == null ||
            !chapterScene.RuntimeKeyIsValid())
        {
            Debug.LogError("Chưa gán AssetReference Scene hợp lệ.");
            yield break;
        }

        busy = true;
        object key = chapterScene.RuntimeKey;

        var sizeHandle = Addressables.GetDownloadSizeAsync(key);
        yield return sizeHandle;

        if (sizeHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogError("Không đọc được dung lượng tải.");
            Addressables.Release(sizeHandle);
            busy = false;
            yield break;
        }

        long requiredBytes = sizeHandle.Result;
        Addressables.Release(sizeHandle);
        Debug.Log($"Cần tải thêm: {requiredBytes} bytes");

        if (requiredBytes > 0)
        {
            // false: caller phải Release download handle.
            var download = Addressables.DownloadDependenciesAsync(
                key, false);

            while (!download.IsDone)
            {
                var progress = download.GetDownloadStatus();
                if (progress.TotalBytes > 0)
                {
                    float percent = 100f *
                        progress.DownloadedBytes /
                        progress.TotalBytes;
                    // Demo: production chuyển giá trị sang UI.
                    // Không Debug.Log mỗi frame.
                }
                yield return null;
            }

            bool downloaded =
                download.Status == AsyncOperationStatus.Succeeded;
            Addressables.Release(download);

            if (!downloaded)
            {
                Debug.LogError(
                    "Tải dependencies thất bại. " +
                    "Cho phép Retry hoặc quay lại menu.");
                busy = false;
                yield break;
            }
        }

        sceneHandle = Addressables.LoadSceneAsync(
            key, LoadSceneMode.Additive, true);
        yield return sceneHandle;

        if (sceneHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogError("Load Chapter Scene thất bại.");
            if (sceneHandle.IsValid())
                Addressables.Release(sceneHandle);
            busy = false;
            yield break;
        }

        hasScene = true;
        busy = false;
    }

    private IEnumerator UnloadCurrentScene()
    {
        busy = true;

        // autoReleaseHandle=false để kiểm tra Status rồi
        // chủ động Release handle của operation unload.
        var unload = Addressables.UnloadSceneAsync(
            sceneHandle, false);
        yield return unload;

        if (unload.Status == AsyncOperationStatus.Succeeded)
        {
            hasScene = false;
        }
        else
        {
            Debug.LogError(
                "Unload thất bại; cần đối chiếu Scene state.");
        }

        Addressables.Release(unload);
        busy = false;
    }
}
```

### Cách sử dụng và các giới hạn

- Gán `chapterScene` trong Inspector đến một **Scene Asset đã Addressable**, thuộc group `Remote_Chapter02`. Group phải có đúng Build/Load paths.
- Nút “Tải chương” gọi `OpenChapter()`; nút “Rời chương” gọi `CloseChapter()`. Sắp xếp để bootstrap UI vẫn có thể thao tác khi tải lỗi.
- `GetDownloadSizeAsync` và `DownloadDependenciesAsync` là các operation handles có lifetime riêng; ví dụ **Release** chúng sau khi lấy kết quả. Bộ nhớ/bundle cache đã download không đồng nghĩa bị xóa khỏi đĩa khi Release handle.
- `LoadSceneAsync` trả một `AsyncOperationHandle<SceneInstance>`. Khi đã load thành công, cần unload bằng `Addressables.UnloadSceneAsync`; không tùy ý Release scene handle trước khi unload.
- `GetDownloadStatus().DownloadedBytes/TotalBytes` phản ánh progress tải qua cơ chế handle; thông số có thể còn chứa startup/dependency work và không thay phép đo HTTP bytes của OS/network profiler.
- Với Additive Scene, hệ thống có thể cần `SceneManager.SetActiveScene` nếu gameplay sử dụng active scene, nhưng phải làm **trên main thread và khi SceneInstance.Scene hợp lệ**; ví dụ giữ đơn giản.
- `RemoteChapterLoader` nên do một persistent flow coordinator sở hữu và không bị Destroy giữa download. Production cần lifecycle cancellation, retry budget, scene state reconciliation, user prompt khi tải lớn và giới hạn nhiều yêu cầu đồng thời.
- Nếu game cần **kích hoạt Scene ở thời điểm sau khi preloading**, có thể dùng `activateOnLoad:false` nhưng phải có luồng `SceneInstance.ActivateAsync()` rõ ràng; **đừng bỏ quên scene đang chờ kích hoạt**, vì có thể chặn các load operation khác tùy hệ.

## 13. Thực hành lỗi tải và tải lại trên mạng yếu

| Tình huống | Trạng thái mong đợi | Điều không nên làm |
| --- | --- | --- |
| Mạng bình thường, chapter chưa cache | Có download progress và Scene load thành công | Che màn hình vô hạn không thông báo bytes. |
| Mạng mất trước `GetDownloadSizeAsync` | Thông báo trạng thái lỗi/không chắc chắn, Retry | Coi 0 bytes là “đã tải xong” khi operation fail. |
| Mạng mất sau khi đã tải một phần bundle | Operation có thể fail; khả năng retry/cache tùy downloader/version | Khẳng định luôn tiếp tục từ byte cuối; không phải mọi host/range policy hỗ trợ. |
| CDN 404 một bundle | Log location/bundle ID phù hợp, quay về menu | Xóa mọi cache ngay hoặc ép chuyển sang một profile ngẫu nhiên. |
| CDN trả file không đúng nội dung/hash | Download/load fail; điều tra upload/caching | Gỡ kiểm tra integrity hoặc đổi URL client để lách lỗi. |
| Chapter đã cache | GetDownloadSize có thể 0; vào Scene nhanh | Bảo đảm không còn download nếu app/OS vừa purge cache. |
| Thiết bị gần hết dung lượng | Thông báo cần chỗ trống hoặc báo lỗi tải | Để người dùng chờ mãi khi storage write thất bại. |
| Player đóng app khi đang tải | Khôi phục lại theo policy; không hỏng save | Coi callback/hủy coroutine là bằng chứng toàn bộ dữ liệu đã được ghi. |

**Phân biệt “tải thất bại” và “Scene load thất bại”:** một bundle có thể đã nằm trong cache nhưng thất bại khi deserialize prefab/Scene vì thiếu script hoặc mismatch shader/backend. Ngược lại, một `Addressables.LoadSceneAsync` còn chờ mạng không phải lỗi Unity SceneManager.

## 14. Cập nhật catalog: không đổi khi Scene đang phụ thuộc asset cũ

Khi **remote catalog** được bật và host có bản mới, Player có thể kiểm catalog theo chính sách Addressables (mặc định/auto hoặc thủ công tùy settings/version). Với game có session dài, một cách dễ kiểm là **kiểm tra update ở màn hình menu** và áp khi **không còn remote Scene/assets quan trọng đang được load**.

### Phân tách các bước

1. Khởi tạo Addressables, biết Player build ID và current content version.
2. Nếu kết nối phù hợp, gọi `Addressables.CheckForCatalogUpdates`.
3. Nếu có catalog mới, chọn thời điểm an toàn, hiển thị message cần update.
4. Gọi `Addressables.UpdateCatalogs` theo policy; một số overload có tham số tự dọn bundle cache hoặc auto-release khác nhau theo package version.
5. Kiểm operation success và **đọc lại locations/download sizes**; không giả định bundle mới đã tải xong chỉ vì catalog đã cập nhật.
6. Chọn những chapters muốn predownload, rồi tải dependencies; chỉ mở Scene sau khi dependencies đủ.

**Nguy cơ nếu cập nhật giữa gameplay:** catalog được cập nhật có thể thay location của key trong lúc các handles cũ vẫn giữ bundles/scene instances đang chạy. Không nên tự động thay tham chiếu của object đang active để “nóng” nội dung phức tạp; trước hết thiết kế **safe update point**, unload scene/chapter có chủ đích và kiểm thử tiếp tục session.

### Ví dụ C# — `CatalogUpdateAtMenu.cs`

Ví dụ dùng một nút “Kiểm tra nội dung mới” ở menu (không chạy mọi frame); cần Addressables package tương thích. Chỉ cập nhật catalog, **không** tự mở Chapter02 hoặc biến update catalog thành luồng download toàn bộ chapters.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class CatalogUpdateAtMenu : MonoBehaviour
{
    private bool updating;

    public void CheckAtSafeMenu()
    {
        if (!updating)
            StartCoroutine(CheckAndUpdate());
    }

    private IEnumerator CheckAndUpdate()
    {
        updating = true;

        // false: caller quản lý handle và Release.
        var check = Addressables.CheckForCatalogUpdates(false);
        yield return check;

        if (check.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogWarning("Không kiểm tra được catalog.");
            Addressables.Release(check);
            updating = false;
            yield break;
        }

        List<string> catalogs = check.Result;
        bool needsUpdate =
            catalogs != null && catalogs.Count > 0;

        if (!needsUpdate)
        {
            Addressables.Release(check);
            updating = false;
            yield break;
        }

        // Bảo đảm mọi remote Scene/handle quan trọng
        // đã unload TRƯỚC khi gọi phương thức này.
        var update = Addressables.UpdateCatalogs(
            false, catalogs);
        yield return update;

        if (update.Status == AsyncOperationStatus.Succeeded)
            Debug.Log("Catalog đã cập nhật; kiểm tra download size.");
        else
            Debug.LogError(
                "Cập nhật catalog lỗi; cần Retry theo policy.");

        Addressables.Release(update);
        Addressables.Release(check);
        updating = false;
    }
}
```

**Giới hạn:** sample giả định UI menu đã bảo đảm không có active remote handles liên quan; nó không tự điều phối/khóa toàn hệ tải. Khi cần retry, không gọi vô hạn theo mỗi `Update`. Nếu CDN không kết nối được, có thể tiếp tục dùng nội dung local/cache phù hợp với Player và current catalog theo hợp đồng của game, thay vì tự xóa cache.

**Không tự cấp phép dùng nội dung mới chỉ vì UpdateCatalogs thành công:** content update không thay thế quyền sở hữu DLC, đăng nhập/entitlements hay xác thực server đối với nội dung trả phí.

## 15. Một bản cập nhật nội dung khác việc build lại Player

Cần phân biệt hai tuyến công việc:

| Tuyến | Khi nào dùng? | Kết quả |
| --- | --- | --- |
| **New Player Build + Addressables Build** | Thay C#, serialized types, native plugin, hệ gameplay, Unity version/backend hoặc đổi group contract lớn | Người chơi cần cập nhật Player; có thể kèm catalog/bundles mới. |
| **Content Update Build cho Player đã phát** | Sửa data/texture/audio/scene/prefab có khả năng tương thích với code hiện có | Tạo catalog/bundles mới hoặc cập nhật theo luật content update, publish lên CDN. |

**Không hứa “đổi mọi thứ trong Scene qua CDN được”:** nếu Chapter02 mới chứa component script chưa tồn tại trong Player cũ, scene có thể thiếu component hoặc load lỗi. Tương tự, serialized field names/types, shader variants, Unity version, Addressables package/serialization compatibility, networking prefab IDs và save schema có thể giới hạn việc update asset độc lập.

### Ví dụ có thể là content update

- Thay texture của boss chương 2 bằng biến thể đã hỗ trợ.
- Điều chỉnh AudioClip/animation có cùng contract và giữ đủ dependencies.
- Cập nhật localized text tables/assets hoặc spawn layout trong phạm vi code hiện hữu.

### Ví dụ thường cần Player update

- Viết `NewBossAbility : MonoBehaviour` chưa được biên dịch vào Player.
- Thêm native Android SDK hoặc quyền ở Android Manifest.
- Đổi giao thức giao dịch/cấp thưởng cần server/client version mới.
- Đổi shader code/variants mà Player cũ không có hoặc không thể tải đúng theo pipeline đã chọn.

Mọi ví dụ phải được kiểm trên **Player đã phát thật** với bản content update tương ứng, không chỉ Play Mode của Editor sau khi code đã được thay.

## 16. Content update restrictions và file trạng thái gốc

Addressables hỗ trợ workflow **Update a Previous Build** và lưu một file trạng thái nội dung của build trước, thường có tên **`addressables_content_state.bin`**. File này là bằng chứng của **Player content build đã phát**, giúp công cụ content update xác định những asset/bundle nào đã thay so với release gốc.

### Phân biệt hai chính sách thường gặp

| Content Update Restriction | Ý định | Khi asset thay đổi sau release |
| --- | --- | --- |
| **Cannot Change Post Release** (static group) | Nội dung của group đã phát không nên bị sửa trực tiếp trong bundle đang gắn Player đó | Workflow content update có thể chuyển asset đã đổi sang nhóm remote/update mới để tránh sửa bundle cũ mà Player đang dùng. |
| **Can Change Post Release** (dynamic group) | Group được kỳ vọng có nội dung cập nhật | Build lại bundle chứa thay đổi theo bundle layout; có thể phải tải lại cả bundle lớn, **không phải patch binary vài byte**. |

**Tên checkbox/bối cảnh cụ thể phụ thuộc package version.** Static group không có nghĩa bạn không bao giờ được thay nội dung; nó đặt ra **cách thực hiện content update an toàn cho Player đã phát**. Ngược lại dynamic group không hứa “chỉnh 1 file, chỉ tải đúng file đó”; nếu Pack Together, một asset đổi có thể khiến bundle lớn mang hash mới và phải tải lại.

### Vì sao phải lưu content state file

1. Build Addressables/Player cho một phiên bản được phát hành.
2. **Lưu bản sao** `addressables_content_state.bin` đúng release đó trong artifact storage theo build ID/target/profile.
3. Khi sửa content, dùng **content state của Player đã phát** làm input cho workflow **Check for Content Update Restrictions / Update a Previous Build** theo menu package/version.
4. Build content update và kiểm remote output/catalog/hash.
5. Test **Player cũ đã cài** có thể nhận nội dung mới mà không cần cài Player mới.

**Không tự tạo lại `addressables_content_state.bin` bằng một Addressables full build mới rồi gọi đó là trạng thái release cũ.** Làm vậy mất cơ sở so sánh. File state là một **artifact cần giữ** theo mỗi Player release/target liên quan, không phải file người dùng phải tải hoặc bí mật có thể thay cho server auth.

### Khi thêm group/asset mới

Một số thay đổi layout/group labels/build paths có tác động lớn lên content update và compatibility. Trước khi áp, kiểm:

- Entry/key cũ còn hoạt động cho Player phiên bản cũ?
- Bundle local đã nằm trong Player có bị sửa không? Nếu có, cần phương án remote replacement phù hợp workflow.
- Asset dependency mới có được Player cũ deserialize/instantiate?
- Catalog mới có trỏ đến remote bundle đã publish đầy đủ?
- Cache/disk còn giữ bundles cũ mà Player cũ có thể cần?

## 17. Cập nhật không phải binary delta patch: tính dung lượng thật

Giả sử Chapter02 nằm trong một bundle Pack Together nặng **90 MiB**. Một texture 2 MiB đổi nhưng bundle được build lại với tên/hash mới; Player có thể cần tải bundle 90 MiB (trừ khi có cơ chế delta delivery riêng ở ngoài Addressables). Không được tuyên bố “patch chỉ 2 MiB” dựa vào kích thước source asset đã đổi.

```text
Người chơi đã cache Chapter02 v1:
  bundle v1 = 90 MiB

Nhóm đổi một texture 2 MiB, build content update:
  bundle v2 = 91 MiB (giả định)

Khi catalog tham chiếu v2:
  download requirement có thể ~91 MiB,
  không tự động là 2 MiB.
```

Ngược lại, nếu texture được pack vào bundle riêng ~3 MiB và các dependencies còn giữ, lượng tải lại có thể nhỏ hơn. Nhưng quá nhiều bundle nhỏ cũng tăng requests, metadata, CPU mount/load và thời gian build. Cần **đo trên catalog/cached Player thật**.

### Bài học khi chọn bundle mode

Đừng tối ưu chỉ **download update size** mà bỏ qua số requests, memory, startup, dependencies và culling. Một kế hoạch tốt cân bằng:

- Những assets **cùng thay đổi cùng lúc** có thể gom với nhau.
- Những assets **dùng chung nhiều chương** có thể tách shared để tránh duplicate.
- Những assets **rất lớn và độc lập** thường đáng cân nhắc pack riêng.
- Những assets phải **offline-first** không được để dependency tải từ CDN.
- Những assets có **update frequency cao** không nên bị gắn vào bundle lớn và tĩnh nếu nhu cầu cập nhật thật sự thường xuyên.

## 18. Triển khai CDN không làm hỏng Player cũ

Một quy trình publish đáng tin cậy cần **versioned artifacts** và **thứ tự upload đúng**:

```text
1. Build content update đúng target và content state của Player đã phát
2. Stage remote bundles ở đường URL versioned/immutable
3. Kiểm file tồn tại, bytes/hash/headers và quyền truy cập
4. Stage catalog + hash, kiểm nội dung catalog trỏ bundle đúng
5. Promote catalog mới theo policy phát hành đã kiểm thử
6. Giữ bundles cũ trong thời hạn cần thiết cho Player/catalog cũ
7. Theo dõi 404/403/download failures và khả năng rollback
```

### CDN caching theo loại artifact

| Artifact | Chính sách gợi ý | Rủi ro nếu làm sai |
| --- | --- | --- |
| **Bundle có tên/hash theo nội dung** | URL immutable, cache dài theo policy | Ghi đè bytes tại cùng URL có thể khiến cache cũ và mới không nhất quán. |
| **Catalog/hash endpoint có thể cập nhật** | Cache phù hợp quy trình check, CDN revalidation/invalidations | Cache stale khiến Player không thấy update, hoặc catalog mới xuất hiện trước bundle. |
| **Bootstrap URL/index** | Có kiểm soát phiên bản/rollout và khả năng rollback | Player cũ có thể bị ép sang catalog không tương thích. |
| **Addressables metadata/manifest** | Gắn build ID và đường target/platform | Mất khả năng đối soát local/remote build. |

Với WebGL, máy chủ phải hỗ trợ **CORS** khi Player cần tải từ origin khác và phải trả `Content-Encoding` phù hợp nếu bundle/wasm/js được phục vụ ở định dạng nén có yêu cầu. Với Android/iOS/desktop, cũng cần TLS, HTTP status, range/cache policy nếu áp dụng. Không giả định một CDN profile hợp lệ trên desktop sẽ hoạt động hệt trên WebGL browser.

**Rollback cần chiến lược:** nếu catalog v2 bị lỗi, chỉ thay lại pointer catalog v1 khi các bundles v1 và compatibility còn nguyên. Nếu player đã dùng assets v2 vào save schema không tương thích, rollback nội dung có thể vẫn không đảo ngược dữ liệu; phải test trước.

## 19. Cách chọn Profile theo Dev/Staging/Production mà không nhầm môi trường

| Tình huống | Profile/build đúng | Dấu hiệu lỗi nếu chọn sai |
| --- | --- | --- |
| Dev sửa Chapter02 local và chạy Editor | Dev + Use Asset Database cho vòng lặp nhanh | Editor vẫn chạy dù CDN thật chưa có file. |
| QA test deploy nội dung thật | Staging + Use Existing Build/Player build | Player trỏ dev CDN hoặc content stale. |
| Release Player R42 | Production profile + asset/Player build đã khóa | Player đã phát trỏ staging URL, leak test content. |
| Hotfix nội dung của Player R42 đã phát | Dùng content state gốc R42/target và đúng Production paths | Catalog build lại như Player mới làm R42 tải sai bundle. |
| Test Android và iOS | Build Addressables content đúng target từng platform | iOS cố tải bundle serialize cho Android, load thất bại. |
| Test remote cache | Player + cache đã chuẩn bị đúng tình huống | Editor Asset Database mode che mọi lỗi URL. |

**Đổi profile ngay trước thao tác build** cần được ghi trong manifest/CI log. Khi dùng build server, tốt nhất dùng **config được quản lý phiên bản và kiểm giá trị đã resolve** thay vì dựa vào lựa chọn dropdown còn sót trong Editor của một developer.

### Không đưa thông tin bí mật vào URL

Nếu nội dung cần entitlement, auth và quyền tải phải nằm trong hệ được thiết kế an toàn. URL bundle có thể xuất hiện trong log, catalog hoặc thiết bị client; không nhét private API key hoặc credentials của object storage vào đó. Token tạm nếu có cần TTL, giới hạn quyền, cách refresh phù hợp và không log nguyên token.

## 20. Phép thử “không mạng” kiểm đúng ranh giới local/remote

Một bài kiểm tra rất mạnh là thử **trên thiết bị không có cache remote**, sau đó tắt mạng:

1. Cài Player mới trên thiết bị test sạch.
2. Kiểm bootstrap/MainMenu và Chapter01 mở được offline.
3. Bấm Chapter02: UI hiện “Cần tải nội dung” và báo trạng thái mạng, không crash.
4. Bật mạng, tải Chapter02 và vào Scene; ghi download bytes/cache footprint.
5. Thoát về menu và đóng app; tắt mạng, mở lại Chapter02 đã cache.
6. Nếu offline cache hợp lệ, Chapter02 có thể load; nếu OS hoặc cleanup đã xóa cache, UI phải quay về luồng tải phù hợp thay vì hỏng tiến trình.

**Nếu Chapter01 offline lỗi:** xem LocalBuild/Load paths, remote shared dependencies và built-in references. Đừng gắn toàn bộ game vào Resources hoặc phát hành lại mọi chapter chỉ để “vá” một remote dependency không chủ ý.

### Lưu ý về cache

Cached AssetBundles có thể được Unity/OS dọn theo chính sách; `Addressables.CleanBundleCache` hoặc các API cache khác có thể loại bundles không còn được catalog hiện hành tham chiếu, tùy package/version và flags. Không xóa cache trong lúc Scene đang cần asset đó. Đối với thiết bị dung lượng thấp, thiết kế cleanup **sau khi unload và ở thời điểm an toàn**, với cảnh báo/khả năng tải lại.

## 21. Quản lý vòng đời asset, Scene và Prefab sau download

Addressables uses **reference-counted operation handles**; việc tự ý hủy `GameObject` hoặc gọi `Resources.UnloadUnusedAssets` không thay đúng cơ chế sở hữu handle.

| Hoạt động | API thường dùng | Quy tắc lifecycle |
| --- | --- | --- |
| Load một asset (prefab, material, audio) | `Addressables.LoadAssetAsync<T>` | Release handle khi mọi bên dùng xong. |
| Instantiate một Prefab quản lý bởi Addressables | `Addressables.InstantiateAsync` | `Addressables.ReleaseInstance` khi object đã được tạo qua API này, theo overload phù hợp. |
| Download dependencies | `Addressables.DownloadDependenciesAsync` | Release operation handle; cache có lifetime riêng. |
| Load Scene | `Addressables.LoadSceneAsync` | Giữ scene handle tới khi unload bằng `Addressables.UnloadSceneAsync`. |
| Kiểm/tải catalog update | `CheckForCatalogUpdates` / `UpdateCatalogs` | Chạy ở safe point, Release handles và không cập nhật giữa các Scene dùng bundle cũ. |
| Check bytes cần tải | `GetDownloadSizeAsync` | Release handle sau khi đọc Result/Status. |

**Dễ sai:** một hệ factory `LoadAssetAsync<GameObject>` lấy prefab rồi `Instantiate(prefab)` nhiều lần. Nếu release prefab handle khi các instances còn cần textures/meshes, có thể giải phóng dependencies quá sớm hoặc gặp trạng thái không rõ. Cần quản lý owner của handle trong suốt lifecycle instances hoặc dùng `Addressables.InstantiateAsync` phù hợp.

### Khác biệt giữa bundle cache, memory và Scene ownership

Bundle có trong **cache trên đĩa** không nghĩa toàn bộ texture/mesh luôn nằm trong RAM. Ngược lại, một asset đang được instantiate có thể giữ object reference dù handle đã bị giải phóng sai cách. Ghi **disk cache size**, **peak memory**, **loaded Scene count** và **handle ownership** bằng các nguồn dữ liệu khác nhau.

## 22. Cập nhật content trong phiên multiplayer hoặc save đang chạy

Nếu game có Netcode session và nhiều client, content update có thể thay enemy prefab, map collision hoặc hitbox. Khi mỗi người dùng catalog khác nhau, trò chơi có thể **desync/thiếu AssetReference** dù cùng game version.

### Quy tắc phiên chơi

- Định nghĩa **content version/manifest ID** được phép tham gia một session.
- Trước khi host bắt đầu trận, yêu cầu các client có nội dung tương thích; nếu không, cập nhật ở lobby trước.
- Không cập nhật catalog/Scene dependencies trong lúc trận đang chạy trừ khi game có **protocol và đồng bộ chuyển đổi phiên bản** riêng.
- Save metadata không được phụ thuộc mù quáng vào việc address string tồn tại mãi; có version/migration policy cho asset đã bị đổi tên/xóa.
- Khi đổi Scene remote, unload và release đúng lúc; không giữ 2 phiên bản texture/bundle trong RAM vô hạn.

**Addressables catalog không phải nguồn authority gameplay:** nó chỉ nói asset ở đâu, không xác minh quyền mua DLC, anti-cheat hoặc trạng thái server. Backend/session contract và catalog compatibility là hai lớp riêng.

## 23. Đo ba ngân sách: gói cài, lần tải đầu và hotfix

Tách các câu hỏi ra:

| Ngân sách | Cách đo | Vì sao không được trộn |
| --- | --- | --- |
| **Base Player package** | Bytes APK/AAB/IPA/desktop/WebGL artifact theo target cụ thể | AAB upload bytes khác Play Store download, IL2CPP/runtime có thể chiếm phần lớn. |
| **First-time chapter download** | `GetDownloadSizeAsync` + network bytes thực/HTTP; đo cache sạch | Có thể có shared dependencies, CDN compression và request overhead. |
| **Content update download** | Cùng Player đã cài nhưng catalog cũ và cache trước update | Không bằng kích thước asset source vừa thay, cũng không bằng size tổng remote catalog. |
| **Installed disk footprint/cache** | OS/device storage và cache APIs phù hợp | Không tương đương gói nén hoặc RAM. |
| **Runtime peak memory** | Unity Memory Profiler + OS process footprint trên thiết bị | Không thể suy bằng cách cộng file .bundle trên đĩa. |

Đặt ngân sách nên cân bằng “nhanh vào game” và “không bất ngờ tải nhiều”: ví dụ base ≤180 MiB, Chapter02 lần đầu ≤120 MiB, hotfix ≤30 MiB trên mạng mục tiêu. Đây chỉ là **ngưỡng do bài học tự giả định**, không phải chuẩn của Unity/Play Store.

### Một phép tính minh họa

Giả sử chuyển Chapter02 từ Player sang remote:

```text
Player cũ: 265 MiB
Player mới: 178 MiB
Remote Chapter02: 92 MiB

Giảm artifact cài ban đầu = 265 - 178 = 87 MiB
Nếu người chơi vào Chapter02:
  có thể cần tải thêm 92 MiB (và dependencies)
  không được kết luận 178 + 92 = installed RAM.
```

Trong thực tế, build compression, duplicated dependencies và platform splitting khiến số giảm **không nhất thiết bằng** số remote bundles được tạo. Cần BuildReport, artifact size và Player download measurements để đối soát.

## 24. Một kịch bản sai: cập nhật texture nhỏ nhưng tốn tải lại

| Bản | Bundle Layout | Thay đổi | Lượng remote cần tải lại theo ví dụ |
| --- | --- | --- | --- |
| **A** | Chapter02 Pack Together 90 MiB | Texture boss đổi 2 MiB | Gần 90 MiB vì bundle mang hash mới. |
| **B** | Boss texture bundle riêng 3 MiB, các dependencies không đổi | Cùng texture đổi | Khoảng 3 MiB nếu catalog/dep graph giữ đúng. |
| **C** | Mỗi texture trong một bundle nhỏ nhưng shared assets bị lặp | Cùng texture đổi | Có thể nhiều requests/duplicate; không mặc định tốt hơn B. |

Các số là **ví dụ giả định** theo bundle layout. Muốn biết thực tế, xem **Build Layout Report**, remote output trước/sau, cache state và `GetDownloadSizeAsync` trên Player đã nhận catalog mới. Không so chỉ bằng số lượng file trong project.

### Khi nào phải đổi cả cấu trúc?

Nếu frequent hotfix khiến một bundle lớn liên tục tải lại, cân nhắc:

1. Tách asset có tần suất thay đổi cao vào group/bundle có phạm vi nhỏ.
2. Tách shared dependencies để không tạo bản sao trong nhiều chapter.
3. Chọn packing mode phù hợp, không tách quá nhỏ gây network overhead.
4. Giữ catalog và URL versioning rõ; thử Player cũ trước khi deploy.
5. Đặt ngưỡng download/update theo điều kiện mạng của người chơi thay vì chỉ mục tiêu APK size.

## 25. Ví dụ Editor C#: audit nhóm và đường resolved

Một validation script **chỉ đọc** cấu hình Addressables giúp nhóm tránh xuất nhầm remote content sang Staging. Ví dụ sau cần **Addressables package editor assemblies**; đặt trong `Assets/Editor` nếu người học tự áp dụng. Nó **không sửa group/profile**, chỉ in ra đường Build/Load đã resolve của những groups có `BundledAssetGroupSchema`.

### `AddressablesGroupPathAudit.cs`

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.AddressableAssets;
using UnityEditor.AddressableAssets.Settings;
using UnityEditor.AddressableAssets.Settings.GroupSchemas;
using UnityEngine;

public static class AddressablesGroupPathAudit
{
    [MenuItem("Tools/Addressables/Audit Group Paths")]
    public static void Audit()
    {
        AddressableAssetSettings settings =
            AddressableAssetSettingsDefaultObject.Settings;

        if (settings == null)
        {
            Debug.LogError("Chưa có Addressables settings.");
            return;
        }

        Debug.Log(
            $"[ADDR] Active profile id={settings.activeProfileId}");

        foreach (AddressableAssetGroup group in settings.groups)
        {
            if (group == null)
                continue;

            BundledAssetGroupSchema schema =
                group.GetSchema<BundledAssetGroupSchema>();
            if (schema == null)
                continue;

            string buildPath = schema.BuildPath.GetValue(settings);
            string loadPath = schema.LoadPath.GetValue(settings);
            var contentUpdate =
                group.GetSchema<ContentUpdateGroupSchema>();

            string policy = contentUpdate == null
                ? "no content update schema"
                : contentUpdate.StaticContent
                    ? "Cannot Change Post Release"
                    : "Can Change Post Release";

            Debug.Log(
                $"[ADDR] group={group.Name}; " +
                $"build={buildPath}; load={loadPath}; " +
                $"updatePolicy={policy}");
        }
    }
}
#endif
```

**Mục đích:** phát hiện Remote_Chapter02 vẫn resolve tới dev CDN trong một release candidate, hoặc group local đang dùng remote path. Cần lưu build manifest/provenance của **Profile được dùng khi tạo content**.

**Giới hạn:** chỉ đọc group settings, không chứng minh URL thực sự tồn tại hoặc catalog có đủ bundles. Không tự sửa setting khi audit. Nếu package version thay signature của `GetValue` hoặc tên schema/property, điều chỉnh đúng với version được khóa trước khi biên dịch. Với CI, nên thêm rule so sánh resolved paths với allowlist domain/profile và báo FAIL có chủ đích, thay vì chỉ ghi log.

## 26. Trường hợp CDN hỏng: quy trình điều tra có thứ tự

### Khi một máy báo Chapter02 không tải được

1. Ghi **Player build ID, platform, Addressables catalog version, key và Profile-derived URL**. Không log token nhạy cảm.
2. Kiểm `GetDownloadSizeAsync` trả success hay fail; không diễn giải `0 bytes` nếu operation fail.
3. Kiểm network status: DNS/TLS, 403/404/5xx, CORS (WebGL), download timeout, storage failures.
4. So remote catalog location với **bundles đã upload ở CDN**: đúng target, URL version, hash/file bytes, cache headers.
5. Nếu chỉ Player cũ lỗi, điều tra **catalog compatibility và retention của bundles cũ**.
6. Nếu download xong nhưng Scene load lỗi, xem **missing script/shader/material/serialization mismatch**, không chỉ HTTP.
7. Nếu offline chạy được ở máy khác, kiểm **cache hit**: máy đó có thể đang dùng bundles đã tải trước và che lỗi CDN.
8. Nếu cập nhật catalog đang lúc Scene active, xem **handle lifecycle** và policy safe update point.

### Bảng triệu chứng

| Hiện tượng | Khả năng | Hành động |
| --- | --- | --- |
| Editor vào Chapter02, Player mới lỗi | Asset Database mode che thiếu bundle/CDN | Build Addressables/Player thật, test cache sạch và request URLs. |
| Player báo address key không tồn tại | Catalog thiếu key/nhầm catalog/đổi address | Kiểm catalog contents, key naming và release compatibility. |
| Trình duyệt WebGL bị CORS | CDN không cho origin/game request đúng policy | Cấu hình CORS server; thử browser thực, không sửa client để bypass browser security. |
| Bundle GET 404 sau catalog update | Publish catalog trước bundle hoặc dọn file cũ quá sớm | Upload bundles trước, giữ retention và rollback catalog nếu cần. |
| Bundle bị tải lại dù đã tải | Hash/name/catalog/caching thay, cache bị xóa, version đổi | So download status/URLs/cache events; không kết luận loader lỗi. |
| Chapter01 offline không mở được | Local Scene phụ thuộc shared remote asset | Audit dependencies và đưa asset thiết yếu vào local. |
| Hotfix 2 MiB tạo download 90 MiB | Asset nằm trong Pack Together bundle lớn | So Build Layout và chọn packing granularity phù hợp. |
| Đổi Production profile nhưng Player vẫn gọi staging | Profile chỉ áp lúc build, Player/catalog cũ còn URL | Build lại đúng môi trường, kiểm resolved addresses và file thật. |
| Chapter02 sau update thiếu component | Script/type không có trong Player cũ | Tạo Player release tương thích; không cố fix chỉ bằng CDN. |
| Sau unload nhiều Scene RAM không giảm | Handle/ref count còn giữ, asset lifecycle chưa dọn | Kiểm Addressables Event Viewer, Memory Profiler, Scene refs và cache khác RAM. |

## 27. Ma trận QA tách local và remote

| Mã | Tình huống | Dấu hiệu PASS |
| --- | --- | --- |
| A01 | Player mới, không mạng, cache sạch | Bootstrap/Menu và Chapter01 local hoạt động như hợp đồng offline-first. |
| A02 | Không mạng, bấm Chapter02 chưa cache | Có thông báo tải thất bại/Retry, không crash hoặc màn đen. |
| A03 | Bật mạng, tải Chapter02 lần đầu | Download size/progress hợp lý, đúng catalog/group/profile, Scene vào được. |
| A04 | Thoát Chapter02, vào lại khi có cache | Không tải bundle không đổi ngoài dự kiến, lifecycle đúng. |
| A05 | Tắt mạng sau khi đã cache Chapter02 | Scene mở offline nếu cache còn hợp lệ; nếu cache bị dọn có fallback rõ. |
| A06 | Android vs iOS vs Windows remote output | Không trỏ tới bundles của target khác; mỗi target có catalog/dependencies hợp lệ. |
| A07 | Build profile Dev/Staging/Production | URL/load paths resolve đúng môi trường và không chứa secret. |
| A08 | Nhầm profile Staging vào release (negative test) | Audit/gate phát hiện và chặn phát hành. |
| A09 | Remote catalog + hash mới | Player nhận update ở safe menu theo policy. |
| A10 | Catalog mới nhưng bundle chưa upload (negative test) | Test chặn rollout, game giữ UI/fallback và log 404 có thể điều tra. |
| A11 | Chỉ đổi texture Chapter02, không đổi code | Player cũ nhận đúng content update, không missing script. |
| A12 | Thay C# component chưa có trong Player (negative test) | Compatibility gate từ chối content-only update. |
| A13 | Static group `Cannot Change Post Release` | Dùng workflow content update state file đúng, không sửa local bundle đã phát. |
| A14 | Dynamic remote group `Can Change Post Release` | Tính đúng download bundle mới; không nhầm asset delta với bundle delta. |
| A15 | Content update từ content state sai phiên bản | CI phát hiện mismatch và dừng, không publish catalog. |
| A16 | Catalog cũ/Player cũ sau rollout | Old bundle URLs vẫn hoạt động theo retention policy. |
| A17 | CDN cache stale hoặc 304 sai version | Kiểm catalog/hash/cache headers, không bỏ qua update ngoài ý muốn. |
| A18 | CDN 403/404/5xx hoặc TLS lỗi | UI Retry và lỗi phân loại rõ, không leak credentials. |
| A19 | Mạng mất giữa `DownloadDependenciesAsync` | Không báo thành công sai; Retry theo policy, không phá save. |
| A20 | Thiết bị gần đầy ổ đĩa | Có cảnh báo và xử lý lỗi tải/cache, không treo vô hạn. |
| A21 | Scene Additive load/unload lặp 10 lần | Không giữ handles/Scene/material ngoài dự kiến; memory đo trên Player. |
| A22 | Đổi Scene khi catalog đang có update | Update chỉ ở safe point, không làm hỏng active assets. |
| A23 | Local Scene/built-in refs vs Addressables | Không duplicate bundles/resources ngoài budget, đúng Build Layout. |
| A24 | New build address rename/remove | Client cũ vẫn xử lý key hợp lệ hoặc có migration/compatibility policy. |
| A25 | WebGL cross-origin CDN | CORS/Content-Encoding/Type/cache đúng trên ít nhất hai browsers trong scope. |
| A26 | Remote Chapter02 nhiều texture/AudioClip | Đo first-download, cache disk, peak memory và frame pacing trên thiết bị. |
| A27 | App background/OS kill giữa download | Resume/retry đúng policy, không hỏng state người chơi. |
| A28 | Multiplayer lobby cùng content version | Các client vào trận có catalog/asset contract tương thích. |
| A29 | Quyền DLC hoặc content trả phí | Backend entitlement độc lập; CDN access/catalog không tự cấp quyền. |
| A30 | Release artifact cuối vs staging QA | Player ID, catalog URLs, bundle hashes và content state đều khớp mốc đã phê duyệt. |

**Bằng chứng cho từng ca:** Unity + Addressables package version, platform/device/OS, Player build ID, catalog hash/version nếu có, Profile resolved paths, bundle IDs, network/cache trạng thái, download bytes, file/artifact hashes, raw logs redacted và PASS/FAIL/N/A. Chỉ test trong Editor phải được đánh dấu là **Editor verification**, không coi như thiết bị thực.

## 28. Bài tập: chuyển Chapter02 sang remote và hotfix texture

**Dữ kiện giả định:** một game Unity có bootstrap/menu, Chapter01 offline-first và Chapter02/03 ở gói cài cũ. Nhóm quyết định chuyển Chapter02/03 sang remote bằng Addressables. Đặt tên groups `Local_Bootstrap`, `Local_Chapter01`, `Shared_Gameplay`, `Remote_Chapter02` và `Remote_Chapter03`; Profile phát hành dùng HTTPS CDN và đường có biến `[BuildTarget]`.

Cho số liệu để tính, cùng một build target, nguồn content và điều kiện build:

| Thước đo | Giá trị |
| --- | ---: |
| Player cũ có tất cả chương | **265 MiB** |
| Player mới giữ local + bootstrap/chương 1 | **178 MiB** |
| Chapter02 remote (đã đóng bundle) | **92 MiB** |
| Chapter03 remote (đã đóng bundle) | **65 MiB** |
| Shared dependency được đóng local | **14 MiB** (đã nằm trong Player 178 MiB, **không cộng thêm**) |
| Chapter02 Pack Together trước hotfix | **90 MiB** |
| Texture boss cần thay | **2 MiB source asset** |
| Chapter02 Pack Together sau hotfix | **91 MiB** |
| Định mức hotfix download đề bài | **≤30 MiB** |
| Định mức Player artifact | **≤180 MiB** |

Giả định Player mới/Chapters remote vẫn dùng **cùng contract C# và serialized types**, không có giới hạn mới về entitlement. Chapter02/03 là **hai nội dung tải theo nhu cầu**: người chơi mới không buộc tải cả hai ngay. Các số remote chỉ tính **bundle bytes minh họa**, chưa gồm network overhead và không phải số đo download thực của thiết bị. Khi cập nhật hotfix, người chơi đã cache bản Chapter02 cũ nhưng chưa có bundle mới.

### Yêu cầu

1. Chọn group + Build/Load paths cho bootstrap, Chapter01 và Chapter02/03. Làm thế nào để Chapter01 vẫn chơi được offline khi shared dependency dùng bởi Chapter02?
2. Giải thích vì sao `RemoteBuildPath` là output trên build agent còn `RemoteLoadPath` phải là URL client có thể truy cập; Profile Production khác Staging ở đâu?
3. Tính mức giảm Player artifact từ **265 xuống 178 MiB** và tỷ lệ %. Có đạt ngân sách **≤180 MiB** không? Vì sao không lấy `178 + 92 + 65 + 14` làm “RAM cần dùng”?
4. Người chơi chỉ tải Chapter02: nêu nội dung remote nào cần tải và vì sao `GetDownloadSizeAsync` thực có thể khác 92 MiB tùy cache/dependencies.
5. Với hotfix texture 2 MiB trong bundle Pack Together từ 90 thành 91 MiB, nếu bundle mới có hash khác và không có delta delivery khác, lượng tải lại minh họa là bao nhiêu? Có đạt ngân sách hotfix 30 MiB?
6. Đề xuất cách tách texture boss thành bundle riêng, nhưng nêu thêm ít nhất hai trade-offs khi có quá nhiều bundles.
7. Liệt kê workflow **Build Remote Catalog**, upload bundles trước catalog/hash, lưu `addressables_content_state.bin` và tạo content update cho Player đã phát.
8. Viết sáu ca test gồm offline-first, first download, cached reload, catalog update, thiếu bundle trên CDN và Scene unload/handle leak.
9. Nêu một thay đổi **không nên** xử lý bằng content-only update dù Scene/Prefab nằm trong remote group.
10. Nếu Player R42 đã phát trỏ đến `Staging` do sai Profile, giải thích vì sao chỉ đổi dropdown Production trên Editor hôm nay **không tự sửa** binary đang được người chơi cài.

### Tự đối chiếu

- **Player giảm:** `265 - 178 = 87 MiB`, tỷ lệ `87/265 ×100 ≈32,83%`. Player mới **178 ≤180 MiB**, đạt riêng ngân sách artifact.
- **Shared 14 MiB** đã nằm trong Player mới, **không cộng thêm**. Các bundles remote được tải vào cache/on-demand, không đồng nhất với RAM đang sử dụng. Khi chỉ tải Chapter02, không cần kéo Chapter03 trừ khi catalog/dependencies vô tình tham chiếu nó.
- **Chapter02 lần đầu:** giả định khoảng **92 MiB remote bundles**, nhưng `GetDownloadSizeAsync` cần xét bundle dependencies và cache, nên phải kiểm trên Player thật; một số asset/local shared đã tồn tại.
- **Hotfix Pack Together:** có thể cần tải lại **~91 MiB**, vượt ngân sách **30 MiB** khoảng **61 MiB**. Kích thước texture 2 MiB không phải download delta. Muốn nhỏ hơn, cân nhắc bundle riêng cho texture thường đổi, nhưng tăng số requests và quản lý dependency/catalog.
- **Profile:** Local group dùng `LocalBuildPath/LocalLoadPath`; Remote group dùng `RemoteBuildPath/RemoteLoadPath`. Profile Production phải được áp **trong quá trình build/deploy**, không sửa Player đã phát bằng một dropdown.
- **Content update:** giữ state file của Player gốc, build update đúng phiên bản/target, upload bundles trước, publish catalog/hash sau, test Player cũ với cache hiện có. Thêm script gameplay mới thường yêu cầu Player release.
- **Release readiness:** ngân sách Player đạt **không đồng nghĩa** gói nội dung hotfix đạt hoặc game hoạt động offline. Cần cả phép đo download/cache, kiểm dependencies và QA trên thiết bị.

## 29. Những hiểu nhầm hay gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Remote group làm Player tự tải content khi mở app.” | Runtime chỉ tải khi có location/request/catalog workflow và dependencies cần thiết. |
| “Addressable nghĩa là asset không nằm trong Player.” | Asset ở local group có thể được đóng trong Player; reference khác có thể kéo bản sao. |
| “Profile Production sẽ tự biến mọi group thành remote.” | Group Build/Load paths quyết định local/remote; Profile resolve biến tương ứng. |
| “RemoteBuildPath và RemoteLoadPath đều là URL.” | Build path thường là output thư mục trên build machine; load path là runtime URL. |
| “Đã build Addressables là CDN đã có file.” | Phải deploy và kiểm catalog/bundles thật trên server. |
| “Play Mode Asset Database vào được Scene là remote publish PASS.” | Editor có thể load trực tiếp source assets; cần Player/use existing build + network. |
| “Local Scene có thể tham chiếu shared remote mà vẫn chắc chắn offline.” | Offline-first đòi mọi dependency thiết yếu có đường local. |
| “Một Chapter nhất định là một bundle.” | Bundle layout phụ thuộc Bundle Mode, group entries và dependencies. |
| “Update texture 2 MiB chỉ tải 2 MiB.” | Bundle được đổi hash có thể cần tải lại cả 90+ MiB. |
| “Đổi C# script trong remote Prefab là hotfix không cần Player.” | Player cũ không có code/type mới; phải kiểm compatibility, thường cần Player build. |
| “Đổi Addressables Profile trong Editor sửa URL của Player đã cài.” | Profile là đầu vào build; binary/catalog đã phát không tự thay. |
| “Cache đã có là nội dung được bảo đảm vĩnh viễn.” | Cache có thể bị cleanup/OS xóa; cần fallback và lại tải nếu cần. |
| “Release download handle làm xóa bundle đã tải.” | Handle lifetime, RAM asset refs và cache trên đĩa là các cơ chế khác nhau. |
| “Catalog update là tải xong mọi Chapter.” | Catalog update chủ yếu đổi locations; chapter bundles có thể vẫn cần download. |
| “Build succeeded nghĩa là content update an toàn cho mọi Player cũ.” | Cần thử từng compatibility target/catalog state/bundles và Player build cũ. |
| “Xóa bundles cũ sau publish sẽ tiết kiệm chi phí mà không ảnh hưởng.” | Player/catalog cũ hoặc cache miss có thể vẫn cần bundle cũ. |

## 30. Checklist bàn giao thiết kế groups và profiles

| Câu hỏi | Dấu hiệu hoàn thành |
| --- | --- |
| Đã định nghĩa yêu cầu offline-first chưa? | Bootstrap và Chapter01 có đủ local dependencies. |
| Nội dung local và remote đã phân nhóm rõ chưa? | Groups, keys/labels, Bundle Mode và Build/Load paths có chủ sở hữu. |
| Shared assets được kiểm duplication chưa? | Build Layout/Analyze không có bản sao bất ngờ gây tăng base/download. |
| Scene remote có bị liệt kê đồng thời trong Player Scenes không? | Không vô tình đóng trùng Scene/asset vào base build. |
| Profile Dev/Staging/Production đã được resolve đúng chưa? | Đường local đúng, HTTPS CDN đúng target/version, không chứa secret. |
| Remote catalog/hash có được quản lý không? | Player biết locations cập nhật, có quy trình check và rollback. |
| Addressables build artifacts có được lưu theo version không? | Có remote/local outputs, content state file, Player build ID và hashes. |
| Upload/publish có đúng thứ tự không? | Bundles kiểm xong mới expose catalog mới; giữ retention cho Player cũ. |
| Editor vs Player test có phân biệt không? | Asset Database/Simulate không được coi là CDN/device proof. |
| Download progress/offline error có UI không? | Người chơi biết dung lượng, trạng thái và lựa chọn Retry/quay về. |
| Scene/Prefab handles có được release đúng không? | Không leaks qua nhiều lần load/unload, không release khi vẫn còn instance dùng. |
| Content update có dùng state file đúng release không? | Không build update từ state tự tái tạo sai mốc. |
| Player cũ có đọc được catalog/asset mới không? | Không thêm managed scripts/types thiếu trong binary cũ, đã test compatibility. |
| Có tách size tải, size cài và RAM không? | Có ngân sách và nguồn đo riêng trên thiết bị target. |
| Có test CDN/cache/offline/platform không? | HTTP/CORS/TLS, cache, thiếu dung lượng và wrong-target bundle đều được thử. |

**Ghi nhớ:** Addressables là công cụ quản lý **địa chỉ nội dung, cách đóng AssetBundle và nơi Player tải nội dung**, không phải nút “biến mọi asset thành DLC” hoặc hệ sửa code sau phát hành. Hãy giữ **bootstrap + nội dung offline thiết yếu ở local groups**, chia **chương tải theo nhu cầu thành remote groups**, dùng **Profiles** để ràng buộc Build Path và Load Path của từng môi trường, rồi quản lý **catalog/hash/content state** cho các lần cập nhật. Thành công chỉ được chứng minh khi Player cài thật có thể mở nội dung local offline, tải Scene remote đúng CDN, cập nhật mà không phá Player cũ và giải phóng tài nguyên đúng lifecycle — với **download bytes, bộ nhớ và cache** được đo riêng.
