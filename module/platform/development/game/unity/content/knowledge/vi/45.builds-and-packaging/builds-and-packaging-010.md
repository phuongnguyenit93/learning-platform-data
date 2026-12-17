# Kiểm tra khởi động, tài nguyên, lưu dữ liệu và vòng chơi trong bản release của Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, một trò chơi được xây dựng từ scene, GameObject, prefab, các hành vi C# với `MonoBehaviour`, hệ vật lý, hình ảnh, âm thanh và những tài nguyên được tải theo nhu cầu. Khi phát hành, tất cả các thành phần ấy phải hoạt động **trong Player build trên thiết bị đích**, không chỉ trong Unity Editor. Bản build tạo thành công vẫn có thể mở vào sai scene, thiếu shader, không lưu tiến trình, treo khi trở lại từ nền hoặc gặp lỗi sau vài vòng chơi.

Bài thuộc chương **Build và đóng gói**, tập trung vào nhiệm vụ: **kiểm tra khởi động, tài nguyên, lưu dữ liệu và vòng chơi trong bản release**. Mục đích không phải liệt kê mọi thiết lập build một lần nữa, mà là xây một **quy trình kiểm chứng sau build**, có tiêu chí đạt, bằng chứng và cách xử lý thất bại. Các ví dụ có thể áp dụng với Unity trên desktop, Android, iOS và WebGL khi tính đến những khác biệt nền tảng.

Sau bài, bạn có thể:

1. Phân biệt kết quả **Build Succeeded**, **Player launches**, **Game playable**, **Save survives restart** và **Release accepted**.
2. Thiết kế smoke test từ **mở ứng dụng → bootstrap → menu → vào game → kết thúc vòng chơi → lưu → thoát → mở lại**.
3. Kiểm tra **cold start, warm start, lần chạy đầu, thời gian tương tác được** và lỗi chỉ xảy ra trên thiết bị thật.
4. Phân loại tài nguyên theo **scene references, Resources, StreamingAssets, Addressables, AssetBundles, shader variants, font, audio và native plugins**.
5. Kiểm thử save/load, rollback, save schema migration, dữ liệu hỏng và lỗi ghi mà **không làm mất save thật của người dùng**.
6. Đo những điểm then chốt của vòng chơi: spawn, input, physics, pause/resume, kết quả thắng/thua, replay, reload và memory growth.
7. Viết mã C# chẩn đoán **scene và tài nguyên được đóng gói**, cùng phép thử **lưu–đọc–xóa một tệp QA riêng**.
8. Xây release gate, ma trận thiết bị, bảng ghi lỗi và quy trình tái kiểm tra sau mỗi lần sửa.
9. Phân biệt một báo cáo “PASS trên Editor” với **PASS có bằng chứng ở đúng release configuration**.

**Giới hạn:** Ví dụ sử dụng API Unity phổ biến nhưng không khẳng định hoạt động không cần chỉnh sửa trên mọi phiên bản Editor/SDK. Đường dẫn, cách tạo Build Profiles, quản lý Addressables và chính sách của cửa hàng thay đổi theo phiên bản/nền tảng. **Chưa có kết quả kiểm thử runtime thực tế nào được giả định là đã thực hiện**.

## 1. Release build không phải chỉ là Development Build bỏ Console

Một nhóm thường đi qua nhiều cấp bằng chứng:

| Cấp | Điều thật sự được xác minh | Điều chưa được chứng minh |
| --- | --- | --- |
| **Editor Play Mode chạy** | Gameplay cơ bản trong Editor | Runtime, asset stripping, đóng gói và thiết bị |
| **Build pipeline thành công** | Unity tạo artifact theo cấu hình | Ứng dụng khởi chạy và hoạt động |
| **Player mở được** | Process vào màn hình đầu tiên | Tải đủ tài nguyên hay đi hết vòng chơi |
| **Smoke test thành công** | Một đường chơi đại diện chạy được | Mọi level, save migration và tải lâu dài |
| **Regression test đạt** | Các chức năng đã lựa chọn không suy giảm | Không còn mọi lỗi có thể xảy ra |
| **Release gate đạt** | Các tiêu chí chất lượng, quyền riêng tư, phân phối và vận hành đã thống nhất | Tuyệt đối không có bug |

Một **Release build** thường không bật `Development Build` và `Script Debugging`, có thể dùng backend/stripping/graphics/signing khác bản debug. Các khác biệt này có thể làm lộ lỗi chỉ có ở Release, chẳng hạn:

- Type được dùng qua reflection bị managed stripping loại bỏ.
- Shader variant hoặc native plugin không được đóng gói đúng.
- Thời gian thực thi thay đổi khiến race condition xuất hiện.
- Endpoint hoặc configuration của môi trường Release khác staging.
- Điều kiện `#if DEVELOPMENT_BUILD` làm tính năng chỉ hoạt động ở QA.
- Asset catalog trong Editor được truy cập qua AssetDatabase, nhưng Player không có.

**Nguyên tắc:** hãy test bằng **artifact gần nhất với sản phẩm thực sự phát hành**. Nếu cần một bản *release-like QA*, giữ backend, stripping, graphics, asset content và signing gần release; chỉ thêm đúng những công cụ chẩn đoán được phép, ghi rõ khác biệt.

## 2. Release acceptance contract: xác định thế nào là “chạy được”

Trước khi bấm Build, nhóm cần mô tả **hành vi quan sát được**.

Giả sử game mẫu có:

- `00_Bootstrap`: khởi tạo cấu hình và service.
- `10_MainMenu`: màn hình chính.
- `20_Gameplay`: vòng chơi gồm spawn, điều khiển, chiến đấu, thắng/thua.
- `30_Result`: hiển thị kết quả, tiếp tục hoặc chơi lại.
- Một save slot trong bộ nhớ bền vững theo nền tảng, có thể lưu checkpoint và cài đặt.

### Hợp đồng tối thiểu

| Bước | Hành vi cần thấy | Bằng chứng |
| --- | --- | --- |
| Mở ứng dụng | Logo/khởi động, không treo vô hạn | Video hoặc log thời gian |
| Khởi tạo | Không lỗi bắt buộc; service cần thiết đạt ready hoặc fallback | Mã trạng thái/QA notes |
| Menu | Nút nhìn thấy, input và âm thanh hoạt động | Ảnh màn hình + thao tác |
| New Game | Gameplay scene tải đúng, player spawn | Scene, checkpoint, screenshot |
| Vòng chơi | Di chuyển, tương tác, gây/nhận damage đúng | Lệnh kiểm thử và kết quả |
| Kết thúc | Chỉ commit một kết quả thắng/thua | Kết quả, event/state count |
| Lưu | Dữ liệu được ghi đúng nơi, đúng format | QA save verification |
| Thoát và mở lại | Tiến trình/cài đặt được khôi phục theo chính sách | Before/after state |
| Chơi lại | Trạng thái vòng trước được reset đúng | Replay test |
| Rời ứng dụng | Không mất dữ liệu do đóng app đúng luồng | Save integrity check |

Phải ghi **điều kiện đầu vào**: hệ điều hành, tài khoản QA, quyền ứng dụng, network state, cấu hình graphics, build ID và trạng thái save ban đầu. Một smoke test trên thiết bị sạch khác với kiểm thử **update từ bản trước giữ nguyên save**.

## 3. Sơ đồ một vòng smoke test Release

```mermaid
flowchart TD
    A["Cài Player artifact đã xác minh"] --> B["Cold launch / lần đầu"]
    B --> C{"Bootstrap/mandatory services OK?"}
    C -->|"Không"| X["FAIL + bằng chứng chẩn đoán"]
    C -->|"Có"| D["Menu responsive, input/audio/UI OK"]
    D --> E["New Game → Gameplay loaded"]
    E --> F{"Required assets/controls OK?"}
    F -->|"Không"| X
    F -->|"Có"| G["Chơi một vòng → kết quả đúng"]
    G --> H["Save / checkpoint"]
    H --> I["Thoát hoặc kết thúc process có kiểm soát"]
    I --> J["Relaunch → Continue/Load"]
    J --> K{"State matches expected?"}
    K -->|"Không"| X
    K -->|"Có"| L["Replay + pause/resume + memory check"]
    L --> M["PASS trong phạm vi test đã ghi"]
```

