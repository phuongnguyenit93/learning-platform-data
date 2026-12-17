# Quản lý tài nguyên kèm theo và nội dung tải từ xa trong Unity

> **Chương:** Build và đóng gói  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity bằng scene, GameObject, prefab, C#/MonoBehaviour; tích hợp hình ảnh, âm thanh, vật lý, quản lý tài nguyên và đo hiệu năng trên PC/Android. Bài tập trung vào **nội dung đóng gói cùng ứng dụng và nội dung được phát hành sau bằng máy chủ/CDN**, không biến việc tải asset thành cơ chế cập nhật mã thực thi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại tài nguyên thành **built-in**, **StreamingAssets**, **Resources**, **Addressables local/remote** và **AssetBundles**, giải thích khi nào mỗi loại phù hợp.
2. Tổ chức một **bản cài chạy offline ở mức tối thiểu** và các gói nội dung tải thêm theo scene, nhân vật, âm thanh hoặc mùa sự kiện.
3. Thiết kế **remote catalog, version, asset bundle hash, cache và CDN path** mà không cập nhật nhầm dữ liệu của bản ứng dụng không tương thích.
4. Hiểu vòng đời `GetDownloadSizeAsync` → `DownloadDependenciesAsync` → `LoadAssetAsync/InstantiateAsync` → `Release/ReleaseInstance`, phân biệt dung lượng tải và bộ nhớ runtime.
5. Xây luồng **kiểm tra cập nhật, xác nhận dung lượng/mạng, tải, khởi tạo, xử lý lỗi, quay lui và dùng nội dung cache**; không hot-swap catalog khi một scene đang giữ tài nguyên chưa có hợp đồng chuyển đổi.
6. Dùng C# minh họa trình tải Addressables có **trạng thái, tiến độ, hủy UI có giới hạn, retry và cleanup handles**.
7. Kiểm thử theo target PC/Android với offline, mạng yếu, CDN lỗi, thiếu dung lượng, bản build cũ và lần tải lại, ghi kết quả có thể tái hiện.

## 1. Vấn đề: không phải asset nào cũng nên nằm trong file cài

Một game Unity có thể bao gồm nhiều loại dữ liệu: scene đầu tiên, prefab nhân vật, shader, sprite, AudioClip, video hướng dẫn, bản đồ, lồng tiếng nhiều ngôn ngữ và nội dung sự kiện theo mùa. Nếu đóng gói tất cả vào một APK/AAB hoặc bản cài PC, kích thước cài đặt tăng; nhưng nếu đưa mọi thứ lên mạng, người chơi **không thể mở game khi offline**, phải chờ tải và dễ gặp lỗi phiên bản.

Một kiến trúc thực tế chia tài nguyên theo **thời điểm cần và mức quan trọng**:

```text
          Unity project / content authoring
                        |
            Phân loại theo nhu cầu
                /               \
       Bắt buộc lúc mở app     Tùy chọn / tải khi cần
                |               |
         Built-in/local       Addressables remote
         content              bundles + catalog
                |               |
           App package          CDN/storage
                \               /
                 \             /
                  Runtime content resolver
                 /         |         \
             Load      Cache/use    Release
                       offline       memory
```

**Quy tắc cốt lõi:** game phải biết **nội dung nào tối thiểu cần để khởi động**, nội dung nào có thể tải sau và nội dung nào **không được phép thiếu** khi người chơi đã bước vào một màn chơi.

### 1.1. Hai vòng đời khác nhau

| Vòng đời | Ví dụ | Ai kiểm soát? |
| --- | --- | --- |
| **Application build** | Unity player, C# assemblies, native plugins, shader code/variants được build, cấu hình platform. | Quy trình build/release lên store hoặc hệ phát hành PC. |
| **Content release** | Texture, AudioClip, prefab, scene, ScriptableObject data, localized assets tương thích. | Quy trình Addressables/AssetBundles và CDN theo phiên bản client. |

Nội dung từ xa **không tự làm thay đổi mã C# hoặc plugin native** đã biên dịch trong player build. Một prefab remote có component thuộc class **chưa có trong player đang chạy** có thể không deserialize/hoạt động đúng. Không dùng AssetBundle như một cơ chế “cập nhật mã executable” để vượt quy trình store, đặc biệt trên nền tảng có hạn chế tải mã.

### 1.2. Câu hỏi cần trả lời trước khi chọn giải pháp

- Người chơi có cần mở menu, sửa cài đặt hoặc chơi tutorial **khi không có Internet** không?
- Những nội dung nào bắt buộc tải trước khi vào một scene? Có thể cho **optional DLC** sau không?
- Game hỗ trợ những nền tảng, graphics APIs, quality tiers và ngôn ngữ nào?
- Sẽ phát hành nội dung **độc lập với app update** hay chỉ đồng bộ theo từng phiên bản ứng dụng?
- Có ngân sách download, RAM/VRAM, storage và thời gian chờ cụ thể không?
- Khi CDN lỗi, có **fallback** hay phải khóa hoạt động với thông báo rõ?
- Ai chịu trách nhiệm xóa cache, thu hồi bundle lỗi và không tái sử dụng nội dung không tương thích?

## 2. Chọn đúng cơ chế tài nguyên trong Unity

| Cơ chế | Nội dung và vị trí | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| **Assets trực tiếp trong scene/prefab thuộc build** | Scene ở build và những dependencies được Unity đưa vào player. | Sẵn khi offline, phù hợp bootstrap/core gameplay. | App lớn nếu mọi scene/asset đều tích hợp. |
| **`Resources`** | `Assets/Resources` được đóng trong player; gọi `Resources.Load`. | Đơn giản cho prototype hoặc tập asset rất nhỏ. | Dễ đưa asset không dùng vào build, khó quản lý phụ thuộc/version/tải từ xa. |
| **`StreamingAssets`** | File gốc đi kèm ứng dụng, truy cập qua `Application.streamingAssetsPath`. | Phù hợp dữ liệu byte/file muốn giữ nguyên như media/config công khai. | Trên Android có thể nằm trong APK/JAR; không giả định dùng `File.ReadAllBytes` trực tiếp. Read-only sau build, thay đổi cần app update. |
| **`persistentDataPath`** | Dữ liệu có thể ghi trên thiết bị: save, file tải về hợp lệ, cache ứng dụng. | Dữ liệu còn sau khởi động lại theo vòng đời app. | Chưa tự là hệ quản lý asset bundle; có thể bị xóa khi gỡ app/dọn dữ liệu. |
| **`AssetBundle` thủ công** | Bundle build theo target platform, local hoặc tải qua UnityWebRequest. | Linh hoạt, kiểm soát pipeline cụ thể. | Tự quản dependencies, cache, manifest, memory, phiên bản và teardown. |
| **`Addressables`** | Asset được gắn address/label; local hoặc remote bundles + catalog. | Resolve dependency, download, version/caching và async lifecycle theo package. | Cần tổ chức group/profile/build/update đúng; không miễn trừ lỗi CDN, RAM, tương thích dữ liệu. |

**Khuyến nghị trong phạm vi workshop:** dùng **Addressables** cho hệ asset local/remote có nhiều nội dung và vòng đời; giữ **màn khởi động, lỗi mạng, thông báo tải và bộ UI tối thiểu** trong nội dung có sẵn khi cài app. `Resources` không phải lựa chọn tốt cho thư viện hàng nghìn asset cần cập nhật theo mùa.

### 2.1. StreamingAssets không đồng nghĩa Addressables

`StreamingAssets` là một đường chứa **file đi kèm build**. Nếu game cần đọc raw JSON hoặc video public kèm app, nó có thể phù hợp. Nhưng không có **remote catalog, download dependencies, version update** mặc định như Addressables.

Ví dụ khi đọc từ `Application.streamingAssetsPath`:

- PC: nhiều build cho phép đường dẫn filesystem, nhưng vẫn cần kiểm platform.
- Android: đường dẫn có thể bắt đầu bằng `jar:file://...!/assets`, không thể giả định `File.ReadAllText(path)` hoạt động.
- iOS: thường là đường file trong app bundle, nhưng tài nguyên bundled vẫn **không writable**.

Với file cần hỗ trợ Android/PC bằng cách thống nhất, dùng **`UnityWebRequest.Get(uri)`** cho StreamingAssets ở nền tảng phù hợp, kiểm HTTP/request result rồi giải mã. Nếu muốn **sửa** file trong runtime, chép/ghi sang `persistentDataPath` theo policy của game; không ghi đè StreamingAssets trong app package.

### 2.2. Addressables local cũng không cần Internet

Một Addressable asset có thể nằm trong group được build **Local** và đi cùng player. Cùng một cách gọi `Addressables.LoadAssetAsync`, game có thể tải local asset hoặc nội dung remote theo catalog. Vì vậy đừng đồng nhất **Addressables = phải online**.

Thiết kế hữu ích:

| Group nội dung | Phân phối | Khi nào cần? |
| --- | --- | --- |
| **BootstrapCore** | Local Addressables/direct scene. | Startup, error screen, reconnect/loading UI. |
| **TutorialBase** | Local Addressables. | Hướng dẫn đầu tiên, hoàn thành ngay khi offline. |
| **LevelPacks** | Remote Addressables. | Người chơi chọn map chưa tải. |
| **VoiceOverLocale** | Remote hoặc local cho ngôn ngữ mặc định. | Khi đổi ngôn ngữ/cài gói thoại. |
| **SeasonalCosmetics** | Remote Addressables. | Chỉ khi truy cập event/cửa hàng tương ứng. |

## 3. Asset group, address, label và phụ thuộc

Trong Addressables, người tạo nội dung gắn **address** và **label** cho asset. `Addressables` có thể resolve địa chỉ/label sang locations/bundles qua catalog; lúc tải hoặc instantiate, nó xử lý các dependencies đã được build vào catalog tương ứng.

### 3.1. Tên address ổn định, label có chủ đích

Ví dụ:

| Asset | Address | Label | Lý do |
| --- | --- | --- | --- |
| MenuPanel.prefab | `ui/menu/main` | `core-ui` | UI bootstrap/local. |
| Desert01.unity | `scene/desert01` | `levels-season1` | Level remote, cần preload trước vào. |
| DesertEnemy.prefab | `enemy/desert/scout` | `levels-season1` | Dependency/sản phẩm dùng trong level. |
| Voice_vi.asset | `voice/vi/common` | `voice-vi` | Gói audio theo ngôn ngữ. |
| WinterHat.prefab | `cosmetic/winter/hat01` | `season-winter` | Nội dung tùy chọn. |

Tên address là một phần của **hợp đồng runtime**. Nếu code gọi `scene/desert01` nhưng content release tự đổi thành `scene/desert_v2` mà không cập nhật client/config, sẽ không tìm ra địa chỉ. Khi cần thay đổi nội dung, giữ **địa chỉ ổn định** hoặc có schema/mapping version rõ; không đặt label tùy tiện đến mức download cả bộ game khi người chơi chỉ cần một scene.

### 3.2. Một dependency không nên bị copy vô ích

Ví dụ 5 prefab NPC đều tham chiếu một bộ texture 200 MB. Nếu build group/config khiến texture bị **nhân bản ở nhiều bundle**, lưu lượng và storage tăng đáng kể. Dùng **Addressables Analyze** và build layout/report để tìm duplicate dependencies, group boundaries và bundle size; không chỉ suy từ Inspector.

Ngược lại, tách một mesh cực nhỏ thành một bundle độc lập cho mỗi prefab có thể tăng overhead request/metadata. Cân bằng **kích thước bundle, số request, cache reuse và mức thay đổi**: asset cùng vòng cập nhật/phân phối có thể nên đi cùng nhau; asset chia sẻ giữa nhiều gói nên có ownership/bundle chung.

### 3.3. Địa chỉ, label và download group không phải quyền truy cập

Nếu người chơi chưa mua DLC, ẩn nút “Tải DLC” và không hiển thị label **không phải bảo mật**. Bảo vệ nội dung trả phí cần entitlement/backend/CDN access controls phù hợp. Không hardcode **token truy cập vĩnh viễn hoặc khóa ký** trong catalog/Unity client rồi nghĩ nó bí mật.

**Tính tin cậy:** asset bundles, catalogs, JSON tải từ mạng đều là **đầu vào không tin cậy ở mức hệ thống**. Chỉ dùng endpoint được kiểm soát qua HTTPS, xác minh chính sách provenance/integrity và entitlement khi cần; đừng nhận một URL tùy ý từ người khác rồi tải để instantiate prefab vào game sản xuất.

## 4. Thiết lập local/remote groups và profiles

### 4.1. Quy trình cấu hình cho một dự án

1. Cài/bật **Addressables package** tương thích với Unity Editor đang dùng.
2. Tạo Addressables Settings/groups theo quy trình của package.
3. Tạo group **Local** cho bootstrap/tutorial và các group **Remote** cho levels, voice, cosmetics.
4. Gán **Build Path** và **Load Path** bằng **Profile variables** thích hợp; thử profile **Development/Staging/Production**.
5. Bật các tùy chọn remote catalog/content update theo **Addressables version** nếu cần phát hành nội dung sau build.
6. Dùng Analyze/build report để kiểm duplicates, dependencies, platform bundles, total size.
7. Build **Addressables content** theo đúng target platform, upload bundles/catalog cần phát hành lên **staging CDN**.
8. Build player PC/Android chứa catalog local/bootstrap và cấu hình remote URL tương ứng.
9. Test trên player build trống cache trước khi promote nội dung sang production.

**Không dùng chung một thư mục bundles giữa PC và Android** nếu pipeline sinh asset bundles theo target platform khác nhau. AssetBundle có thể phụ thuộc platform và graphics compression; đường CDN nên phân nhánh **application version + platform + release channel** theo thiết kế.

### 4.2. Ví dụ tổ chức CDN

```text
https://cdn.example.invalid/game/
  release/
    v1.4/
      android/
        catalog_...json
        catalog_...hash
        bundles/...
      windows/
        catalog_...json
        catalog_...hash
        bundles/...
    v1.5/
      android/...
      windows/...
  staging/
    v1.5/
      android/...
```

Các tên này là **mô phỏng đường dẫn**, không phải endpoint thật. Tùy Addressables config, catalog và bundles có thể nằm tại vị trí khác. Điều quan trọng là **không xóa/ghi đè nội dung bất biến đang được bản cũ sử dụng**, và không để build staging tự đổi production URL.

### 4.3. CDN bất biến, catalog chỉ trỏ nội dung tương thích

Một bundle đã xuất bản có hash/filename định danh nên được coi **immutable**; CDN cache/proxy có thể giữ file cũ. Việc upload bundle mới **đè cùng URL** có thể gây client A tải một phần cũ, client B tải mới hoặc catalog trỏ tới bytes không khớp hash.

Chiến lược an toàn:

- Bundle object được phát hành ở **URL bất biến** hoặc theo hash, không sửa bytes sau khi publish.
- Upload và xác minh **tất cả bundles trước**, sau đó mới publish **catalog/hash/manifest** trỏ tới chúng theo cơ chế atomic/promotion của hạ tầng.
- Giữ catalogs/bundles phiên bản cũ trong thời gian hỗ trợ app cũ.
- Dùng HTTPS, phân quyền upload riêng và kiểm CDN cache-control/TTL cho catalog với chính sách đã xác định.
- Rollback bằng cách **trỏ lại một catalog đã kiểm chứng/tương thích** hoặc release channel, không “vá nóng” bundle cũ một cách tùy hứng.

**Không làm content update bằng cách xóa cache trên mọi client** mỗi lần mở app. Caching theo hash được thiết kế để tải lại những gì đổi; xóa toàn bộ cache gây download lặp và làm mất hỗ trợ offline.

## 5. Phát hành lần đầu, cập nhật nội dung và tương thích app

Một **full content build** khi tạo phiên bản ứng dụng khác với **content update** cho một player build đã phát hành. Điểm quan trọng là có một **hợp đồng ổn định giữa C# types/shader/render pipeline trong app và dữ liệu serialize trong remote bundles**.

### 5.1. Một lần phát hành điển hình

```text
Build v1.4 (Unity + Addressables)
          |
    Full Addressables build
          |
   +------+----------------------+
   |                             |
Player build v1.4          Remote catalog + bundles
(local core assets)        (platform-specific content)
   |                             |
Store/PC distribution      Upload staging + verify
   |                             |
   +-------------+---------------+
                 |
         Release production
                 |
   Lưu content-state file của v1.4
   + build ID + profiles + artifacts
                 |
          Content update v1.4.x
      dùng đúng state/baseline v1.4
```

**Với Addressables workflow hỗ trợ “Update a Previous Build”**, cần giữ **content state data** sinh từ bản build gốc (thường là `addressables_content_state.bin`) theo từng app release/target. File này phục vụ **build-time** để so nội dung ban đầu và tạo update hợp lệ; nó **không phải** một file người chơi cần download rồi tự đọc trong runtime. Đừng bỏ nó sau khi app được phát hành nếu còn dự định cập nhật content cho app đó.

### 5.2. Update Restrictions và asset thay đổi

Trong Addressables có cấu hình **Content Update Restriction** ở cấp group (tên/nội dung UI tùy phiên bản). Về mặt thiết kế:

| Nhóm nội dung | Thay đổi sau release? | Chiến lược |
| --- | --- | --- |
| Core UI/local tutorial | Hiếm thay đổi, nhiều dependency quan trọng. | Ưu tiên **đi cùng app update**, hoặc dùng content update workflow có kiểm chứng và baseline. |
| Seasonal map/voice packs | Thường đổi sau khi app phát hành. | Remote groups, catalog/bundle mới theo content-update contract. |
| Shared shaders/materials | Thay đổi tác động nhiều bundle/serialized content. | Kiểm build compatibility, shader variants và dependencies trước khi publish. |
| C# MonoBehaviour type, native plugin | **Không** thể thay bằng remote prefab asset. | Cần app release mới, hoặc cấu trúc dữ liệu được code hiện tại hỗ trợ. |

Khi group đã đánh dấu **Cannot Change Post Release** trong workflow version đang dùng, update build có thể **di chuyển các asset bị đổi sang một update group/bundle mới** thay vì sửa nội dung gốc đã publish; các asset không đổi tiếp tục dùng bundle cũ. Với group có thể đổi sau release, bundle có thể được rebuild theo policy. **Đừng tự suy file cuối giống nhau ở mọi package version**; phải đọc build report và so catalogs/bundle hashes.

### 5.3. Content compatibility matrix

Giả sử game có **v1.4** và **v1.5** đang được người chơi sử dụng:

| Nội dung | Client v1.4 | Client v1.5 | Kết luận |
| --- | --- | --- | --- |
| Texture mới cùng shader/type cũ | Có thể hợp lệ nếu được build cho đúng target và catalog. | Có thể hợp lệ. | Cần test từng app/cấu hình, không mặc định. |
| Prefab thêm component C# chỉ tồn tại trong v1.5 | **Không tương thích**. | Có thể hợp lệ. | Phải nâng app hoặc cung cấp prefab thay thế v1.4. |
| ScriptableObject đổi serialized schema | Có nguy cơ đọc sai/mất fields. | Có thể đọc schema mới nếu code hỗ trợ. | Migration/validation hoặc version split. |
| Bundle build cho Android | Không dùng tùy tiện trên Windows. | Không liên quan app version. | Phân luồng theo platform. |
| Catalog v1.5 trỏ nội dung dành cho v1.5 | Không dùng cho client v1.4. | Phù hợp nếu QA đạt. | Cần channel/version routing. |

Một client cũ không nên tải “catalog mới nhất” toàn cục **chỉ vì CDN có nó**. Remote Load Path/profile/version routing phải chọn **catalog tương thích**. Nếu dữ liệu đòi app mới, **thông báo cập nhật ứng dụng** thay vì cố tải prefab không đọc được.

### 5.4. Checklist phát hành nội dung