Nếu game không có save giữa các màn, thay checkpoint bằng chính sách thực: chỉ ghi sau level, sau chiến thắng, khi bấm Save hoặc theo autosave. **Không đặt kỳ vọng save sau mọi thao tác nếu sản phẩm chưa thiết kế như vậy**.

Một smoke test là đường đi ngắn có khả năng lặp lại. Nó **không thay thế** kiểm thử tất cả tính năng, nhưng nên chạy sau mọi thay đổi ảnh hưởng tới build, scene, resources hoặc dữ liệu.

## 4. Chuẩn bị artifact trước khi kiểm thử

Điều đầu tiên không phải mở game mà là xác nhận **đang thử đúng bản**.

### Hồ sơ build tối thiểu

| Trường | Ví dụ cần ghi | Vì sao |
| --- | --- | --- |
| Build ID | `qa-release-2026.12.15-07` | Không nhầm bản cũ và bản mới |
| Source revision | Commit/hash theo CI | Truy vết code |
| Unity Editor / packages | Phiên bản cụ thể | Reproduce tương thích |
| Build Profile | `Android_ReleaseQA` | Phân biệt Dev/Release |
| Target + architecture | Android ARM64 / Windows x64 | Plugin/backend có thể khác |
| Backend + stripping | IL2CPP / mức stripping | Phát hiện lỗi runtime |
| Graphics API + quality | Vulkan/Metal/D3D... | So GPU/rendering |
| Scenes + catalog | Build scenes, Addressables content revision | Tránh scene/asset mismatch |
| Version + identifier | App version, bundle/package ID | Kiểm thử update |
| Artifact checksum | SHA-256 hoặc cơ chế tương đương | Xác nhận không bị đổi |
| Signing/distribution | QA signing/TestFlight/internal track... | Đường cài thực |
| Test matrix | Devices, OS, network state | Xác định phạm vi PASS |

**Không đưa keystore password, API token, Relay join secret hay cloud credential vào manifest**. Build ID có thể công khai; bí mật vận hành thì không.

### Cài mới và nâng cấp là hai bài test độc lập

- **Clean install:** thiết bị/profile QA chưa có save/app data.
- **Update install:** cài bản trước, tạo tiến trình, sau đó cập nhật **trên cùng ứng dụng/identity/storage**.
- **Reinstall:** một số nền tảng/quy trình có thể xóa app data hoặc giữ một phần cloud data. Không giả định giống update.
- **Cache-warm start:** có thể tận dụng cache đã tồn tại; khác fresh install.

Nếu vô tình **uninstall ứng dụng** trước khi test update, bạn đã đánh mất điều kiện cần để kiểm tra save migration. Chỉ thao tác trên tài khoản và thiết bị QA hoặc bản sao lưu được ủy quyền.

## 5. Kiểm tra khởi động: cold, warm và first-run

Ba trường hợp này hay bị gộp nhầm.

| Kịch bản | Trạng thái ban đầu | Điều cần quan sát |
| --- | --- | --- |
| **First run** | App vừa cài, chưa có settings/save | Intro, quyền truy cập, tạo storage, lựa chọn ngôn ngữ |
| **Cold start** | Process chưa chạy, data có thể đã tồn tại | Thời gian mở process, bootstrap, load menu |
| **Warm/resume** | App đang nền/bị tạm dừng, process có thể còn | Khôi phục input/audio/network, không tạo singleton trùng |
| **Process-death recovery** | OS đã kill app trong nền hoặc crash | Đọc save/checkpoint và xử lý phiên chưa kết thúc |
| **Offline cold start** | Không có mạng từ trước khi mở | Fallback hợp chính sách, không treo ở login |
| **Version-update start** | Dữ liệu được tạo từ build cũ | Migration và khôi phục nhất quán |

**Cold start không đồng nghĩa fresh install.** Một cold start vẫn có shader caches, asset data và save tạo từ phiên trước. Cần ghi rõ điều kiện.

### Mốc thời gian khởi động

Không chỉ đo “từ gọi `Start()` đến scene load”; người chơi quan tâm **từ lúc mở ứng dụng đến lúc có thể tương tác**.

- `T0`: thao tác mở app / process launch theo công cụ nền tảng.
- `T1`: Unity runtime bắt đầu, splash/first frame.
- `T2`: Bootstrap hoàn tất những bước bắt buộc.
- `T3`: Menu render và **input hoạt động**.
- `T4`: Nội dung gameplay sẵn sàng sau bấm New Game.

Các duration:

\[
T_{\text{launch-to-interactive}}=T3-T0
\]

\[
T_{\text{menu-to-gameplay-ready}}=T4-T3
\]

Nếu chỉ ghi `Time.realtimeSinceStartupAsDouble` ở script `Start`, bạn **không đo được đầy đủ T0→T1** vì phần startup trước managed code đã trôi qua. Dùng công cụ OS/device hoặc video timestamp để đo end-to-end, dùng Unity markers để khoanh vùng từng đoạn.

### Những lỗi startup điển hình

- Bootstrap scene không được đưa vào build hoặc không ở đầu.
- `Awake` ở gameplay truy cập service chưa init.
- Cấu hình online bắt buộc nhưng app không có offline/error UI.
- Canvas bị che bởi splash/loading overlay.
- Chưa cấp quyền file/camera/microphone theo tính năng.
- Một prefab có serialized reference bị thiếu trên Player.
- Shaders/Addressables tải nặng gây black screen không có tiến trình.
- Startup chạy ở Editor nhưng release có code stripping hoặc defines khác.

## 6. Bootstrap và scene transition phải được kiểm chứng thật

Một bootstrap tốt không nhất thiết nhiều code, nhưng phải có **trạng thái và điểm kết thúc rõ**.

```text
BOOTSTRAP
 ├── Load local config + save metadata
 ├── Choose platform/quality/locale
 ├── Initialize required services (timeout/fallback)
 ├── Verify essential assets/catalog
 └── MainMenu READY
       ├── New Game → Gameplay
       ├── Continue → Gameplay + saved state
       ├── Settings → change + persist
       └── Exit / background
```

### Checklist chuyển scene

1. Scene Bootstrap/Menu/Gameplay được đóng gói **đúng build profile** hoặc phân phối qua content catalog đúng cách.
2. Không có scene duplicate names làm `SceneManager.LoadSceneAsync` tải nhầm.
3. Không có nhiều `EventSystem` hoặc `AudioListener` hoạt động ngoài ý định.
4. `DontDestroyOnLoad` managers không bị nhân đôi qua mỗi lần quay Menu.
5. `OnDisable`, `OnDestroy` và event subscriptions được dọn khi unload.
6. Scene async load có loading UI, timeout/error policy và không để loading overlay che vĩnh viễn.
7. Các scene additive được unload theo đúng ownership, không bỏ lại physics/world state.
8. Khi reload Gameplay, player spawn chỉ một lần, không mang đối tượng từ vòng trước.
9. Scene change không kích hoạt save không mong muốn hoặc xóa save.
10. Mọi scene game thực được thử qua **đường menu release**, không chỉ mở thẳng từ Editor.

### Đừng đồng nhất “đã kích hoạt scene” với “gameplay ready”

`LoadSceneAsync` hoàn tất không bảo đảm mọi Addressables, dịch vụ, shader warm-up hoặc streaming assets đã sẵn sàng. Game cần một khái niệm **Ready** theo sản phẩm (input được nhận, player spawn, dữ liệu trọng yếu có mặt).

Với multiplayer, thêm kiểm tra **network scene synchronization, PlayerObject, session authority và connection readiness**; không bắt đầu vòng chơi chỉ vì client nhìn thấy một scene cùng tên.