1. **Freeze app version + target platform + Addressables settings + build ID.**
2. Build/update bundles theo **baseline content-state file** đúng bản.
3. Chạy Analyze/Build Layout, so tổng dung lượng, duplicates, changed assets và dependencies.
4. Upload **bundles trước** lên staging CDN, verify GET/HEAD, file size/hash theo pipeline.
5. Upload/promote catalog/hash **sau khi** mọi URL đã sẵn; kiểm CDN TTL và URL version.
6. Test **fresh install**, **cached old build** và **offline after download** trên PC/Android.
7. Promote theo canary/release channel, theo dõi failed downloads, timeout, missing asset keys.
8. Giữ khả năng rollback và **không xóa** bundles/catalog cũ khi app cũ vẫn được hỗ trợ.

## 6. Vòng đời tài nguyên tại runtime

Một file bundle có thể đã nằm trong **disk cache** nhưng texture/mesh vẫn **chưa được load vào RAM/VRAM**. Ngược lại, giải phóng một GameObject Unity đang sống không tự xóa bundle khỏi disk cache.

### 6.1. Download, load và instantiate là ba bước khác nhau

```text
             Menu chọn LevelPack
                     |
       GetDownloadSizeAsync(label)
                     |
              Dung lượng cần tải?
               /            \
          0 byte            >0 byte
             |                |
         Có trong cache?   User consent/
             |            network policy
             |                |
             |      DownloadDependenciesAsync(label)
             |                |
             +-------+--------+
                     |
            LoadAssetAsync / LoadSceneAsync
                     |
        Instantiate prefab hoặc activate scene
                     |
             Dùng tài nguyên trong gameplay
                     |
            Despawn/Destroy/UnloadScene
                     |
       Release(handle)/ReleaseInstance(handle)
                     |
       Disk cache vẫn có thể giữ bundle
```

| Thành phần | Tài nguyên tiêu thụ | Khi nào dọn? |
| --- | --- | --- |
| **Download** | Network bytes + temporary/disk space/cache. | Download operation hoàn tất, handle được Release; cache theo policy. |
| **Load asset** | Native/managed objects, textures/meshes/audio trong bộ nhớ. | Khi mọi object/handle còn dùng đã được release đúng ownership. |
| **Instantiate** | GameObject/Components và shared dependencies. | `Addressables.ReleaseInstance` hoặc hợp đồng instantiate tương ứng. |
| **LoadSceneAsync** | Scene objects và asset dependencies. | `Addressables.UnloadSceneAsync`/handle theo version và scene contract. |
| **Catalog** | Resource locators/metadata. | Theo lifecycle Addressables; update/cleanup có quy trình riêng. |
| **Bundle cache** | Disk space, version/hash cached. | Theo cache policy, explicit cleanup khi an toàn; không phải Release(asset). |

**Quy tắc ownership:** mỗi operation handle phải có **một chủ thể theo dõi và release**. Nếu hai hệ cùng load một asset, không được để hệ A giải phóng handle của hệ B rồi mặc định B vẫn dùng được. Addressables có reference counting theo dependency/handles; gọi `Release` thiếu hoặc dư đều có thể gây leak hoặc unload quá sớm.

### 6.2. Cách hiểu tiến độ

- `PercentComplete` nói về **tiến độ tổng của operation/dependency graph**, không tương đương tỷ lệ byte tải từ mạng.
- `GetDownloadStatus()` có thông tin bytes downloaded/total bytes và `Percent` ở những operation hỗ trợ; cần dùng đúng cách với nested operations và content đã cache.
- Khi `GetDownloadSizeAsync` trả 0, có thể là **mọi dependencies đang sẵn trong cache/local** theo catalog hiện tại. Nó **không chứng minh** asset đã được load vào RAM hay catalog mới không tồn tại.
- Nếu mạng chập chờn, progress có thể đứng trong lúc retry/timeout. UI nên có **state, thông báo và timeout hợp lý**, không ép “99%” cố định.

### 6.3. Không nhầm Release với hủy tải ngay lập tức

`Addressables.Release(handle)` làm giảm ownership/reference count; **không phải một lời hứa API rằng HTTP request đang chạy bị hủy tức thời**. Nếu người chơi bấm Cancel, game có thể:

1. Ghi yêu cầu hủy **về mặt UI/luồng gameplay**.
2. Không chuyển sang scene sau khi operation hoàn tất.
3. Chờ hoặc nhả handle theo contract package, bảo đảm không dùng kết quả stale.
4. Hiện lựa chọn Retry sau khi trạng thái đã an toàn.

Với download rất lớn, muốn hỗ trợ pause/resume theo byte hoặc resume partial files cần **hệ download riêng/giải pháp backend có chứng nhận tương thích**; không tự quảng cáo Addressables cung cấp download cancellation/resume mọi trường hợp.

## 7. C# mẫu: tải một content pack qua Addressables

Ví dụ dùng **Addressables package có API 1.21-style**. Trong Project, chuẩn bị group remote với label `season-winter`, một prefab address `cosmetic/winter/hat01` và gắn `AssetReferenceGameObject` vào Inspector.

**Thiết kế:** một `RemoteContentPackController` sống qua scene, thực hiện **một operation tại một thời điểm**. UI sẽ hỏi size trước để cho người chơi quyết định có tải qua mạng di động không. Sau khi tải thành công, code mới cho instantiate prefab. Khi không còn dùng, phải release instance để giải phóng memory dependency reference.

### 7.1. `RemoteContentPackController.cs`

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class RemoteContentPackController : MonoBehaviour
{
    [SerializeField]
    private string packLabel = "season-winter";
    [SerializeField]
    private AssetReferenceGameObject demoPrefab;
    [SerializeField]
    private Transform demoParent;

    private AsyncOperationHandle activeDownload;
    private bool hasDownloadHandle;

    private AsyncOperationHandle<GameObject> instanceHandle;
    private bool hasInstanceHandle;

    private bool busy;
    private bool packReady;
    private bool ignoreWhenComplete;

    public bool IsBusy => busy;
    public bool IsPackReady => packReady;
    public float DownloadProgress { get; private set; }
    public long RequiredBytes { get; private set; }

    // UI gọi trước, từ đó quyết định hỏi xác nhận tải.
    public IEnumerator CheckSize()
    {
        if (busy)
            yield break;

        busy = true;
        packReady = false;
        RequiredBytes = 0;

        // Addressables tự initialize khi cần nếu chưa có.
        AsyncOperationHandle<long> sizeHandle =
            Addressables.GetDownloadSizeAsync(packLabel);

        yield return sizeHandle;

        bool ok =
            sizeHandle.Status == AsyncOperationStatus.Succeeded;
        if (ok)
            RequiredBytes = sizeHandle.Result;

        Addressables.Release(sizeHandle);
        busy = false;

        if (!ok)
            Debug.LogWarning(
                "Không tính được download size. " +
                "Kiểm catalog/label/mạng.", this);
    }

    // Chỉ gọi SAU khi UI đã xin phép user
    // tải nội dung, nhất là khi dùng mạng di động.
    public IEnumerator DownloadPack()
    {
        if (busy)
            yield break;

        busy = true;
        packReady = false;
        ignoreWhenComplete = false;
        DownloadProgress = 0f;

        // false: tự quản lý handle và Release.
        activeDownload = Addressables
            .DownloadDependenciesAsync(packLabel, false);
        hasDownloadHandle = true;

        while (!activeDownload.IsDone)
        {
            DownloadProgress =
                activeDownload.GetDownloadStatus().Percent;
            yield return null;
        }

        bool ok = activeDownload.Status
            == AsyncOperationStatus.Succeeded;

        // Bỏ kết quả nếu UI đã yêu cầu Cancel;
        // không giả vờ HTTP request bị hủy tức thời.
        packReady = ok && !ignoreWhenComplete;
        DownloadProgress = ok ? 1f : 0f;

        Addressables.Release(activeDownload);
        hasDownloadHandle = false;
        busy = false;

        if (!ok)
            Debug.LogWarning(
                "Tải pack thất bại; có thể Retry. " +
                "Không mở nội dung chưa sẵn sàng.", this);
    }

    // Cancel điều hướng/gameplay, KHÔNG cam kết
    // hủy ngay các request bên trong Addressables.
    public void IgnoreDownloadWhenComplete()
    {
        if (busy && hasDownloadHandle)
            ignoreWhenComplete = true;
    }

    public IEnumerator SpawnDemoPrefab()
    {
        if (busy || !packReady
            || demoPrefab == null
            || !demoPrefab.RuntimeKeyIsValid())
            yield break;

        // Trong ví dụ chỉ một preview instance.
        ReleaseDemoPrefab();
        busy = true;

        instanceHandle = Addressables.InstantiateAsync(
            demoPrefab, demoParent);
        hasInstanceHandle = true;

        yield return instanceHandle;

        if (instanceHandle.Status
            != AsyncOperationStatus.Succeeded)
        {
            Addressables.Release(instanceHandle);
            hasInstanceHandle = false;
            Debug.LogWarning(
                "Instantiate prefab thất bại.", this);
        }

        busy = false;
    }

    public void ReleaseDemoPrefab()
    {
        if (!hasInstanceHandle)
            return;

        // Không tự Destroy rồi quên handle.
        if (instanceHandle.Status
            == AsyncOperationStatus.Succeeded)
            Addressables.ReleaseInstance(instanceHandle);
        else
            Addressables.Release(instanceHandle);

        hasInstanceHandle = false;
    }

    private void OnDestroy()
    {
        // Phải có owner tồn tại đủ lâu để operation
        // hoàn tất nếu scene chứa UI bị unload.
        ReleaseDemoPrefab();

        if (hasDownloadHandle)
        {
            Addressables.Release(activeDownload);
            hasDownloadHandle = false;
            // Release không bảo đảm cancel HTTP ngay.
        }
    }
}
```

### 7.2. Cách tích hợp có kiểm soát

1. Chuẩn bị bootstrap/local UI, gắn controller ở **GameObject có owner rõ**, không destroy nó chỉ vì tải scene menu. Nếu cần sống qua scene, đặt bootstrap `DontDestroyOnLoad` với singleton/instance ownership; code mẫu **không tự tạo** singleton.
2. Khi người chơi bấm `Download Winter Pack`: chạy `CheckSize()` và đợi coroutine kết thúc.
3. UI đọc `RequiredBytes`, hiển thị dung lượng ước tính và xác nhận với người chơi, nhất là trên mobile data; không tự tải 500 MB khi mở menu.
4. Sau xác nhận chạy `DownloadPack()`; UI lấy `DownloadProgress` (throttle update text/UI), báo Retry nếu lỗi.
5. Khi `IsPackReady` true mới cho chạy `SpawnDemoPrefab()`; kiểm cả thao tác thành công thật, không suy từ một cờ cũ.
6. Khi đóng preview, gọi `ReleaseDemoPrefab()`. Khi scene gameplay hết dùng prefab instance, release theo **đúng handle/owner** tương ứng.
7. Nếu muốn Cancel ở UI, gọi `IgnoreDownloadWhenComplete()` rồi giữ owner sống tới khi operation dừng; **đừng** dựa vào `StopCoroutine` như lệnh hủy HTTP chắc chắn.

**Cần lưu ý:** sau khi `GetDownloadSizeAsync` báo 0, biến `packReady` vẫn false cho tới khi người dùng chạy `DownloadPack` theo luồng minh họa. `DownloadDependenciesAsync` với nội dung cache có thể hoàn thành nhanh; UI nên ghi rõ **“Đã có dữ liệu cục bộ”** thay vì báo luôn “Cần tải mới” nếu size bằng 0.

### 7.3. Những giới hạn quan trọng

- Code mẫu **không triển khai cancel mid-network ở transport**, resume partial file, entitlement, xác minh CDN hash ngoài cơ chế package, mã hóa, multi-asset streaming hoặc background downloads trên mobile.
- `packLabel` phải có trong catalog tương thích. Nếu label sai, operation có thể fail; cần hiện thông báo có thể hiểu và không kẹt loading.
- `demoPrefab` phải thực sự thuộc pack đã tải. Label `season-winter` không tự chứng minh mọi dependency của một address không thuộc label; Addressables vẫn resolve dependencies khi instantiate. Kiểm **download size sau catalog update** và build layout để tránh tải bất ngờ.
- `Addressables.InstantiateAsync` tạo **GameObject được quản lý bởi handle**. Đừng vừa `Destroy(gameObject)` tùy tiện vừa nghĩ Addressables sẽ tự biết lúc nào release dependencies; dùng một chính sách ownership nhất quán.
- `Addressables.Release(handle)` trước khi handle đã hoàn tất là một thao tác ảnh hưởng reference ownership, **không phải API cancel network đảm bảo**. Nếu OnDestroy xảy ra giữa tải, pipeline cần chấp nhận operation kết thúc muộn, không ghi UI của scene đã mất.
- Nếu định chuyển scene chứa asset remote, dùng `Addressables.LoadSceneAsync`/`UnloadSceneAsync` với handle lifecycle; **không** gọi `SceneManager.LoadScene` cho một scene chỉ có trong remote AssetBundle rồi mong Unity tự resolve.

### 7.4. Sơ đồ ownership handles

```text
RemoteContentPackController
    |-- size handle ------------> Release sau khi đọc bytes
    |-- download handle --------> Release sau khi operation xong
    |-- instantiate handle -----> ReleaseInstance khi tắt preview
    |
    +-- Local UI ---------------> chỉ quan sát state/progress