## 7. Kiểm tra tài nguyên theo đường đóng gói

Tài nguyên có thể xuất hiện đúng trong Editor nhưng thiếu ở release do chúng đi qua nhiều pipeline.

| Tài nguyên | Đường vào Player | Lỗi thường gặp |
| --- | --- | --- |
| **Prefab/Material/Texture** | Serialized reference từ scene/prefab đã đóng gói | Reference Missing, dependency bị loại |
| **Shader/variant** | Graphics pipeline, shader stripping/collections | Material màu hồng, variant thiếu |
| **AudioClip/AudioMixer** | Scene/prefab reference hoặc asset loading | Mất âm thanh, import settings sai |
| **TMP font/fallback** | Text/font asset dependencies | Mất ký tự tiếng Việt, chữ thành ô vuông |
| **Resources** | `Assets/.../Resources` → `Resources.Load` theo path | Sai path/case, asset bị thiếu, memory phình |
| **Addressables** | Catalog + AssetBundles + dependency graph | Catalog/bundle không được build hoặc deploy |
| **StreamingAssets** | Data copy vào Player theo platform | Sai cách đọc đường dẫn, nhất là Android/WebGL |
| **Native plugins** | Platform import settings/ABI | DLL/SO/framework load fail |
| **ScriptableObject config** | Serialized reference / content system | Default settings của Editor bị dùng thay profile release |
| **Save data** | `persistentDataPath` hoặc backend riêng | Nhầm với read-only asset path, migration lỗi |

**Không dùng `UnityEditor.AssetDatabase` để lấy tài nguyên trong runtime code.** API này chỉ tồn tại trong Editor. Nếu một asset được code tìm thấy bằng AssetDatabase khi Play Mode, hãy xác nhận cách tải runtime là serialized reference, Resources, Addressables hoặc cơ chế tương đương.

### Ba bài test tài nguyên trọng yếu

**A. Serialized reference:** scene chứa một bootstrap component có reference tới icon/audio/config quan trọng. Trên Player, kiểm tra reference có được gán và asset có thể dùng được; không chỉ kiểm tra GameObject script có tồn tại.

**B. Runtime load:** yêu cầu asset theo **đúng key/path** đang dùng trong gameplay. Bài test phải kiểm tra giá trị trả về, các dependency và hành vi sau load.

**C. Sau unload/reload:** thoát gameplay về menu, tải lại; asset vẫn đúng, không leak, không dùng reference tới destroyed object.

### Đừng coi size nhỏ là đúng

Một Release nhỏ đi bất thường có thể do **thiếu Addressables content, shader variants hoặc scene**. Ngược lại, size lớn có thể do dependency trùng và Resources quá nhiều. Kết luận phải dựa trên **build report + hành vi Player + memory/asset inspection**.

## 8. Addressables và nội dung từ xa: phiên bản phải đi cùng nhau

Nếu game dùng Addressables, có ít nhất hai sản phẩm cần kiểm tra: **Player build** và **content/catalog** mà Player tham chiếu.

```text
Player Build 1.2.0
      │
      ├── Local Addressables catalog/bundles
      │
      └── Remote catalog / content revision R42
                  │
                  ├── Dependencies
                  ├── AssetBundles / CDN path
                  └── Download/caching/version policy
```

Các giá trị là ví dụ. Không khẳng định mọi dự án có remote catalog; nhiều game chỉ dùng content local.

### Các trường hợp kiểm thử bắt buộc nếu có Addressables

1. **Clean install + online:** catalog/bundles được tải hoặc đọc local; scene vào gameplay.
2. **Offline:** chỉ các nội dung **đã sẵn có và chính sách cho phép** mới tải được; không giả định remote content tự xuất hiện.
3. **Cache cold/warm:** đo thời gian và bytes tải theo trạng thái cache.
4. **Version mismatch:** Player cũ không vô tình tải schema/asset không tương thích.
5. **Missing remote bundle/404:** UI báo lỗi có đường retry/quay menu; không treo vô hạn.
6. **Corrupt download:** có cơ chế phát hiện/tải lại theo Addressables/provider; không tiếp tục sử dụng dữ liệu sai.
7. **Release handle đúng vòng đời:** assets loaded theo API cần được release theo cơ chế quản lý; không unload khi vẫn còn được dùng.
8. **Content update:** kiểm tra tên key/address và dependency không mất khi xuất catalog mới.
9. **Shader/material/TMP:** kiểm tra runtime load và render đúng, không chỉ báo handle success.
10. **CDN domain và credentials:** không nhúng access keys có quyền quản trị trong Player; test staging và production đúng cách.

### Ví dụ phân biệt ba điểm lỗi

- `Asset load fails` ngay cả khi local catalog có key → xem asset reference/dependency/import.
- `Key not found` hoặc invalid location → xem catalog version/key.
- `Download fails`/timeout → xem network/CDN/config/cache, không sửa prefab trước khi có bằng chứng.

Không mở rộng bài thành tutorial toàn bộ Addressables; điều cần nắm là **Release test phải dùng đúng catalog và đường phân phối thực**.

## 9. Texture, shader, audio, font: nội dung “có mặt” chưa đủ

**Presence** và **correct rendering/playback** là hai điều kiện khác nhau.

### Visual regression

- Material không bị hồng do thiếu shader/variant.
- Texture compression và color space không làm sai icon/UI.
- URP/HDRP renderer features phù hợp target.
- Camera clear/postprocess/lighting giữ gameplay dễ đọc.
- Font tiếng Việt có dấu; fallback TMP không đổi glyph thành ô vuông.
- UI không tràn safe area khi đổi resolution hoặc locale.
- Animation clip, Animator transitions, particle/VFX có thể chơi sau khi asset load.
- Các quality tiers vẫn hiển thị vật thể gameplay quan trọng.

### Audio regression

- Clip play được, mixer groups và volume settings đúng.
- Mute/volume đã lưu được áp dụng sau restart.
- Khi app pause/resume, audio không nhân đôi hoặc im lặng mãi.
- Scene transition không để hai bản nhạc nền cùng chạy ngoài ý định.
- Asset load thất bại không chặn game vô hạn.
- Trên mobile, kiểm tra chế độ silent/audio focus theo kỳ vọng nền tảng.

### Native/managed plugin regression

Một plugin có thể chạy tốt trong Editor nhưng thiếu library khi build IL2CPP/ARM64. Test **đường chức năng thật sử dụng plugin** (ví dụ input, thanh toán sandbox, platform service) trên đúng kiến trúc; không chỉ quan sát app khởi động.

## 10. Save/load: định nghĩa trạng thái gì phải sống qua restart

Trước khi code test, ghi lại **save contract**.

Ví dụ game gồm các trường:

| Dữ liệu | Có lưu không? | Kiểm tra sau load |
| --- | --- | --- |
| `schemaVersion` | Có | Có đường migrate từ bản cũ |
| Checkpoint/level ID | Có | Trở lại vị trí gameplay hợp lệ |
| Inventory ID và số lượng | Có | Không mất/nhân đôi |
| Tiền thưởng đã commit | Có theo authority | Không cộng thêm do retry |
| Settings âm thanh/độ phân giải | Có | Khôi phục khi mở lại |
| Tutorial completed | Có | Không bắt học lại ngoài chính sách |
| HP/timer giữa trận | Tùy thiết kế | Có quy tắc resume/restart rõ |
| Object references runtime | Không lưu trực tiếp theo instance pointer | Khôi phục bằng IDs/definitions |
| Network auth token | Không đưa tùy ý vào save | Identity SDK/secure storage theo policy |
| Session correlation/debug ID | Thường không cần | Tránh biến thành định danh dài hạn |

Đối với game đơn người, nguồn chân lý của một số progress có thể là local save. Với game cạnh tranh/nhiều người, **client save không được dùng để tự chứng minh phần thưởng hoặc xếp hạng**; cần server/backend authority theo thiết kế.

### Những trạng thái lưu khác nhau