Addressables cache:
    download xong --> bundle trên disk có thể còn
    ReleaseInstance --> memory deps có thể unload khi hết refs
    cache không bị xóa chỉ vì GameObject bị thả
```

## 8. Cập nhật catalog ở đúng ranh giới nội dung

Một **remote catalog** cho phép resolver tìm bundles/locations mới sau khi content release. Nhưng nếu code đang giữ handle của remote prefab v1, rồi cập nhật catalog và dùng cùng address trỏ prefab v2 ngay giữa gameplay, có thể xảy ra trộn dữ liệu cũ/mới, memory tăng hoặc behavior không tương thích.

**Chính sách workshop:** chỉ kiểm tra/apply catalog update tại **Local Menu/Loading Gate**, khi chưa có remote gameplay scene hoặc instance phụ thuộc catalog cũ. Thông báo nếu update cần tải thêm, xác nhận size trước khi vào màn, và có đường offline dự phòng theo catalog đã có.

### 8.1. Luồng an toàn

```text
Vào Menu / App khởi động
          |
Kiểm app version + content channel
          |
Addressables catalog đang có
          |
CheckForCatalogUpdates
    /                  \
  Không có             Có catalog đổi
    |                        |
  Dùng data cũ       Không có remote scene đang active
    |                        |
    |                 UpdateCatalogs
    |                        |
    |                 Resolve locations mới
    |                        |
    |                GetDownloadSize(label)
    |                        |
    |                 Download/consent
    |                        |
    +------------+-----------+
                 |
            Cho vào Level
```

**Quan trọng:** catalog update không tự bảo đảm gameplay scene mới đã tải. Sau khi cập nhật catalog, cần tính lại kích thước cần tải và tải dependencies cho nội dung người dùng chuẩn bị chơi. Cũng không nên hot-swap catalog ngay khi asset thuộc catalog cũ đang sống.

### 8.2. C# mẫu: `RemoteCatalogUpdateGate.cs`

Ví dụ dùng API Addressables **1.21-style**. Gọi từ menu sau khi xác định **không có remote scene/asset cần được giữ qua lần cập nhật**. Không chạy hai update song song.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.AddressableAssets.ResourceLocators;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class RemoteCatalogUpdateGate : MonoBehaviour
{
    public bool IsUpdating { get; private set; }
    public bool LastUpdateSucceeded { get; private set; }

    public IEnumerator CheckAndApplyAtMenu()
    {
        if (IsUpdating)
            yield break;

        IsUpdating = true;
        LastUpdateSucceeded = false;

        // Tùy package version, false yêu cầu caller
        // tự Release operation handle sau khi đọc result.
        AsyncOperationHandle<List<string>> checkHandle =
            Addressables.CheckForCatalogUpdates(false);

        yield return checkHandle;

        if (checkHandle.Status
            != AsyncOperationStatus.Succeeded)
        {
            Addressables.Release(checkHandle);
            Debug.LogWarning(
                "Không kiểm được remote catalog. " +
                "Dùng offline policy hoặc Retry.", this);
            IsUpdating = false;
            yield break;
        }

        // Copy list TRƯỚC khi release check handle.
        List<string> changedCatalogIds =
            new List<string>(checkHandle.Result);

        Addressables.Release(checkHandle);

        if (changedCatalogIds.Count == 0)
        {
            LastUpdateSucceeded = true;
            IsUpdating = false;
            yield break;
        }

        // Chỉ thực hiện khi không có remote gameplay
        // handles còn sống, theo contract của game.
        AsyncOperationHandle<List<IResourceLocator>>
            updateHandle =
                Addressables.UpdateCatalogs(
                    changedCatalogIds, false);

        yield return updateHandle;

        bool success = updateHandle.Status
            == AsyncOperationStatus.Succeeded;

        Addressables.Release(updateHandle);
        LastUpdateSucceeded = success;
        IsUpdating = false;

        if (!success)
            Debug.LogWarning(
                "Catalog update thất bại. " +
                "Không tải asset version mới cho tới " +
                "khi xác minh lại resolver.", this);
    }
}
```

### 8.3. Những giả định bắt buộc

- Tầng menu **phải bảo đảm** scene/instances thuộc catalog cũ đã unload/release. Đọc `IsUpdating` không chứng minh điều kiện đó; cần một **content state owner** theo dõi scene/load handles.
- Nếu muốn **không chặn vào game khi không có Internet**, đặt policy dựa vào **local/cached content catalog đã kiểm chứng**. Một lần `CheckForCatalogUpdates` thất bại không có nghĩa asset local đã hỏng, nhưng cũng không chứng minh mọi remote asset đều sẵn.
- Tên hàm/overload và `autoReleaseHandle` có khác biệt theo Addressables version. Phải kiểm package chính xác; **không tự release một handle đã tự auto-release** nếu đổi overload.
- Sau update thành công, UI nên chạy `GetDownloadSizeAsync` theo label/scene sắp chơi rồi cho user quyết định download. **Không** gọi update catalog mỗi `Update()`.
- Catalog update không phải transaction rollback mạnh trên mọi package/runtime. Nếu update fail giữa chừng, phải **xác minh lại resolver/cache hoặc restart nội dung theo policy**, không hứa chỉ cần đổi lại một biến là trở về trạng thái v1 tuyệt đối.
- Nếu app cũ trỏ nhầm catalog của app mới, cần **sửa đường version routing hoặc yêu cầu app update**. Không coi việc cố load class mới trên app cũ là “một lỗi mạng tạm thời”.

### 8.4. Nên kiểm cập nhật khi nào?

| Thời điểm | Hợp lý? | Vì sao |
| --- | --- | --- |
| Startup trước khi mở level | **Có**, nếu có loading gate và fallback. | Chưa giữ remote gameplay handles. |
| Sau khi kết thúc trận, trở về menu | **Có**, khi đã release scene/instances. | Ranh giới đổi nội dung tự nhiên. |
| Trong lúc đang chơi remote scene | **Không nên** theo workshop. | Handle cũ, prefab đang sống, khác schema/dữ liệu. |
| Mỗi frame hoặc mỗi 5 giây | **Không**. | Tốn network/CPU và tạo rủi ro race. |
| Ngay trước tải một DLC mới | **Có điều kiện**. | Xác minh app/content compatibility và entitlement trước. |

## 9. StreamingAssets và file tải về không phải asset bundle

Ví dụ game cần tệp raw JSON công khai `tutorial-rules.json` để làm dữ liệu phụ trợ. Tệp này có thể nằm trong `StreamingAssets` để có sẵn khi offline. Khi có bản config tải mới, game có thể lưu vào `persistentDataPath` nhưng phải **validate schema, kích thước, signature/hash theo policy** trước khi dùng.

### 9.1. C# đọc StreamingAssets qua PC/Android

```csharp
using System;
using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.Networking;

public sealed class BundledTextLoader : MonoBehaviour
{
    [SerializeField]
    private string filename = "tutorial-rules.json";

    public string LastText { get; private set; }
    public bool LastLoadSucceeded { get; private set; }

    public IEnumerator ReadBundledText()
    {
        LastLoadSucceeded = false;
        LastText = null;

        string rawPath = Path.Combine(
            Application.streamingAssetsPath,
            filename);

#if UNITY_ANDROID && !UNITY_EDITOR
        // StreamingAssets ở Android có thể nằm trong
        // APK/JAR, File.ReadAllText không đọc được trực tiếp.
        using (UnityWebRequest request =
               UnityWebRequest.Get(rawPath))
        {
            yield return request.SendWebRequest();
            if (request.result
                != UnityWebRequest.Result.Success)
            {
                Debug.LogWarning(
                    "Không đọc được bundled config: " +
                    request.error, this);
                yield break;
            }

            LastText = request.downloadHandler.text;
        }
#else
        try
        {
            LastText = File.ReadAllText(rawPath);
        }
        catch (Exception error)
        {
            Debug.LogWarning(
                "Không đọc được bundled config: " +
                error.Message, this);
            yield break;
        }
#endif

        // Chỉ đánh dấu dữ liệu thô đã đọc;
        // bước tiếp theo còn phải parse + validate.
        LastLoadSucceeded = true;
    }
}
```

**Giới hạn:** ví dụ chỉ đọc file đi kèm app; **không tin nội dung JSON ngay sau khi download/read**. Cần parse thành DTO được giới hạn field/size/version; không nhận paths tùy ý do client ngoài gửi để tạo `Path.Combine` tránh truy cập file sai. Trên platform khác PC/Android, kiểm API file/URI đúng tài liệu.

### 9.2. Khi nào dùng persistentDataPath?

- **Save game/thiết lập người chơi:** dữ liệu có thể ghi, schema migration và backup tùy yêu cầu.
- **Downloaded JSON/media files tự quản:** nếu không dùng Addressables, cần tự quản checksum, TTL, storage budget, phiên bản và cleanup.
- **Addressables bundle cache:** để **Addressables/Unity Caching** quản lý theo package nếu dùng workflow Addressables, không tự chép bundle ra `persistentDataPath` rồi sửa các file cache bên trong.

Không lưu tài nguyên quan trọng duy nhất trong **temporaryCachePath** rồi mong nó sống vĩnh viễn. Ngược lại, `persistentDataPath` không bảo đảm tồn tại sau **gỡ ứng dụng/xóa dữ liệu**; với nội dung remote, phải có cơ chế tải lại hợp lệ.

## 10. Offline mode, cache và xử lý lỗi tải

### 10.1. Trạng thái nội dung rõ ràng

Một màn hình Download có thể dùng state machine:

```text
        Unknown / NotChecked
                 |
           CheckingCatalog
        /        |          \
   Offline    Current     NewCatalog
      |          |            |
   Cached?       |       UpdatingCatalog
  /     \        |            |
Yes     No       +------------+
 |       |             |
Ready   Unavailable   CheckDownloadSize
                          |
                      UserConsent
                          |
                       Downloading
                         /    \
                      Ready    Failed
                       |       |
                    Loading   Retry/Offline
                       |
                     InGame
```

**Không được đổi state thành Ready chỉ vì mạng đã kết nối.** Cần resolver/catalog tương thích và asset dependencies đã local hoặc tải xong. Nếu metadata bị hỏng hoặc local cache trống, “đang có Wi-Fi” vẫn chưa đủ.

### 10.2. Ba nhánh offline khác nhau

| Trạng thái khi mất mạng | Hành vi |
| --- | --- |
| **Bootstrap/menu trong app package** | Vẫn mở được, hiển thị Settings và nội dung có sẵn offline. |
| **Level đã tải và cache hợp lệ** | Có thể chơi nếu runtime/addressables không buộc truy cập server, metadata/catalog và mọi dependency còn khả dụng. Phải test thực tế. |
| **Level chưa tải đủ** | Không vào level; thông báo dung lượng còn thiếu, Retry khi online hoặc chọn nội dung local. |

**Cảnh báo:** “đã tải thành công lần trước” không bảo đảm cache còn: người dùng có thể clear cache, đổi build, thiếu dung lượng, OS xóa data hoặc hash/catalog thay đổi. Trước khi mở level offline, cần kiểm **kích thước tải còn cần**/thử load theo resolver hiện tại và xử lý lỗi. Nếu update catalog mới đã tham chiếu một bundle chưa cache, offline có thể fail dù bản cũ từng dùng được.

### 10.3. Retry và timeout

- Dùng retry **có giới hạn**, backoff tăng dần và jitter theo hạ tầng, tránh 100 clients retry cùng lúc.
- Phân biệt **mất Internet**, **HTTP 404 (bundle chưa publish)**, **HTTP 403/entitlement**, **hash mismatch**, **không đủ disk space**, **không đủ RAM** và **app-content incompatible**.
- Không retry mãi một lỗi **404 do deploy sai manifest** hoặc một prefab yêu cầu class C# chưa tồn tại.
- Cho người chơi **Retry/Back to Menu/Use Offline Content** tùy tình huống.
- Khi có nhiều tải song song, giới hạn concurrency và quan sát memory/cache; trên mobile điều kiện nhiệt và backgrounding ảnh hưởng throughput.

### 10.4. Giới hạn dung lượng

Nếu gói `season-winter` còn **450 MB cần tải**, người dùng có **600 MB free storage**, không thể suy rằng tải sẽ chắc chắn thành công: hệ có thể cần **temporary files, decompression, disk metadata, shader/cache** và hệ điều hành có storage reserve. Đặt **headroom** phù hợp theo số liệu thiết bị thật, và có đường dừng sạch khi storage error xảy ra.

Nếu game cần nội dung chỉ trong **RAM 1,2 GB**, việc gói download trên disk nhỏ hơn 300 MB không chứng minh nó vừa bộ nhớ: texture sau giải nén, mesh buffers, audio clips và Unity object allocations có thể chiếm nhiều hơn. Theo dõi **disk download size** và **runtime memory footprint** riêng.

### 10.5. Cache cleanup không được làm khi asset còn được sử dụng

Addressables có API cleanup bundle cache theo package, ví dụ `ClearDependencyCacheAsync` và một số workflow tự clean theo catalog update. Nhưng **không xóa mọi bundle chỉ để tiết kiệm một lần khởi động**:

1. Kiểm không có remote gameplay handles cần dùng trong phiên đang chạy.
2. Kiểm content nào cần cho **offline fallback** và policy xóa cache của user.
3. Ước lượng dung lượng thu hồi dựa vào dữ liệu thật.
4. Chạy cleanup ở menu/maintenance point với UI trạng thái; kiểm lỗi.
5. Kiểm lại download size/offline sau cleanup, vì nội dung có thể phải tải lại.

**Đừng chỉnh/xóa file cache trực tiếp** trong thư mục nội bộ của Unity Caching/Addressables nếu đang dùng hệ package. Làm vậy có thể phá metadata/hash và khiến bản build khó tái hiện lỗi.

## 11. Khác biệt đóng gói PC và Android

### 11.1. Platform-specific bundles

Unity AssetBundles được build **theo target platform**. Một số asset như texture, shader, mesh, AudioClip có pipeline nén và khả năng runtime phụ thuộc thiết bị/graphics API. Không lấy bundle được build cho **Windows Standalone** rồi đưa nguyên vào **Android** chỉ vì address trùng nhau.

| Thuộc tính | PC/Windows | Android |
| --- | --- | --- |
| **Build Target** | Standalone Windows target. | Android target. |
| **Texture format** | Thường các họ block compression phù hợp PC GPU, tùy settings. | ASTC/ETC2 và biến thể theo thiết bị/quality target. |
| **App package** | Executable và data files theo quy trình PC. | APK/AAB, có thể có asset packs/Play Asset Delivery nếu pipeline chọn. |
| **StreamingAssets access** | Có thể là file path trên disk. | Có thể ở APK/JAR nên cần cách đọc phù hợp. |
| **Storage policy** | Disk user có thể lớn nhưng không vô hạn. | Thường chật hơn, OS có thể clear cache/data. |
| **Memory/thermal** | Tùy PC GPU/VRAM. | Giới hạn RAM/VRAM, nhiệt, battery và network metering. |
| **Remote base URL** | `.../windows/v1.4/...` | `.../android/v1.4/...` |

Nếu game phát hành trên Android qua **Google Play Asset Delivery** hoặc một cơ chế asset delivery của store, nó có **vòng đời, định dạng pack và quyền truy cập riêng**. Đây không phải CDN URL bình thường. Có thể kết hợp với Addressables khi package/workflow hỗ trợ, nhưng phải phân biệt:

- **Install-time/fast-follow/on-demand asset packs** theo khả năng store và cấu hình.
- **Remote CDN bundles** do studio kiểm soát URL/version.
- **Built-in local assets** trong player build.

Không trộn khái niệm “app update qua store” với “content update qua CDN” trong một nút download mà không nói rõ cho người chơi.

### 11.2. Shader và vật liệu trong remote content

Một remote prefab dùng shader custom yêu cầu **shader variant** không có trong player build (hoặc bị strip) có thể render **pink/missing** dù bundle tải đủ và địa chỉ đúng. Cần:

1. Đảm bảo shader/material dependency và pipeline compatibility được build/đóng gói đúng theo platform.
2. Kiểm **shader stripping, variant collection/prewarm policy** và custom render features có sẵn trong app.
3. Nếu thay shader code/renderer feature, thường cần **app update** chứ không chỉ upload material/bundle.
4. Test trên **player build** với GPU/graphics API thực tế, không chỉ xem prefab trong Editor.

Remote data có thể chọn màu, texture và các thông số đã được shader hiện có hỗ trợ; **không làm player cũ tự có một C# renderer feature hoặc native graphics extension mới**.

### 11.3. Scene remote và build-time references

Một scene remote nên được truy cập bằng **Addressables scene API** và catalog tương thích. Nếu scene thuộc **Build Settings** như scene built-in, có thể có cách load khác; tránh tự ý có **cả bản built-in và bản remote cùng nội dung** với key/scene name gây nhập nhằng.

Khi dùng `Addressables.LoadSceneAsync`:

- Xác định `LoadSceneMode.Single` hay `Additive` theo workflow.
- Giữ **scene handle** tới khi unload (hoặc theo contract package).
- Tránh unload scene khi object khác còn reference tới AudioClip/material/asset thuộc scene.
- Nếu load thất bại, UI loading screen **phải là local**, không biến mất cùng remote scene.
- Với multiplayer Netcode, remote scene/cấu hình cần **nhất quán giữa server và clients** và dùng scene-management hợp đồng phù hợp; không coi cập nhật catalog riêng trên một client là đã đồng bộ network scene.

### 11.4. Kích thước cài đặt và tải bổ sung

Ví dụ cùng một game:

| Loại dữ liệu | Phân phối | Dung lượng minh họa |
| --- | --- | ---: |
| Menu, icon, basic audio, tutorial | Built-in/Local | **180 MB** |
| Campaign Chapter 1 | Remote Addressables | **260 MB** |
| Voice pack tiếng Việt | Remote Addressables | **70 MB** |
| Seasonal cosmetics | Remote Addressables | **45 MB** |

Nếu người chơi chỉ cài app và chơi tutorial, họ cần **180 MB nội dung core** (chưa tính executable/overhead store). Nếu tải Chapter 1 và voice pack nhưng không lấy cosmetics, tổng nội dung tương ứng **180 + 260 + 70 = 510 MB**, không phải 555 MB. Đây là **số mô hình không tính dependencies bị chia sẻ**; khi có shared bundles, chỉ cộng những bytes **chưa cached** theo hash và label selection, không cộng trùng.

Một kế hoạch tốt giảm **app download upfront** nhưng không nhất thiết giảm **tổng dung lượng** khi người chơi cài toàn bộ các pack. Đừng báo “app nhẹ hơn 375 MB” mà không nêu rằng một số người dùng vẫn phải tải chúng trước khi chơi nội dung tương ứng.

## 12. Bảo mật, nguồn gốc dữ liệu và tính toàn vẹn

Remote content là **đầu vào từ mạng**, không phải một thư mục project có quyền được tin tưởng hoàn toàn.

### 12.1. Các rủi ro chính

| Rủi ro | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Catalog bị phát hành sai** | Catalog v1.5 trỏ prefab có class chưa có ở v1.4. | Version routing/build compatibility và release gates. |
| **Bundle thiếu/corrupt** | CDN 404, tải dở, file bị thay bytes. | Immutable filenames/hash validation, upload verification, retry giới hạn. |
| **CDN endpoint độc hại** | Client tải URL do dữ liệu chưa tin cậy chỉ định. | Allowlist endpoint/HTTPS, không tin URL từ người dùng. |
| **Entitlement bypass** | Download DLC trả phí chỉ cần biết address. | Backend authorization và CDN access policy, không chỉ ẩn UI. |
| **Thất thoát secrets** | API token vĩnh viễn nhúng trong catalog/app logs. | Không nhúng secret dài hạn vào client; phân quyền/rotate credentials. |
| **Dữ liệu cấu hình độc hại** | Remote JSON chứa số cực lớn khiến spawn hàng triệu NPC. | Schema/size/range validation và giới hạn tài nguyên. |
| **Asset gây sập hoặc quá tải** | Mesh/texture khổng lồ, decompression bất thường. | Content QA, budgets per asset, test memory và publish approval. |
| **Lịch sử không truy vết** | Không biết bundle nào đã phục vụ người chơi lúc crash. | Build ID, catalog ID/hash, content channel và telemetry không nhạy cảm. |

Addressables có cơ chế kiểm hash/cache theo pipeline; tuy nhiên **hash trong metadata không phải chữ ký mật mã bảo đảm nguồn gốc catalog** nếu chính metadata có thể bị thay trái phép. Khi yêu cầu bảo đảm nguồn gốc cao hơn, có thể triển khai **ký manifest/catalog độc lập với khóa kiểm tra đóng trong app hoặc backend trusted** theo mô hình đe dọa. Không tự cho rằng chỉ bật HTTPS đã giải quyết mọi lỗi phát hành hoặc entitlement.

### 12.2. Không tải mã runtime ngoài chính sách nền tảng

C# MonoBehaviour trong prefab remote là **tham chiếu tới class đã biên dịch trong player**. Tải AssetBundle không tự compile/chèn class mới. Với iOS/Android và các store khác nhau, chính sách về executable code và plugins có thể hạn chế tải mã sau cài; cần xem **quy định store hiện hành** trước khi thiết kế live patch code.

Đối với game, nội dung an toàn hơn để cập nhật từ xa thường là:

- Textures, sprites, meshes, localized audio và media.
- Scene/prefab dùng **code và shader đã tương thích** với player.
- ScriptableObject/config data có schema được version/validate.
- Content flags và level data trong giới hạn luật game hiện tại.

**Không** để dữ liệu remote tùy ý chỉ định method name để gọi bằng reflection hoặc thực thi dynamic script như một giải pháp “linh hoạt” mà không có cơ chế sandbox/security được thẩm định.

### 12.3. Một content release phải có rollback plan

Giả sử pack v1.4.2 xuất bản prefab sai collider. Quy trình phản ứng:

1. Ngừng promote catalog lỗi sang nhiều người dùng hơn.
2. Ghi nhận release/channel, catalog hash và những app versions đã ảnh hưởng.
3. Publish rollback/corrected catalog theo **hợp đồng version và CDN cache**, giữ bundles cũ tương thích.
4. Xác minh người chơi **đã tải bundle lỗi** được chuyển sang đúng content khi mở lại menu/cập nhật catalog; không hứa chỉ sửa một file CDN là tất cả client lập tức thay.
5. Kiểm game đã load prefab trong RAM có cần **về menu/restart scene** để nhận bản mới không.
6. Nếu lỗi buộc thay class/gameplay code, phát hành **app update** thay vì cố sửa bằng content-only release.

## 13. Kiểm thử và đo lường end-to-end

### 13.1. Ma trận kiểm thử thực tế

| Mã | Điều kiện | Thao tác | Tiêu chí đạt |
| --- | --- | --- | --- |
| **C01** | Fresh install, mạng tốt | Vào menu/tutorial không tải remote. | Core local hoạt động, không chờ CDN. |
| **C02** | Fresh install, offline | Vào tutorial. | Chơi được nội dung local đã công bố. |
| **C03** | Fresh install, offline | Chọn remote Chapter 1. | Báo thiếu pack và cách kết nối/Retry, không vào scene lỗi. |
| **C04** | Online, cache trống | Tải Chapter 1 qua Wi-Fi. | Dung lượng dự kiến, progress, tải/instantiate đúng và release handle. |
| **C05** | Online, cache đã có | Vào lại Chapter 1. | Không tải lại toàn pack nếu catalog/hash không đổi. |
| **C06** | Offline, cache đã có | Mở Chapter 1. | Chạy được nếu catalog/dependencies đầy đủ; không còn HTTP bắt buộc. |
| **C07** | Mạng bị ngắt giữa tải | Tắt Wi-Fi ở 40%. | Báo lỗi hoặc chờ/retry có giới hạn, không treo UI vô hạn. |
| **C08** | CDN trả 404 | Catalog trỏ bundle chưa upload. | Fail có ngữ cảnh, không coi cache mặc định đã có; rollback release. |
| **C09** | CDN trả 403 | Entitlement hết hạn. | Thông báo quyền truy cập, không retry vô hạn. |
| **C10** | Catalog v1.4 có bản mới | Check/Update ở menu. | Catalog tương thích, download size tính lại, nội dung mới đúng. |
| **C11** | App v1.4 vs catalog v1.5 | Thử route sai bản. | Chặn/mapping đúng; không deserialize class chưa hỗ trợ. |
| **C12** | Windows bundle trên Android | Cố dùng sai artifact trong staging. | Pipeline/phân phối chặn hoặc lỗi có thể truy; không publish. |
| **C13** | Remote shader/material | Test trên Android GPU thực. | Không pink/missing shader, texture format hợp lệ. |
| **C14** | Storage gần đầy | Tải pack lớn. | Dừng có lỗi rõ; không làm hỏng dữ liệu save/game core. |
| **C15** | App bị background lúc tải | Android Home rồi resume. | Không update UI scene cũ, operation ownership/Retry hợp lệ. |
| **C16** | User hủy download UI | Cancel khi đang tải. | Không tự vào level sau khi hoàn tất; không tuyên bố đã cancel HTTP nếu chưa. |
| **C17** | Release remote prefab | Tạo và đóng 20 previews. | Không tích lũy GameObjects/Asset handles/VRAM ngoài cache dự kiến. |
| **C18** | Scene Additive remote | Vào/ra level nhiều lượt. | Mỗi scene handle unload đúng, không còn AudioSource/collider cũ. |
| **C19** | CDN cache cũ | Publish catalog mới khi CDN có TTL. | Client lấy đúng version/hash theo rollout; không mixed bundles. |
| **C20** | Rollback after bad content | Chuyển lại catalog hợp lệ. | Player tương thích có thể mở pack đúng sau điểm reload được định nghĩa. |
| **C21** | App v1.4 vẫn được hỗ trợ | Release v1.5. | v1.4 không mất bundles/catalog cần thiết. |
| **C22** | Android AAB/PAD nếu dùng | Install-time/fast-follow/on-demand asset packs. | Phân biệt pack store-delivery với CDN và test thiếu pack. |
| **C23** | Locale voice optional | Chuyển ngôn ngữ khi chưa tải voice. | UI bản dịch/caption local vẫn hoạt động theo policy; tải đúng gói. |
| **C24** | 15 phút gameplay | Dùng remote asset lâu, chuyển scene. | RAM/VRAM/GC/frame p95/p99 ổn định trong target. |

**Điểm then chốt:** test một bản build với **cache trống** và một bản với **cache từ release trước**. Nhiều lỗi content update chỉ lộ khi người chơi đã từng tải bundle cũ. Cũng cần test **người dùng bỏ qua một số bản cập nhật** rồi quay lại sau nhiều tuần, không chỉ update từng ngày.

### 13.2. Metrics cần ghi