- **Saved successfully:** thao tác ghi báo thành công theo API.
- **Read successfully:** có thể mở và parse dữ liệu.
- **Semantically valid:** schema/version/ranges/references được xác nhận.
- **Restored successfully:** gameplay/UI phản ánh đúng dữ liệu đã lưu.
- **Durable after process exit:** dữ liệu thực sự còn khi app tắt/mở lại, thiết bị reset hoặc storage sync theo platform.

Chỉ `File.WriteAllText` không chứng minh cả năm điều kiện. Bài tập phải kiểm tra **round trip trong phiên** và **restart thật** như hai ca riêng.

## 11. Đường lưu dữ liệu và thao tác an toàn

Unity có `Application.persistentDataPath` như một nơi lưu dữ liệu bền vững theo nền tảng được hỗ trợ. Tuy nhiên đường dẫn, quyền truy cập và cơ chế backing storage **khác nhau trên desktop, Android, iOS, WebGL và một số target đặc biệt**.

### Quy tắc thiết kế

1. Sử dụng **runtime-writable location** phù hợp target, không ghi vào `Assets` hoặc asset bundle.
2. Không coi `StreamingAssets` là thư mục ghi save.
3. Không hardcode `C:\GameSave` hoặc `/Users/name/...` cho mọi thiết bị.
4. Thực hiện IO có xử lý lỗi: hết dung lượng, mất quyền, dữ liệu hỏng, file lock và timeout.
5. Ghi dữ liệu theo **schema version**; có bounds và validation.
6. Không để save thay đổi nửa chừng khi scene unload nếu có thao tác bất đồng bộ.
7. Với save quan trọng, xây cơ chế **temporary file + verify + atomic/transactional replacement thích hợp platform** và backup/recovery khi cần.
8. Thử **process kill giữa lúc ghi**, không chỉ thoát bằng nút Exit.
9. Nếu dùng cloud save, có **conflict resolution, version/ETag và authentication** theo dịch vụ; không mặc định “local mới nhất luôn đúng”.
10. Không in nội dung save, token hoặc thông tin người dùng vào log QA công khai.

**Không có một công thức `File.Replace`/atomic rename đúng trên mọi target, đặc biệt WebGL/mobile backing store.** Thiết kế production phải dựa khả năng file system/backend thực của nền tảng và có cơ chế recover khi thao tác ghi bị ngắt.

### Bảo vệ save người dùng trong QA

Khi kiểm thử:

- Chọn **QA account, test device/profile hoặc bản sao lưu đã được ủy quyền**.
- Tạo test slot/file **khác hẳn production save**.
- Không xóa thư mục `persistentDataPath` để “làm sạch” nếu chứa dữ liệu cần giữ.
- Với migration, chuẩn bị bản copy save từ build cũ đã được kiểm chứng; giữ nguyên bản gốc.
- Thử file hỏng/mất quyền trong **sandbox QA**, không phá dữ liệu của người chơi.
- Sau test, dọn đúng file có prefix do test sở hữu, không dùng wildcard/delete-recursive toàn bộ thư mục.

## 12. C# lab A: Release bootstrap và packaged asset probe

Đoạn script kiểm tra **có scene và assets tối thiểu trong Player**, không tự động tải các scene hay tác động save. Nó có thể chạy trong bản **release-like QA** nếu được bật, vì kiểm thử Release không nên phụ thuộc duy nhất vào `#if DEVELOPMENT_BUILD`.

### Giả định

- Project có `00_Bootstrap` trong build scene list ở vị trí đầu.
- Có `10_MainMenu` và `20_Gameplay` trong scene list theo tên **duy nhất**.
- Inspector gán prefab, config, icon và shader cần dùng.
- Script chỉ chạy trên QA build bằng nút/flag được cấu hình **tắt trong production**.
- Không dùng `UnityEditor.AssetDatabase` trong Player.

Tạo `ReleaseBootProbe.cs`:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ReleaseBootProbe : MonoBehaviour
{
    [Header("QA ONLY - disable in production")]
    [SerializeField] private bool runOnStartupInQa;

    [Header("Expected build scenes")]
    [SerializeField] private string expectedBootScene =
        "00_Bootstrap";
    [SerializeField] private string expectedMenuScene =
        "10_MainMenu";
    [SerializeField] private string expectedGameScene =
        "20_Gameplay";

    [Header("Essential packaged assets")]
    [SerializeField] private GameObject requiredPlayerPrefab;
    [SerializeField] private TextAsset requiredGameConfig;
    [SerializeField] private Sprite requiredUiSprite;
    [SerializeField] private Shader requiredGameplayShader;

    private void Start()
    {
        if (runOnStartupInQa)
            RunQaChecks();
    }

    // Có thể gắn vào Button.onClick trong QA panel.
    public void RunQaChecks()
    {
        int failures = 0;
        Scene active = SceneManager.GetActiveScene();

        Check(
            active.name == expectedBootScene,
            "Correct bootstrap scene",
            ref failures);

        Check(
            Application.CanStreamedLevelBeLoaded(
                expectedMenuScene),
            "Main menu included in build",
            ref failures);

        Check(
            Application.CanStreamedLevelBeLoaded(
                expectedGameScene),
            "Gameplay included in build",
            ref failures);

        Check(
            requiredPlayerPrefab != null,
            "Player prefab reference",
            ref failures);

        Check(
            requiredGameConfig != null &&
            requiredGameConfig.bytes.Length > 0,
            "Gameplay config asset",
            ref failures);

        Check(
            requiredUiSprite != null,
            "UI sprite reference",
            ref failures);

        Check(
            requiredGameplayShader != null &&
            requiredGameplayShader.isSupported,
            "Gameplay shader supported",
            ref failures);

        Debug.Log(
            "[RELEASE-QA] BootChecks failures=" + failures +
            " AppVersion=" + Application.version +
            " Platform=" + Application.platform +
            " Graphics=" + SystemInfo.graphicsDeviceType,
            this);
    }

    private void Check(
        bool passed, string checkName, ref int failures)
    {
        if (passed)
            return;

        failures++;

        // Không log đường dẫn save, token hay data cá nhân.
        Debug.LogWarning(
            "[RELEASE-QA] FAIL " + checkName,
            this);
    }
}
```

### Chạy lab

1. Gắn component vào GameObject trong Bootstrap, gán bốn serialized references.
2. Với Release QA, bật `runOnStartupInQa` hoặc gọi `RunQaChecks()` từ panel QA.
3. Build profile có scenes thật tương ứng với ba tên và output artifact được xác minh.
4. Cài/chạy Player; chụp log chẩn đoán không chứa secrets.
5. Loại `20_Gameplay` khỏi QA build scene list để quan sát phép kiểm tra fail có chủ đích, **sau đó khôi phục trước acceptance**.
6. Thử shader không được target hỗ trợ: probe báo fail nếu `isSupported` false; tiếp tục test hình ảnh để phát hiện variant/material lỗi.
7. So cùng bài test trên thiết bị target để xác định thiếu reference/graphics khác với Editor.
8. Đặt `runOnStartupInQa = false` và loại các thành phần QA không cần khỏi release production theo quy trình.

### Những giới hạn phải hiểu

- `Application.CanStreamedLevelBeLoaded` kiểm tra scene trong build scene list thông thường; nó **không xác minh Addressables scene**.
- Một reference khác null **không chứng minh prefab có thể spawn thành công** hay mọi component/dependency đã hợp lệ.
- `Shader.isSupported` không bảo đảm tất cả shader variants/material paths render chính xác.
- Việc truy cập `TextAsset.bytes` tạo bản dữ liệu trong memory; chỉ dùng với **config nhỏ trong QA**.
- Script kiểm tra **tên scene**, nên cần tránh tên scene trùng; nếu có, dùng đường dẫn/manifest rõ.
- Nếu chạy thủ công sau khi đã chuyển sang Main Menu, phép kiểm tra Bootstrap sẽ fail theo thiết kế. Probe này được dự kiến chạy **lúc Bootstrap**.
- Đây là chẩn đoán **release-like QA**, không nên luôn bật trong production; log có thể gây overhead hoặc tiết lộ cấu hình sản phẩm.
- Gắn serialized references vào Bootstrap có thể làm Unity đóng gói các asset vào build; **không dùng probe để ép đóng gói toàn bộ project**. Chỉ tham chiếu vài asset trọng yếu có trong kiến trúc thật.

## 13. C# lab B: thử lưu–đọc–xóa trong vùng QA độc lập

Phép thử sau **không dùng hoặc ghi đè save slot của game**. Nó tạo một file có tên ngẫu nhiên bên dưới `Application.persistentDataPath`, ghi một record nhỏ, đọc lại, so dữ liệu và xóa **đúng file vừa tạo** trong `finally`.

Nó dùng **file I/O đồng bộ** để bài học rõ ràng: **chỉ gọi khi QA chủ động kích hoạt**, không đặt trong `Update` hay vòng gameplay. Với production save lớn, dùng một kiến trúc async/background/transaction phù hợp Unity/platform mà không gọi Unity Object API sai thread.

Tạo `ReleaseSaveRoundTripProbe.cs`:

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class ReleaseSaveRoundTripProbe : MonoBehaviour
{
    [Serializable]
    private sealed class ProbeSave
    {
        public int schemaVersion;
        public int checkpoint;
        public int coins;
        public string qaMarker;
    }

    // Gắn vào Button.onClick của QA panel.
    public void RunQaSaveProbe()
    {
        string root = Application.persistentDataPath;

        if (string.IsNullOrWhiteSpace(root))
        {
            Debug.LogWarning(
                "[RELEASE-QA] Persistent path unavailable.",
                this);
            return;
        }

        // Không dùng tên file save thật.
        string fileName =
            "qa_save_probe_" +
            Guid.NewGuid().ToString("N") +
            ".json";

        string filePath = Path.Combine(root, fileName);

        var expected = new ProbeSave
        {
            schemaVersion = 1,
            checkpoint = 3,
            coins = 125,
            qaMarker = "qa-round-trip"
        };

        try
        {
            Directory.CreateDirectory(root);

            string json = JsonUtility.ToJson(expected);

            // Chỉ ghi file QA có tên ngẫu nhiên.
            File.WriteAllText(
                filePath,
                json,
                new UTF8Encoding(false));

            string loadedJson =
                File.ReadAllText(
                    filePath,
                    Encoding.UTF8);

            ProbeSave actual =
                JsonUtility.FromJson<ProbeSave>(
                    loadedJson);

            bool passed =
                actual != null &&
                actual.schemaVersion ==
                    expected.schemaVersion &&
                actual.checkpoint ==
                    expected.checkpoint &&
                actual.coins ==
                    expected.coins &&
                actual.qaMarker ==
                    expected.qaMarker;

            if (passed)
                Debug.Log(
                    "[RELEASE-QA] Save round-trip PASS",
                    this);
            else
                Debug.LogWarning(
                    "[RELEASE-QA] Save round-trip FAIL",
                    this);
        }
        catch (Exception error)
        {
            // Không in đường dẫn private hoặc dữ liệu save.
            Debug.LogWarning(
                "[RELEASE-QA] Save IO failure type=" +
                error.GetType().Name,
                this);
        }
        finally
        {
            try
            {
                // Xóa đúng file do probe tạo.
                if (File.Exists(filePath))
                    File.Delete(filePath);
            }
            catch (Exception error)
            {
                Debug.LogWarning(
                    "[RELEASE-QA] QA temp cleanup error=" +
                    error.GetType().Name,
                    this);
            }
        }
    }
}
```