| Metric | Đo cái gì? | Nguồn gợi ý |
| --- | --- | --- |
| **Build/App install size** | Dung lượng player và built-in content. | Build report và artifact size trên target. |
| **Content output size** | Tổng bundles/catalog theo platform/channel. | Addressables build layout, CDN inventory. |
| **Required download bytes** | Bytes còn phải tải theo label/catalog/cache. | `GetDownloadSizeAsync` (ước tính) và network measurements. |
| **Actual transferred bytes** | Dữ liệu HTTP thực, retry/header/overhead. | CDN/transport diagnostics. |
| **Download elapsed time** | Từ user consent đến dependencies ready. | Realtime timestamps, phân biệt network và loading. |
| **Load/Instantiate latency** | Từ cache/asset tới scene/gameplay ready. | Unity Profiler markers, timestamps. |
| **RAM/VRAM peak** | Dữ liệu giải nén, textures, objects, render targets. | Unity Memory Profiler + thiết bị/vendor tool. |
| **GC/frame p95-p99** | Spike khi instantiate/unload hoặc tải assets. | CPU Profiler/player build. |
| **Cache hit/miss/failure rate** | Tải lại không cần thiết, hash/catalog errors. | App telemetry/CDN logs theo quyền riêng tư. |
| **Catalog/app version** | Mapping lỗi với artifact đã publish. | Build ID, content channel, catalog hash. |

Không gộp `download time` và `load time` thành “thời gian tải mạng” nếu asset đã cache. Tương tự, Profiler `GC.Alloc` thấp không chứng minh GPU texture memory đã giải phóng; kiểm memory snapshot qua nhiều lần load/unload.

### 13.3. Báo cáo lỗi có thể tái hiện

```text
ID: CONTENT-021
Build: Android ARM64, app v1.4.0
Unity/Addressables: ghi chính xác versions đang dùng
Channel: staging/android/v1.4
Catalog/hash: catalog-... / hash-...
Device: Android model + OS + graphics API
Network: 4G mất gói 3%, cache có pack v1.4.1

Steps:
  1. Mở app, vào Local Menu.
  2. Chọn Chapter 1 và đồng ý tải pack.
  3. Ngắt mạng lúc progress khoảng 40%.
  4. Khôi phục Wi-Fi và bấm Retry.

Expected:
  Không có scene nửa tải, Retry rõ, khi tải xong
  dependencies mới cho vào Chapter 1.

Actual:
  UI kẹt ở Downloading; prefab không instantiate
  và nút Back không phản hồi.

Evidence:
  log request error đã ẩn secrets, profiler,
  catalog/version, video và trạng thái cache.
```

Đừng chỉ ghi “Addressables fail” mà thiếu **build, content state, CDN URL channel, platform, cache history, operation key và error class**. Với lỗi bundle 404, thông tin về **catalog trỏ tới URL nào** quan trọng hơn ảnh UI loading spinner.

## 14. Bài thực hành: đóng gói và phát hành nội dung game SunHarbor

**Bối cảnh giả định:** `SunHarbor` là game Unity phát hành trên **Windows và Android**. Game có menu offline, tutorial ngắn và Chapter 1 tải từ CDN. Đội dùng Addressables cho nội dung theo mùa; giữ **local core** trong app và tổ chức remote content theo **app v1.4**, từng platform. Có gói thoại tiếng Việt tùy chọn.

### 14.1. Dữ liệu cố định

| Tài nguyên | Kích thước mô hình | Phân phối |
| --- | ---: | --- |
| LocalCore/Menu/Tutorial | **180 MB** | Có trong bản cài; không cần mạng để chơi tutorial. |
| Chapter 1 remote pack | **260 MB** | Addressables label `chapter1`. |
| Vietnamese Voice remote pack | **70 MB** | Addressables label `voice-vi`. |
| Seasonal cosmetics | **45 MB** | Addressables label `season-winter`, không bắt buộc. |

**Giả định cho phép tính:** các kích thước trên là **phần nội dung chưa tính app executable, transport/metadata overhead, temporary decompression và không có dependencies trùng nhau giữa những pack**. Đây là dữ kiện học tập, **không phải report size từ Unity**.

**Kịch bản A — Fresh install:** người chơi tải app, chơi tutorial, sau đó chọn Chapter 1 và voice tiếng Việt.

**Kịch bản B — Cached content:** đã có **110 MB bundles hoàn chỉnh, hợp lệ** của Chapter 1 trong cache (không phải một HTTP response mới tải 110/260 MB rồi bị cắt). Voice pack chưa có gì trong cache. `GetDownloadSizeAsync` theo catalog đang dùng trả về số bytes thiếu đúng như mô hình.

**Kịch bản C — Đường truyền:** trong Kịch bản B, giả sử tốc độ tải payload không đổi là **4 MB/s theo hệ thập phân**, không có retry/overhead/thời gian parse/loading. Chỉ dùng giả định này để tính **cận thời gian tải lý tưởng**.

**Kịch bản D — Content update:** đội thay asset dữ liệu **5 MB** trong một bundle Chapter 1 **260 MB** duy nhất; cấu hình build mới làm hash thay đổi và client phải tải lại **toàn bộ bundle 260 MB**. Sau đó đội thử chia thành bundles theo những tập asset có vòng cập nhật khác nhau; ví dụ phần liên quan chỉ nằm trong một bundle **50 MB**. Không tự khẳng định mọi bundle chia nhỏ luôn tốt hơn.

**Kịch bản E — Tương thích:** app v1.4 chỉ có MonoBehaviour `EnemyAIv1`; một prefab mới v1.5 thêm component `EnemyAIv2`. CDN vẫn có users v1.4 và v1.5. Một admin định upload catalog v1.5 lên URL dùng chung `latest`.

### 14.2. Câu hỏi

1. Trong **Kịch bản A**, ngay sau cài app có bao nhiêu MB nội dung có sẵn local? Nếu người chơi chọn Chapter 1 + Voice vi, tổng nội dung tương ứng là bao nhiêu MB? Nếu tải thêm Seasonal cosmetics thì sao?
2. Trong **Kịch bản B**, còn bao nhiêu MB Chapter 1 cần tải? Khi thêm voice tiếng Việt, tổng download payload còn thiếu là bao nhiêu MB? Vì sao không được lấy một download bị dừng ở 110 MB và mặc định mọi byte đã tải đều tái sử dụng được?
3. Theo **Kịch bản C**, tải 220 MB với 4 MB/s cần tối thiểu bao nhiêu giây về mặt payload? Vì sao **không** được hứa màn tải thật xong chính xác lúc đó?
4. Ở **Kịch bản D**, thay 5 MB asset dẫn đến tải lại 260 MB. Tỷ lệ **bytes cần download** so với lượng dữ liệu nội dung sửa là bao nhiêu lần? Nếu chia bundle và chỉ phải tải lại 50 MB, lý thuyết giảm bao nhiêu MB và bao nhiêu phần trăm so với 260 MB?
5. Ở **Kịch bản E**, app v1.4 có nên tải prefab yêu cầu `EnemyAIv2` không? Đề xuất cách phân channel/catalog URL theo app version và platform để giữ người chơi cũ hoạt động.
6. Người chơi có **300 MB storage free** và cần tải 220 MB. Có thể khẳng định sẽ thành công không? Nêu các chi phí khác phải đo và cách thông báo an toàn.
7. Viết thứ tự operations trong Addressables để mở Chapter 1: **kiểm catalog, tính size, xác nhận tải, download dependencies, load scene, unload scene/release**. Bước nào có thể thực hiện khi offline?
8. Khi `RemoteContentPackController` đã spawn preview, người chơi đóng UI. Phải gọi gì để dọn **runtime memory reference**? Có cần xóa bundle cache khỏi disk mỗi lần đóng preview không?
9. Thiết kế đường **rollback** khi content v1.4.2 vừa publish nhưng prefab sai collider: làm gì với CDN catalog, cached bundles, players đang ở scene và client chưa online?
10. Lập ít nhất **10 ca test** bao gồm fresh install offline, cache cũ, Android bundle sai platform, 404, network loss, thiếu storage, catalog v1.4/v1.5, release instance và rollback. Chỉ ra metric/bằng chứng cho mỗi ca.

### 14.3. Gợi ý tự đối chiếu

- **A:** local core **180 MB**; chọn Chapter 1 + Voice vi là `180+260+70=510 MB`. Nếu lấy thêm cosmetics là `510+45=555 MB`, chưa tính app/code/storage overhead.
- **B:** Chapter 1 thiếu `260−110=150 MB`. Thêm voice `70 MB` nên tổng payload thiếu `150+70=220 MB`. Giả định **110 MB là bundle/dependencies hoàn chỉnh hợp lệ**; một download HTTP bị ngắt không nhất thiết có cache byte-level reusable giống mô hình.
- **C:** `220/4=55 giây` là **cận lý tưởng** nếu throughput duy trì, không có overhead/retries/prepare/load. Thực tế có DNS/TLS, contention, CDN throttling, verification, disk I/O và asset load.
- **D:** `260/5=52 lần` bytes tải so với lượng nội dung sửa (trong mô hình). Nếu chỉ tải lại **50 MB** thì giảm `260−50=210 MB`, tương ứng `210/260×100≈80,8%` payload download so với nguyên bundle. Đánh đổi: tăng số bundle/request/dependency metadata có thể làm chậm nơi khác.
- **E:** `EnemyAIv2` không có trong app v1.4, nên catalog/prefab v1.5 **không được coi tương thích** với v1.4. Cần catalog theo `appVersion/platform/channel` và kiểm schema, hoặc yêu cầu app update.
- **Storage:** 300 MB free >220 MB **không đủ chứng minh tải thành công**, vì có thể cần extra temporary files, cache metadata, giải nén và OS reserve.
- **Operations:** kiểm catalog **ở menu** khi online; offline dùng catalog hiện có nếu hợp lệ. `GetDownloadSizeAsync` theo resolver, xác nhận user, `DownloadDependenciesAsync`, `LoadSceneAsync`/`UnloadSceneAsync` theo handle. Cached local content có thể load offline nếu mọi dependencies/metadata sẵn.
- **Memory:** release instance/asset handle theo ownership; **không** cần clear disk cache mỗi lần đóng preview. Với `InstantiateAsync` theo mẫu, dùng `Addressables.ReleaseInstance`.
- **Rollback:** không overwrite bất biến bundles, ngừng promote catalog lỗi, khôi phục routing tới bản tương thích đã kiểm, xác minh CDN, yêu cầu reload scene/menu theo policy và xử lý offline users khi họ có mạng. Nếu app code sai, phát hành **bản app mới**.