### Những điều bài test chứng minh và chưa chứng minh

**Có thể chứng minh:** trong phiên Player hiện tại, trên nền tảng hỗ trợ file I/O như đang chạy, ứng dụng có thể ghi, đọc, parse và so một payload JSON nhỏ trong vùng lưu theo API.

**Chưa chứng minh:**

- Save của game có đúng schema/inventory/checkpoint.
- Save được bảo toàn qua **app restart, OS kill, device reboot hoặc update**.
- Mọi người dùng có đủ dung lượng và quyền file system.
- Ghi file là atomic hoặc không hỏng nếu app chết giữa chừng.
- Cloud save được đồng bộ và giải quyết xung đột.
- Nơi lưu có bảo mật hoặc encryption phù hợp.
- Cơ chế filesystem/browser sync của **WebGL** đã hoàn tất; WebGL cần test riêng theo môi trường browser/provider và vòng đời trang.

**Rất quan trọng:** không sửa probe thành lệnh xóa toàn bộ `persistentDataPath`. Khi kiểm thử save thật, tạo bản sao của dữ liệu QA trước và dùng đúng game save API, không dùng dữ liệu production của người chơi.

## 14. Kiểm thử save thật và schema migration

Một round-trip test không thay bài kiểm thử tiến trình qua phiên bản. Cần **matrix lưu/đọc trên nhiều thời điểm**.

| Ca | Điều kiện ban đầu | Kết quả cần xác minh |
| --- | --- | --- |
| New profile | Chưa có save | New Game và default values hợp lệ |
| Manual save | Có progress được xác nhận | Save slot có trạng thái mới |
| Restart | Process đã đóng hoàn toàn | Continue khôi phục progress đúng |
| Force termination | App bị kill tại mốc đã định | Không hỏng save đã commit; fallback đúng |
| Update version | Save tạo bởi build cũ | Migrate theo schema, không mất item hợp lệ |
| Corrupt file | Bản copy QA cố tình bị cắt/sửa | Phát hiện, không crash/ghi đè vô điều kiện |
| Full storage | Test device/sandbox được kiểm soát | Lỗi lưu rõ, gameplay fallback theo policy |
| Cloud conflict | Cùng tài khoản có local và remote state khác | Chính sách version/conflict rõ |
| Concurrent save | Autosave và manual save gần nhau | Không race/partial data |
| Multiple slots | Slot A và B | Không ghi nhầm hoặc xóa slot khác |
| Locale/settings change | Đổi ngôn ngữ/âm lượng rồi restart | Persistence đúng theo contract |
| Logout/account switch | Profile QA khác | Không hiển thị nhầm save của người khác |

### Ví dụ version migration

Giả sử bản **1.0** lưu:

```json
{
  "schemaVersion": 1,
  "level": 3,
  "gold": 120
}
```

Bản **1.1** thay `gold` bằng `coins` và thêm `difficulty`:

```json
{
  "schemaVersion": 2,
  "checkpointLevel": 3,
  "coins": 120,
  "difficulty": "normal"
}
```

**Không chỉ đổi tên trường trong C# rồi tin Unity tự hiểu JSON cũ.** Cần một đường migration rõ:

1. Đọc version của record cũ.
2. Parse bằng DTO/schema tương thích hoặc migration layer.
3. Validate giá trị trước chuyển.
4. Map `level → checkpointLevel` và `gold → coins` nếu luật nghiệp vụ cho phép.
5. Cấp default cho field mới (`difficulty`).
6. Tạo **bản dữ liệu mới** và ghi theo chính sách an toàn/backup.
7. Đọc lại để xác minh, chỉ đánh dấu migration thành công khi commit hợp lệ.
8. Xử lý rollback policy nếu bản mới không đọc được hoặc thiếu dữ liệu.

Migration phải tránh thực hiện lại các **phần thưởng/transaction** khi đọc save nhiều lần. Đặt `schemaVersion` không tự làm giao dịch trở nên idempotent; gameplay/back-end cần quy tắc riêng.

## 15. Vòng chơi: không chỉ vào được Gameplay scene

Một đường chơi hợp lệ có thể có nhiều state:

```mermaid
flowchart TD
    A["MainMenu"] --> B["New Game / Continue"]
    B --> C["Load scene + assets + player spawn"]
    C --> D["Playing: input/physics/audio/UI"]
    D --> E{"Kết thúc attempt?"}
    E -->|"Thắng"| F["Commit reward/progress một lần"]
    E -->|"Thua"| G["Commit fail state/chính sách checkpoint"]
    F --> H["Result screen"]
    G --> H
    H -->|"Replay"| C
    H -->|"Menu"| A
    D -->|"Pause/resume"| D
```

### Bảng vòng đời

| Giai đoạn | Kiểm tra |
| --- | --- |
| **Spawn** | Đúng player/prefab, camera/input, không nhân đôi |
| **Input** | Keyboard/gamepad/touch hoạt động trên Player |
| **Movement/physics** | Tốc độ, va chạm, gravity, FixedUpdate policy |
| **Combat/interaction** | Damage/hit/tương tác đúng, có giới hạn |
| **UI/HUD** | HP, thời gian, tutorial, localization cập nhật |
| **Audio/VFX** | Phát đúng, không leak và không che gameplay |
| **Pause** | Time scale, menu và input theo luật thiết kế |
| **Resume** | Không double subscription/timers sau khi quay lại |
| **Win/lose** | Chỉ một transition/result commit cho mỗi attempt |
| **Save** | Ghi đúng checkpoint/reward đã commit |
| **Replay** | Reset world state, timers, spawn pools, RNG theo policy |
| **Return menu** | Không giữ Gameplay objects ngoài chủ ý |
| **Reload scene** | Không thiếu assets hay object reference cũ |
| **Quit/restart** | Dữ liệu bền vững theo hợp đồng |

### Đừng quên object pooling và events

Một game có object pool có thể giữ **enemy health, cooldown, animation state, target references và event listeners** từ vòng trước. Ở Replay lần hai, lỗi có thể mới xuất hiện vì đối tượng được tái sử dụng chứ không tạo mới.

Kiểm tra:

- `OnEnable`/`OnDisable` reset và cleanup state tương ứng.
- Không đăng ký cùng callback hai lần sau đổi scene.
- Không giữ static reference tới destroyed scene object.
- Các singleton persistent tồn tại đúng **một instance**.
- Không cộng reward hai lần khi vừa nhận kết quả thắng vừa xử lý màn Result.

## 16. Vòng đời ứng dụng: pause, resume, mạng và mất tiến trình

Mobile và console có thể suspend app; desktop có thể mất focus; browser có thể ẩn tab hoặc làm mới trang. Không xem `OnApplicationQuit` là nơi duy nhất bảo vệ tiến trình.

### Những tình huống cần thử

| Tình huống | Rủi ro | Hành vi mong đợi |
| --- | --- | --- |
| Home/background khi đang chơi | OS tạm dừng tick/network | Pause/resume theo thiết kế |
| Nhận cuộc gọi/thông báo | Mất focus/audio interruption | Không mất input state hoặc âm thanh vĩnh viễn |
| Đổi ứng dụng rồi quay lại | Render/graphics context, UI input | Scene tiếp tục an toàn |
| Mất mạng trước khi mở app | Auth/Addressables remote timeout | Có UX offline hoặc giải thích rõ |
| Mất mạng khi tải asset | Load task chờ lâu | Retry có giới hạn/cancel và cleanup |
| Process bị kill sau checkpoint | Save chưa flush/commit | Khôi phục từ dữ liệu đã commit |
| Storage full/readonly | Ghi save fail | Không báo “Đã lưu” giả |
| User logout/change profile | Save/identity không khớp | Không chéo dữ liệu tài khoản |
| Clock/time scale thay đổi | Timer/cooldown sai | Dùng mốc thời gian thích hợp |
| Thoát trong cảnh Result | Reward/save chưa commit | Transaction/commit policy bảo vệ dữ liệu |

### Không hứa mọi callback đều được gọi

`OnApplicationPause`/`OnApplicationFocus` có thể hỗ trợ phản ứng khi trạng thái app thay đổi, nhưng hành vi khác theo nền tảng và không thay cơ chế quản lý lifecycle. Một **force kill, native crash, power loss hoặc OS termination** có thể xảy ra mà không gọi callback managed phù hợp.

Vì vậy, dữ liệu quan trọng cần được commit ở **mốc gameplay đáng tin**; không đợi “người chơi nhấn Exit” mới lưu mọi thứ.

## 17. So sánh Release và Development: kiểm thử lỗi do cấu hình

Nếu một lỗi chỉ xuất hiện ở Release, đừng lập tức kết luận code gameplay sai ngẫu nhiên. Hãy so theo lớp.

| Nhóm | Điều có thể khác Dev | Cách xác minh |
| --- | --- | --- |
| **Code stripping** | Reflection/generic types mất | Bản release-like với stripping thật |
| **Scripting backend** | Mono vs IL2CPP | So backend và native compilation |
| **Defines** | `DEVELOPMENT_BUILD` / `UNITY_EDITOR` | Xem code path đã compile |
| **Logging/Diagnostics** | Development log/profiler làm thay timing | Reproduce bằng marker tối thiểu |
| **Graphics/Quality** | Shader variants, optimization, graphics API | Test material/rendering target |
| **Assets/content** | Addressables catalog/bundles khác | So version/hash và load paths |
| **Permissions** | Signing/manifest/entitlements | Xem device permissions và logs |
| **Services/env** | QA vs production endpoints | Kiểm tra config không tiết lộ secrets |
| **Timing** | Race condition hoặc init-order | Test repeat/cold/warm |
| **Obfuscation/packing** | Một số SDK/store/channel thay đổi packaging | Test exact distribution artifact |

**Không sửa lỗi reflection bằng cách tắt hoàn toàn stripping mà không xác định type bị loại.** Dùng cách preserve có chủ đích theo Unity/version, kết hợp test Player.

### Một release gate thực tế

- **Blocker:** không mở được app, mất save, corrupt inventory, gameplay không thể hoàn thành, làm lộ credential, crash nghiêm trọng.
- **High:** asset bắt buộc thiếu ở một device target, màn hình black/freeze thường xuyên, replay hỏng, âm thanh/input không hoạt động.
- **Medium/Low:** cosmetic không chặn gameplay, wording, animation glitch nhỏ và có workaround.
  
Severity phải do team định nghĩa; một lỗi nhìn nhỏ nhưng ảnh hưởng đến thanh toán/accessibility có thể là blocker. Không chỉ lấy số lượng tickets để quyết định phát hành.

## 18. Tính độ tin cậy và đo thời gian Release

### Ví dụ A: tỷ lệ khởi chạy thành công

Một nhóm QA chạy **200 lượt cold launch** (đúng một build/device cohort giả định):

- 188 lần vào menu có thể tương tác theo ngưỡng quy định.
- 12 lần bị treo, crash hoặc timeout trước menu.

Tỷ lệ cold launch success:

\[
\frac{188}{200}\times100\%=94\%
\]

Tỷ lệ thất bại quan sát:

\[
\frac{12}{200}\times100\%=6\%
\]

**94% không phải tỷ lệ người chơi không crash**, cũng không phải kết luận release đã đạt: mẫu nhỏ, điều kiện QA và mức độ nghiêm trọng có thể khác production. Nhóm phải quy định ngưỡng acceptance riêng.

### Ví dụ B: p95 thời gian khởi động

Giả sử có 20 số đo giây, đã sắp tăng dần:

```text
1.1, 1.2, 1.3, 1.4, 1.5,
1.5, 1.6, 1.6, 1.7, 1.7,
1.8, 1.8, 1.9, 2.0, 2.1,
2.2, 2.3, 2.5, 4.8, 6.0
```

Với phương pháp **nearest-rank percentile**:

\[
r_{95}=\lceil0{,}95\times20\rceil=19
\]

Vì vậy **p95 = 4,8 giây**, còn lần lâu nhất là **6,0 giây**. Median là trung bình giá trị thứ 10 và 11: `(1,7 + 1,8)/2 = 1,75 giây`.