## 15. Lỗi thường gặp trong quản lý content

| Hiện tượng | Nguyên nhân thường gặp | Cách điều tra/sửa |
| --- | --- | --- |
| Menu không hiện khi offline | Đã đặt cả loading UI/boot scene ở remote. | Giữ bootstrap UI và thông báo lỗi trong local build. |
| Game chạy Editor nhưng player không load prefab | Không build Addressables content đúng target/profile, thiếu address trong catalog. | Kiểm player build, active profile, key, catalog và build report. |
| Remote prefab có Missing Script | C# class chưa tồn tại trong player hoặc serialized type khác. | App/content compatibility, không chỉ upload prefab mới. |
| Texture/shader hồng trên Android | Sai platform bundle, shader variant bị strip, render pipeline lệch. | Test GPU Android build, shader/material dependencies. |
| StreamingAssets đọc được PC nhưng lỗi Android | File nằm trong APK/JAR, dùng `File.ReadAllText` trên URI. | Dùng `UnityWebRequest` ở Android và kiểm request result. |
| `GetDownloadSizeAsync` báo 0 nhưng load fail | Catalog/cache không đúng, dependencies invalid hoặc lỗi deserialize/runtime. | Kiểm operation error, resolver, hash, actual load; không coi size 0 là Pass. |
| Tải lại toàn bộ asset mỗi lần mở game | Hash/URL thay đổi không cần, xóa cache tùy tiện, catalog routing sai. | Kiểm immutable bundles, cache hits và content update workflow. |
| Đổi một icon làm tải lại bundle 500 MB | Bundle quá lớn hoặc assets có chu kỳ update khác nhau bị gộp. | Xem build layout, group boundaries, cân bằng request/bundle count. |
| Tải thành công nhưng RAM tăng dần | Quên `Release`/`ReleaseInstance`, scene handles còn giữ. | Profile memory + kiểm ownership của từng operation. |
| Release rồi prefab đang dùng biến mất/lỗi | Release quá sớm, assets có consumer còn sống. | Ràng buộc lifetime tới scene/instance owner, không release theo timer tùy tiện. |
| Bấm Cancel nhưng download vẫn chạy | `Release`/`StopCoroutine` không cam kết hủy network. | Thiết kế UI-cancel semantics rõ và tránh sử dụng kết quả stale. |
| Catalog update trong lúc đang chơi gây lỗi | Các handles/assets v1 còn sống, resolver trỏ v2. | Chỉ update ở safe menu boundary, unload trước. |
| CDN 404 sau publish | Catalog được promote trước khi bundles upload đủ hoặc đường path sai. | Upload bundles trước, verify, rồi promote catalog/hash. |
| User ở app cũ tải catalog mới | Dùng một URL `latest` cho mọi app version. | Route theo app/platform, giữ catalogs cũ. |
| Tải xong không chơi được offline | Catalog mới trỏ bundle chưa cache, cơ chế luôn ping server. | Kiểm đầy đủ dependencies/cache trước vào scene. |
| Không đủ dung lượng dù size hiển thị nhỏ | Chỉ đếm payload, thiếu temporary storage/decompression. | Device storage budget/hiển thị headroom và xử lý lỗi. |
| DLC trả phí có thể tải bằng URL | Chỉ ẩn nút UI, không xác thực entitlement. | Backend authorization/CDN token chính sách phù hợp. |
| Rollback không có hiệu lực ngay | Asset đã load trong RAM, CDN edge cache hoặc metadata local cũ. | Cache/version strategy, safe reload boundary và hướng dẫn restart nếu cần. |
| Quality pipeline sai trên remote level | Remote scene dùng renderer feature/shader chưa có trong app. | App release mới hoặc hạn chế content tới feature set cũ. |
| Android background làm UI loading bị lỗi | Coroutine/scene owner bị destroy hoặc async callback trỏ UI cũ. | Persistent operation owner, result validity và lifecycle tests. |

## 16. Checklist build và phát hành tài nguyên

- [ ] Đã phân loại **built-in/Resources/StreamingAssets/local Addressables/remote Addressables/AssetBundles** theo nhu cầu.
- [ ] App có bootstrap/error/offline menu đủ dùng mà **không cần CDN**.
- [ ] Có danh sách content bắt buộc và optional, yêu cầu tải trước scene rõ ràng.
- [ ] Addressables groups có **address/label ổn định** và không làm download dư theo dependencies.
- [ ] Profile phân biệt **Development/Staging/Production**, đúng remote build/load paths.
- [ ] Remote content được build riêng theo **PC/Android** và app version/channel.
- [ ] Có full content build baseline và lưu **content state file** đúng release để update về sau.
- [ ] Có quy trình content update/restriction và app-code compatibility matrix.
- [ ] Upload **immutable bundles trước catalog/hash**, verify CDN và khả năng rollback.
- [ ] Không dùng một catalog global `latest` cho các app versions không tương thích.
- [ ] Shader variants, materials, textures, render pipeline và serialized components chạy đúng trên player build đích.
- [ ] UI gọi `GetDownloadSizeAsync`, hiển thị dung lượng và xin xác nhận khi tải lớn qua mạng.
- [ ] Mỗi Addressables operation handle có owner, Release/ReleaseInstance/UnloadScene đúng thời điểm.
- [ ] Tách **download/cache disk** khỏi **load/runtime memory**, không xóa cache mỗi lần unload.
- [ ] Có state machine Ready/Downloading/Failed/Offline và Retry/Back rõ, không treo vô hạn.
- [ ] Không giả định cancel UI lập tức hủy HTTP hoặc coroutine vẫn chạy sau OS suspend.
- [ ] Không yêu cầu mạng cho nội dung đã cam kết dùng offline, hoặc giải thích chính sách xác thực nếu bắt buộc.
- [ ] Quản lý storage headroom, cache budget và memory peak trên thiết bị thấp nhất hỗ trợ.
- [ ] Catalog, bundles, config được lấy từ endpoint tin cậy, HTTPS và kiểm nguồn gốc/entitlement khi cần.
- [ ] Không đưa secrets dài hạn hoặc executable code mới vào remote content để né app update.
- [ ] Có QA cho fresh install, cache cũ, offline, packet loss, CDN 404, Android background và nội dung v1/v2.
- [ ] Đã test scene remote load/unload, prefab preview lặp, memory/GC/frame p95-p99 và re-download behavior.
- [ ] Có telemetry **build/content version, catalog/hash, error class và cache context** mà không lộ dữ liệu nhạy cảm.
- [ ] Có rollback/canary plan khi content lỗi và chính sách giữ bundles cho bản app cũ.

**Ghi nhớ:** Quản lý nội dung Unity không chỉ là “đưa AssetBundle lên server”. Bản cài cần **core offline phù hợp**, remote content cần **catalog đúng phiên bản, dependencies đầy đủ và CDN bất biến**, còn runtime phải **quản lý handles, cache và bộ nhớ** theo owner rõ. Một bản cập nhật chỉ đạt khi **tải được, sử dụng được, giải phóng được và có thể phục hồi khi lỗi** trên PC/Android thực tế.

## Tài liệu tham khảo chính thức

- [Unity Addressables package manual](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/index.html): tổng quan groups, profiles, build và runtime.
- [Unity Addressables — Getting Started](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/AddressablesGettingStarted.html): setup Addressables và đánh dấu asset.
- [Unity Addressables — Remote Content Distribution](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/RemoteContentDistribution.html): remote groups, catalogs và remote load paths.
- [Unity Addressables — Content Update Workflow](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/ContentUpdateWorkflow.html): cập nhật nội dung dựa trên content state và restrictions.
- [Unity Addressables — Memory Management](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/MemoryManagement.html): lifetime của operation handles và Release.
- [Unity Addressables — Downloading Dependencies](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/DownloadDependencies.html): tính size, pre-download và cache.
- [Unity Manual — AssetBundles](https://docs.unity3d.com/Manual/AssetBundlesIntro.html): asset bundle, build theo target và dependencies.
- [Unity Manual — Streaming Assets](https://docs.unity3d.com/Manual/StreamingAssets.html): dữ liệu đi kèm app, khác biệt platform.
- [Unity Scripting API — Application.streamingAssetsPath](https://docs.unity3d.com/ScriptReference/Application-streamingAssetsPath.html): đường dẫn StreamingAssets trên các nền tảng.
- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html): nơi lưu dữ liệu có thể ghi.
- [Unity Scripting API — UnityWebRequest](https://docs.unity3d.com/ScriptReference/Networking.UnityWebRequest.html): tải dữ liệu và đọc file theo URI khi phù hợp.
- [Unity Manual — Build Profiles / Build Settings](https://docs.unity3d.com/Manual/BuildSettings.html): cấu hình build và target platform theo Unity version.
- [Unity Documentation — Cloud Content Delivery](https://docs.unity.com/ugs/en-us/manual/ccd/manual): phân phối nội dung qua storage/CDN khi dự án sử dụng dịch vụ này.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU, memory và frame spikes khi load/unload.

> **Lưu ý phiên bản:** tên Addressables menu, `CheckForCatalogUpdates`/`UpdateCatalogs` overload, cách quản lý auto-release, content-update restrictions, cache cleanup, PAD integration và Build Profiles có thể khác theo **Unity Editor, Addressables package, platform/graphics API và dịch vụ phân phối**. Mã C# được diễn giải theo **Addressables 1.21-style**; trước khi áp dụng vào game thật, dùng tài liệu **đúng phiên bản đã cài**, biên dịch và kiểm tra bằng player builds có cache trống/cũ trên PC và Android. Chưa có con số dung lượng hay hiệu năng nào trong bài được xem là benchmark thiết bị thật.