Điều này cho thấy một vài lượt khởi động rất chậm có thể bị che nếu chỉ báo trung bình. Tuy nhiên, **20 mẫu chưa đủ để suy mọi thiết bị/điều kiện mạng**; cần phân theo cohort, cold/warm, lần chạy đầu, storage và kết nối.

### Ví dụ C: dữ liệu save và backup

Nếu một save slot có kích thước giả định **256 KiB**, game lưu 5 slot và một bản backup **cho mỗi slot**:

\[
5\times256=1\,280\text{ KiB}=1{,}25\text{ MiB}
\]

Với một bản backup 1:1:

\[
2\times1{,}25=2{,}5\text{ MiB}
\]

Đây mới là dung lượng payload save logic, **chưa tính metadata, encryption overhead, temporary files, filesystem allocation hoặc cloud versions**. Đừng sử dụng con số để xóa backup khi đầy đĩa mà thiếu chính sách recovery.

## 19. Ma trận kiểm thử RB-01 đến RB-26

Dùng một **release-like QA artifact** có cùng scenes/asset content và các thiết lập trọng yếu với bản phát hành. Với mỗi ca, ghi **PASS, FAIL, BLOCKED hoặc NOT RUN**, thiết bị, build ID và evidence. Những ca có thể gây mất dữ liệu chỉ được làm trên **QA profile/test save**.

| Mã | Kiểm thử | Điều kiện đạt |
| --- | --- | --- |
| **RB-01** | Xác minh build ID, profile, checksum | Đúng artifact dự kiến, không nhầm bản cũ |
| **RB-02** | Clean install lần đầu | Khởi động đúng, onboarding/permission hợp lệ |
| **RB-03** | Cold start sau khi đã có save | Menu tương tác, không treo/chạy sai scene |
| **RB-04** | Warm start/resume | Audio/input/UI tiếp tục, không singleton trùng |
| **RB-05** | Bootstrap init có mạng | Service bắt buộc sẵn sàng hoặc lỗi rõ |
| **RB-06** | Bootstrap init offline | Fallback/UX đúng chính sách |
| **RB-07** | Menu → Gameplay | Scene đúng, không thiếu player/camera |
| **RB-08** | Chuyển scene qua lại nhiều lần | Không leak object/event subscriptions |
| **RB-09** | Prefab/material/texture quan trọng | Không Missing refs, shader pink hay asset sai |
| **RB-10** | TMP/Localization fonts | Không thiếu glyph, UI vẫn đọc được |
| **RB-11** | Audio/VFX trên device | Không mất tiếng, particles và animation hoạt động |
| **RB-12** | Addressables local/remote nếu dùng | Catalog/key/bundles/dependencies phù hợp |
| **RB-13** | Addressables offline/cache cold/warm | UX tải/khôi phục đúng policy |
| **RB-14** | Native plugin/IL2CPP/stripping | Không lỗi chỉ trên Release/backend |
| **RB-15** | New Game → thắng/thua → Result | Luật vòng chơi và state commit đúng |
| **RB-16** | Replay ít nhất 5 vòng | Player/enemy/timers/pools reset sạch |
| **RB-17** | Save QA file round-trip | Chỉ tạo/xóa file QA, dữ liệu sau đọc khớp |
| **RB-18** | Save game thật qua restart trên QA profile | Checkpoint/settings/inventory đúng |
| **RB-19** | Update từ build cũ có save QA | Migration không làm mất dữ liệu |
| **RB-20** | Save copy bị hỏng hoặc storage full | Fail an toàn, có recovery/UX rõ |
| **RB-21** | Kill process sau checkpoint/đang save | Dữ liệu đã commit được bảo toàn theo policy |
| **RB-22** | Mobile background/foreground và network switch | Không freeze/duplicate/resume sai |
| **RB-23** | WebGL page reload/storage/cache nếu target | Đọc/ghi và tải asset đúng browser policy |
| **RB-24** | Kiểm thử install/update/distribution | Package/signing/channel đúng |
| **RB-25** | Profile CPU/GPU/memory/thermal 20–30 phút | Không có lỗi tăng dần vượt ngưỡng sản phẩm |
| **RB-26** | Chạy lại smoke test trên artifact cuối cùng | Không sửa code/asset sau khi QA PASS mà chưa test lại |

### Không suy PASS từ thiếu bằng chứng

- Không có thiết bị iOS → không thể PASS kiểm thử iOS.
- Không có phiên bản save cũ → **RB-19 BLOCKED/NOT RUN**, không đoán migration ổn.
- Không có remote catalog → không thể PASS phần remote Addressables nếu game có dùng.
- Không có kịch bản power loss/kill được thiết kế an toàn → không tuyên bố durable save hoàn hảo.
- Không có Release build thật → test trên Development chỉ có thể mang nhãn *preliminary*, chưa phải Release PASS.

## 20. Quy trình điều tra khi Release thất bại

Một lỗi ở bản build nên được phân loại theo **giai đoạn và bằng chứng**.

| Triệu chứng | Nhóm nghi ngờ | Điều tra trước tiên |
| --- | --- | --- |
| App không mở sau cài | Signing/ABI/runtime/OS requirement | Device logs và package metadata |
| Splash rồi màn hình đen | Bootstrap, shader/camera, init bị kẹt | Startup milestones, scene state |
| Menu hiện nhưng không nhận input | Input System/UI/EventSystem | Player input config, focus |
| Vào Gameplay lỗi scene missing | Scene list/profile/Addressables | Effective scene list, catalog |
| Gameplay thiếu object | Prefab ref, stripping, spawn rules | Inspector/build logs/runtime spawn |
| Material hồng/chữ ô vuông | Shader variants/font fallback | Graphics target, font assets |
| Âm thanh chỉ mất trên mobile | Import/audio focus/mixer | Device lifecycle, output settings |
| Save nói thành công nhưng mở lại mất | Sai path, flush/commit/persistence policy | Save logs dạng không nhạy cảm, restart test |
| Save cũ tạo lỗi parse | Schema migration thiếu | QA copy save, versioned DTO |
| Reward tăng gấp đôi sau replay | Duplicate event/transaction | Result commit, idempotency |
| Chạy 10 phút rồi giật | Memory/thermal/pooling/GC | Device profiler theo timeline |
| Resume xong spawn 2 player | Singleton/static state/event subscription | Lifecycle và scene reload |
| WebGL lỗi asset | MIME/CORS/compression/cache | Browser network console/hosting |
| Release lỗi nhưng Dev chạy | IL2CPP, stripping, defines, timing | So build configs + tối thiểu repro |
| Mất mạng thì loading vô hạn | Timeout/retry/cancel policy | Service state machine và UX |
| Crash/ANR không có Unity log | Native/OS termination | Platform crash diagnostics/symbols |

### Mẫu bug report gọn và đầy đủ

```text
Title: [Android Release QA] Resume from background duplicates music
Build ID: qa-release-... / source revision ...
Device: model + OS + graphics API / performance tier
Network: offline / Wi-Fi / cellular
Install state: clean install / update from version ...
Save state: fresh QA profile / migrated QA save copy
Steps:
  1. Launch and wait for menu interactive.
  2. Start game and trigger background music.
  3. Background for 30 seconds; resume.
Observed: Two music tracks play at once.
Expected: One track according to audio lifecycle policy.
Frequency: 4/5 reproductions.
Evidence: video + sanitized logs + profiler markers.
Privacy: No token, account credential or real user save attached.
```

Khi phát hiện lỗi, nhóm nên lưu **artifact và save QA repro** an toàn, sửa đúng tầng rồi chạy lại các ca liên quan. Không coi cảnh báo đã biến mất trong Editor là đủ; cần kiểm tra lại **trên Player Release**.

## 21. Bài tập thực hành và đáp án tự đối chiếu

### Bối cảnh GAME_UNITY

Một đội phát hành game co-op nhỏ trong Unity với các scene `00_Bootstrap`, `10_MainMenu`, `20_Gameplay` và `30_Result`. Hệ thống dùng Addressables cho một số asset, save local với `schemaVersion` và có cài đặt âm lượng. Nhóm chuẩn bị bản **Release QA** cho Windows x64 và Android ARM64, sau đó dự định xuất bản chính thức.

Dữ kiện thực hành:

- Có **200 lượt cold launch**, 188 lần vào menu có thể tương tác, 12 lần fail/timeout.
- Có **20 thời gian khởi động** đã sắp thứ tự: 1.1, 1.2, 1.3, 1.4, 1.5, 1.5, 1.6, 1.6, 1.7, 1.7, 1.8, 1.8, 1.9, 2.0, 2.1, 2.2, 2.3, 2.5, 4.8, 6.0 giây.
- Có **5 save slots**, mỗi slot 256 KiB; đội dự định giữ một backup cho mỗi slot.
- Save bản cũ có `schemaVersion=1` với `level` và `gold`; bản mới dùng `schemaVersion=2` với `checkpointLevel`, `coins`, `difficulty`.
- Asset Gameplay được load từ Addressables; một thiết bị QA được cho offline ngay sau khi cài.
- Trong một vòng chơi, người chơi có thể thắng, thua, replay hoặc quay Menu. Sau năm lần Replay, đã từng thấy nhạc nền đôi lúc phát hai bản.
- Nhóm có một máy Windows, một Android QA và **chưa có thiết bị iOS/WebGL hosting**.

### Nhiệm vụ

1. Lập một **release smoke sequence** từ install đến restart và Continue.
2. Phân biệt các test **first-run, cold start, warm resume và update với save cũ**.
3. Giải thích vì sao build pipeline `Succeeded` không chứng minh Menu/Gameplay vận hành.
4. Thêm `ReleaseBootProbe` vào Bootstrap QA, gán các tài nguyên tối thiểu và thử thiếu một scene.
5. Thử `ReleaseSaveRoundTripProbe`, chứng minh không sửa save slot thật.
6. Thiết kế thêm bài test **save game thật qua restart** với QA account/profile riêng.
7. Vạch đường migrate save v1 → v2 và xử lý file hỏng trong bản copy QA.
8. Lập kịch bản Addressables **offline sau fresh install**; nên mong đợi điều gì nếu asset chỉ nằm trên remote server?
9. Kiểm thử năm lượt replay và kiểm tra event subscriptions/audio managers.
10. Tính tỷ lệ cold launch success và failure từ 200 lượt.
11. Với phương pháp nearest-rank, tính **p95** của 20 mẫu khởi động.
12. Tính **median** của bộ dữ liệu đã cho.
13. Tính dung lượng save cho 5 slot, và tổng nếu giữ thêm một backup cùng kích thước cho mỗi slot.
14. Cho biết ca nào trong **RB-01–RB-26** phải ghi BLOCKED/NOT RUN do chưa có môi trường.
15. Viết bug report cho lỗi phát nhạc trùng khi resume, không đưa PII hoặc credentials vào log.
16. Chọn các điều kiện blocker khiến nhóm **không được phát hành** dù phần lớn test pass.

### Đáp án tự đối chiếu

**A. Tỷ lệ cold launch success/failure**

\[
Success=\frac{188}{200}\times100\%=94\%
\]

\[
Failure=\frac{12}{200}\times100\%=6\%
\]

Đó là tỷ lệ **lượt khởi chạy quan sát được**, không phải tỷ lệ user bị crash hoặc chứng nhận sẵn sàng phát hành.

**B. p95 với 20 mẫu nearest-rank**

\[
\lceil0{,}95\times20\rceil=19
\]

Giá trị thứ 19 trong danh sách đã sắp là **4,8 giây**. Lần chậm nhất là **6,0 giây**.

**C. Median**

Với 20 mẫu, lấy giá trị thứ 10 và 11:

\[
Median=(1{,}7+1{,}8)/2=1{,}75\text{ giây}
\]

**D. Save storage**

\[
5\times256=1\,280\text{ KiB}=1{,}25\text{ MiB}
\]

Một bản backup cho mỗi slot:

\[
1{,}25\times2=2{,}5\text{ MiB}
\]

Chưa tính metadata, temporary files và cloud versions.

**E. Addressables offline sau clean install**

Nếu asset **chỉ tồn tại remote và chưa cache**, offline không thể tải được. Game cần fallback/UX hoặc đóng gói nội dung tối thiểu local; không được đánh dấu PASS chỉ vì asset từng chạy khi Editor online.

**F. Save v1 → v2**

Đọc schema v1 qua decoder phù hợp, map `level → checkpointLevel`, `gold → coins`, cấp default hợp lý cho `difficulty`, validate và commit vào **bản copy QA**; test rollback/recovery nếu ghi bị ngắt. Không chạy migration trực tiếp lên save người chơi thật trong phòng lab.

**G. Replay gây hai bản nhạc**

Nghi ngờ tạo hai persistent audio managers hoặc đăng ký callback trùng sau scene reload. Kiểm tra `DontDestroyOnLoad`, singleton ownership và `OnEnable`/`OnDisable` subscriptions. Chạy lại trên Player để xác minh không còn hiện tượng sau năm vòng.

**H. Các ca chưa thể PASS**

Nếu chưa có iOS device hoặc WebGL hosting thì mọi test nhắm tới chúng phải là **BLOCKED/NOT RUN**. Nếu chưa có dữ liệu save cũ hoặc chưa mô phỏng kill process, **RB-19/RB-21** cũng chưa thể PASS. Một test cần backend/remote catalog chỉ PASS khi thực sự có môi trường đó.

**I. Một tiêu chí chặn phát hành**

Ứng dụng cold start thất bại thường xuyên, save bị mất/hỏng, không vào được vòng chơi, asset bắt buộc thiếu, dữ liệu nhạy cảm bị lộ hoặc crash/blocker nghiêm trọng là các tình huống phải dừng release và điều tra. Không dùng “94% launch success” một mình để đánh đổi mất save của 6% người chơi.

## 22. Ghi nhớ

- **Build thành công ≠ Release chạy đúng.** Acceptance cần thử Player trên thiết bị và đúng đường cài.
- **Khởi động** có nhiều trường hợp: first run, cold, warm/resume, offline và sau update.
- **Đừng đo startup từ một mốc `Start()` rồi gọi đó là toàn bộ thời gian mở app**; cần mốc OS/device cho end-to-end.
- **Assets phải vừa được đóng gói vừa hoạt động**: prefab, shader, font, audio, Addressables và plugins đều cần kiểm tra đúng đường runtime.
- **Addressables Player build và catalog/content revision phải tương thích**, kể cả offline/cache/error states.
- **Save round-trip, durable restart, migration và corruption recovery là các bài test khác nhau**.
- **Không đụng save người dùng trong QA**: dùng sandbox/test account, tệp tạm độc lập và bản backup có kiểm soát.
- **Vòng chơi cần đi đến kết quả**, replay, return-to-menu, pause/resume và lặp lại để phát hiện leak/static state/pool.
- **Release khác Dev** về IL2CPP/stripping/defines/graphics/timing; phải test release-like và bản cuối.
- **Báo số liệu với mẫu số và phạm vi rõ**: tỷ lệ launch, p95 startup, save size và các blocker.
- **Không tự đánh PASS ca chưa chạy**. Ghi artifact/build ID, thiết bị, reproduction steps và bằng chứng.
- **Nếu sửa bất kỳ asset/config/code sau QA, phải tạo bản build mới và kiểm lại** các đường chơi bị ảnh hưởng trước khi phát hành.

Câu hỏi quyết định khi chốt một bản release **GAME_UNITY** là: **“Người chơi có thể mở đúng phiên bản, tải đầy đủ nội dung, chơi trọn một vòng, lưu và khôi phục tiến trình an toàn, rồi lặp lại trên thiết bị đích mà không gặp lỗi nghiêm trọng không?”** Chỉ khi có bằng chứng cho từng mắt xích — cùng một artifact, cùng điều kiện kiểm thử đã ghi — nhóm mới có cơ sở chấp nhận bản dựng để phát hành.
