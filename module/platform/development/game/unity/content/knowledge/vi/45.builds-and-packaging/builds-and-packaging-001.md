# Cấu hình scene, target platform và thiết lập bản dựng trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, quá trình làm game bằng Unity không kết thúc khi scene chạy đúng trong Play Mode. Sản phẩm còn phải được đóng gói thành **Player build** dành cho Windows, macOS, Linux, Android, iOS, WebGL hoặc một nền tảng mục tiêu được hỗ trợ. Khi build, Unity cần biết **scene nào được đưa vào**, **chạy trên nền tảng nào**, **kiến trúc và backend nào được chọn**, **những cài đặt Player/Graphics/Quality nào áp dụng**, và **đầu ra cần kiểm chứng ra sao**.

Một lỗi tưởng nhỏ có thể khiến game phát hành mở vào scene thử nghiệm, thiếu level, không tải được prefab, bị từ chối cài đặt trên điện thoại hoặc chỉ lỗi trên bản IL2CPP dù Editor chạy bình thường. Bài thuộc chương **Build và đóng gói**, có đề bài trực tiếp: **“Cấu hình scene, target platform và thiết lập bản dựng”**.

Sau bài, bạn có thể:

1. Phân biệt **Unity Editor Play Mode**, **Development Build** và **Release/production build**.
2. Thiết lập **danh sách scene**, thứ tự khởi động và quy tắc tham chiếu scene khi tải đồng bộ/bất đồng bộ.
3. Phân biệt **Build Profiles** ở các phiên bản Unity mới và **Build Settings** truyền thống, kể cả khả năng một profile có danh sách scene riêng.
4. Chọn đúng **Build Target**, build support modules, kiến trúc CPU, scripting backend, graphics API và các Player Settings cần thiết.
5. Hiểu ranh giới giữa **scene đóng gói trực tiếp**, **Addressables/AssetBundles** và tài nguyên chỉ có trong Editor.
6. Thiết lập Development Build cho QA, chọn logging/profiler/debugging phù hợp, không vô tình đưa cấu hình QA lên production.
7. Viết một **Editor build script C#** kiểm tra đường dẫn scene, target đang hoạt động, tạo build và đọc kết quả `BuildReport`.
8. Gắn một **runtime diagnostic** để phát hiện scene khởi động, platform, graphics API và build mode trên Player thật.
9. Chuẩn bị checklist build desktop/mobile/WebGL và những yêu cầu phát hành không nên hardcode.
10. Kiểm thử một build có khả năng tái lập, ghi evidence và xử lý lỗi trước khi chuyển sang bước phân phối.

**Giới hạn:** giao diện menu và các Build APIs thay đổi theo phiên bản Unity. Bài dùng các API Editor phổ biến để minh họa một **Windows development build có danh sách scene tường minh**, không khẳng định sample chạy nguyên vẹn trên mọi Unity version, hệ điều hành host hoặc target platform. Kiểm thử runtime, signing và store submission cần làm ở bước triển khai thực tế.

## 1. Build là gì và vì sao Editor chạy được chưa đủ?

Trong Editor, Unity có thể dùng trực tiếp nhiều dữ liệu và tiện ích phát triển: AssetDatabase, Scene view, các script trong thư mục Editor, runtime của Editor và hệ thống import assets. **Player build** lại là một gói đầu ra có code, dữ liệu đã xử lý và những tài nguyên được xác định theo cấu hình build.

```text
DỰ ÁN UNITY
  Assets / Packages / Project Settings
           │
           ▼
  Chọn Build Profile hoặc Build Settings
  - Scenes và thứ tự
  - Target + Architecture
  - Player, Graphics, Quality
  - Scripting Backend, Defines
  - Development/Release options
           │
           ▼
  Unity Build Pipeline
  - Import/compile/strip/package
  - Copy tài nguyên cần thiết
  - Tạo Player hoặc project platform
           │
           ▼
  OUTPUT CHO THIẾT BỊ
  Desktop executable + data
  Android APK/AAB
  iOS Xcode project/app pipeline
  WebGL site files
           │
           ▼
  CÀI ĐẶT, CHẠY, ĐO, XÁC NHẬN
```

### Ba môi trường không đồng nhất

| Môi trường | Dùng để làm gì? | Giới hạn |
| --- | --- | --- |
| **Editor Play Mode** | Tạo gameplay, chỉnh prefab, debug nhanh | Không chứng minh đóng gói scene/asset, IL2CPP hay platform runtime |
| **Development Build** | Điều tra log/profiler/debug trên Player mục tiêu | Có thể có overhead và hành vi khác Release |
| **Release Build** | Kiểm thử cấu hình gần phát hành: tối ưu, stripping, permission, packaging | Khó debug hơn; vẫn phải kiểm tra đầy đủ trên thiết bị |

**Không lấy kết quả Play Mode làm chứng cứ build thành công.** Mã `#if UNITY_EDITOR`, đường dẫn dữ liệu, reflection, shader variants, device permissions và plugin native có thể khác hoàn toàn khi xuất Player.

## 2. Build Profiles và Build Settings: chọn đúng cửa sổ của phiên bản

Ở các workflow **Unity 6**, **Build Profiles** là hướng quản lý các cấu hình build; những phiên bản Unity trước đó thường dùng cửa sổ **Build Settings**. Các phiên bản hoặc package cụ thể có thể khác vị trí menu, khả năng profile override và API. Điều quan trọng là **một build phải có nguồn cấu hình xác định**, không chỉ nhớ mình từng bật một checkbox ở đâu đó.

| Chủ đề | Build Settings truyền thống | Build Profiles / workflow mới |
| --- | --- | --- |
| Chọn platform | Chọn target và Switch Platform | Chọn profile/target, chuyển platform theo workflow |
| Chọn scene | Danh sách Scenes In Build | Có thể dùng shared scene list hoặc scene list riêng của profile, tùy phiên bản |
| Build options | Tùy chọn ở cửa sổ/Player Settings | Một số thiết lập gắn với profile hoặc được kế thừa |
| Dùng nhiều cấu hình | Chỉnh thủ công, tạo Editor scripts | Profile phát triển/QA/phát hành rõ ràng |
| Thay đổi theo platform | Player Settings và target overrides | Profile/target-specific settings |
| Tái lập CI | Script + command line args | Script/profile API và build automation được version hỗ trợ |

### Điểm quan trọng: scene list nào thực sự được dùng?

Trong các phiên bản hỗ trợ **scene list override theo Build Profile**, việc nhìn `EditorBuildSettings.scenes` không nhất thiết cho biết toàn bộ **scene list có hiệu lực** của một profile đang chọn. Nếu dùng automation:

- Hoặc **lấy chính xác danh sách scene từ API của Build Profile** theo phiên bản.
- Hoặc **truyền danh sách tường minh vào `BuildPlayerOptions.scenes`** như ví dụ ở mục 11.
- Hoặc dùng **quy trình build profile chính thức** và kiểm tra scene list của profile trước khi build.

**Không để profile QA kế thừa ngầm một scene test** rồi phát hành. Cũng không giả định một danh sách được chỉnh trong Build Settings sẽ tự cập nhật mọi custom profile đã override.

## 3. Danh sách scene: phần nào phải có trong Player?

Game giả định có bốn scene:

```text
Assets/Scenes/
  00_Bootstrap.unity
  10_MainMenu.unity
  20_Gameplay.unity
  90_DebugArena.unity
```

Đây là cấu trúc **ví dụ**. Để tạo build phát hành, giả sử ta muốn:

| Thứ tự trong build | Scene | Trạng thái | Mục đích |
| ---: | --- | --- | --- |
| 0 | `00_Bootstrap.unity` | Included/Enabled | Khởi tạo service, cấu hình và chuyển menu |
| 1 | `10_MainMenu.unity` | Included/Enabled | UI menu |
| 2 | `20_Gameplay.unity` | Included/Enabled | Gameplay |
| — | `90_DebugArena.unity` | Excluded/Disabled | Dùng trong Editor/QA riêng, không có trong bản Release |

### Vì sao index 0 quan trọng?

Trong workflow scene-list thông thường, **scene được đưa vào đầu tiên** là scene khởi động của Player, trừ khi kiến trúc/target có cơ chế đặc biệt do bạn thiết kế. Nếu vô tình đặt `90_DebugArena` ở index 0, game có thể mở vào màn test ngay sau khi cài.

Một scene không được đưa vào danh sách build scene **không thể được tải theo cơ chế build scene thông thường** chỉ bằng việc nó tồn tại dưới `Assets`. Ngoại lệ là scene được cung cấp qua **AssetBundle/Addressables hoặc cơ chế phân phối hợp lệ khác**; đó là đường đóng gói riêng cần build và quản lý catalog/dependencies.

### Đừng dựa vào index scene dễ thay đổi

Ví dụ sau hoạt động **chỉ khi index 2 vẫn là gameplay**:

```csharp
// Cách dễ gãy khi ai đó chèn một scene phía trước.
SceneManager.LoadSceneAsync(2);
```

Cách dễ hiểu hơn là dùng identifier được quản lý tập trung:

```csharp
using UnityEngine.SceneManagement;

public static class GameScenes
{
    // Phải có scene tương ứng trong build scene list.
    public const string MainMenu = "10_MainMenu";
    public const string Gameplay = "20_Gameplay";

    public static void LoadGameplay()
    {
        SceneManager.LoadSceneAsync(Gameplay);
    }
}
```

Nếu có **nhiều scene trùng tên**, Unity có thể chọn nhầm scene. Cần dùng tên độc nhất hoặc phương thức tham chiếu scene theo path/scene reference phù hợp phiên bản và kiến trúc. Với Addressables, hãy dùng **Addressables scene key/reference** và hệ load đúng pipeline, không nhầm với `SceneManager.LoadSceneAsync` theo scene list.

### Lưu các scene đang mở trước khi build

Trong Editor, một scene có thay đổi chưa được lưu có thể làm build không phản ánh gameplay bạn vừa chỉnh. Nên:

1. Lưu scene và prefab thay đổi.
2. Kiểm tra target scene nằm trong danh sách được đưa vào.
3. Kiểm tra prefab/assets được tham chiếu hợp lệ.
4. Không phụ thuộc vào object chỉ xuất hiện trong Play Mode.
5. Tạo build và kiểm tra Player boot thực tế.

## 4. Bootstrap scene: một điểm khởi đầu đáng tin cậy

Một **Bootstrap scene** nhỏ làm giảm sự phụ thuộc vào thứ tự load ngẫu nhiên:

```text
BOOTSTRAP (scene 0)
    │
    ├── Load settings / saved data phù hợp
    ├── Configure services theo platform/env
    ├── Initialize Input, Audio, UI managers
    ├── Verify required assets/config
    └── Load MAIN MENU
              │
              ├── New Game → GAMEPLAY
              └── Continue → GAMEPLAY + save data
```

### Tránh các lỗi vòng đời phổ biến

- Một service singleton được tạo trong `Bootstrap` và tiếp tục được tạo lần nữa khi `Gameplay` load.
- Scene trong bản build không chứa `EventSystem` hoặc camera mà UI yêu cầu.
- Manager được đánh dấu `DontDestroyOnLoad` nhưng không có cơ chế chống duplicate.
- Scene khác gọi service trong `Awake` trước khi service đã sẵn sàng.
- Dùng `StartCoroutine(LoadNextScene())` nhưng không xử lý lỗi và trạng thái loading.
- Trạng thái saved game chỉ được kiểm tra trong Editor test scene, không chạy qua Bootstrap.

### Một ví dụ Bootstrap nhỏ

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SimpleBootstrap : MonoBehaviour
{
    private IEnumerator Start()
    {
        // Chỉ làm ví dụ: tích hợp service initialization
        // thực tế phải có await/error/timeout policy riêng.
        yield return null;

        AsyncOperation operation =
            SceneManager.LoadSceneAsync(
                GameScenes.MainMenu,
                LoadSceneMode.Single);

        if (operation == null)
        {
            Debug.LogError(
                "Main Menu is missing from build scenes.");
            yield break;
        }

        while (!operation.isDone)
            yield return null;
    }
}
```

**Giới hạn:** đoạn này giả định `10_MainMenu` đã có trong build scene list với tên độc nhất. Nó không xây loading screen, error recovery, cloud service initialization hoặc Addressables scene workflow. Mục đích là cho thấy **scene đầu tiên phải xác định đường đi đáng tin**.

## 5. Target platform và module hỗ trợ

**Build target** là nền tảng mà Player sẽ chạy, không phải hệ điều hành của máy hiện đang mở Unity Editor. Một máy phát triển Windows có thể build nhiều target, nhưng **mỗi target cần module hỗ trợ/công cụ và có giới hạn host OS riêng**.

| Target thường gặp | Đầu ra điển hình | Điểm phải chuẩn bị |
| --- | --- | --- |
| **Windows x64** | Executable `.exe` + dữ liệu đi kèm | Windows Build Support, architecture, graphics runtime |
| **macOS** | `.app` hoặc dạng phân phối tương ứng | Build support, architecture, signing/notarization khi phát hành |
| **Linux x64** | Executable Linux + data | Build support, plugin native đúng kiến trúc |
| **Android** | `.apk` hoặc `.aab` theo chế độ build | Android SDK/NDK/JDK, ABI, keystore/signing, permissions |
| **iOS** | Xcode project/đầu ra theo pipeline | iOS module, Xcode/macOS build/signing workflow |
| **WebGL** | Thư mục HTML/JS/Wasm/data và file server | Browser support, server MIME/compression/hosting |
| **Console/XR platforms** | Theo SDK và quyền hỗ trợ của nền tảng | Hardware, SDK, certification và quyền truy cập tương ứng |

**Không suy rằng mọi target có thể build/chạy từ mọi host OS.** Ví dụ, quy trình ký và biên dịch ứng dụng iOS thông thường phụ thuộc công cụ Apple và cấu hình chứng chỉ. Console còn yêu cầu quyền đối tác và SDK được cấp.

### Kiểm tra trước khi Switch Platform

1. Module build support đã cài trong Unity Hub cho Editor version đang dùng chưa?
2. SDK/NDK/JDK, Xcode hoặc toolchain bắt buộc có phù hợp không?
3. Plugin native và package Unity dùng trong project có hỗ trợ target không?
4. Graphics API và render pipeline có hỗ trợ phần cứng mục tiêu không?
5. Kiến trúc CPU/OS tối thiểu có tương thích không?
6. Có yêu cầu tài khoản developer, certificate hoặc signing chưa?
7. Đã xác định output path và cách cài/chạy bản build chưa?

### Switch Platform có thể làm gì?

Unity có thể phải **reimport/reprocess** asset hoặc tái tính shader variants, compression và platform-specific dependencies. Việc chuyển platform không chỉ đổi extension đầu ra. Đừng vội coi một lần build chậm sau khi chuyển target là chỉ số build-time chuẩn.

Để giảm sai sót, dùng project/profiles có cấu hình rõ và ghi version/build ID; khi có CI, chọn pipeline build theo từng target thay vì chỉnh tay giữa các lượt.

## 6. Player Settings: nhận diện sản phẩm và cấu hình runtime

Trong **Project Settings > Player**, tên nhóm/thuộc tính có thể thay đổi theo Unity version và build target, nhưng một số loại thiết lập gần như luôn phải được quyết định:

| Nhóm | Ví dụ thiết lập | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| **Product identity** | Company Name, Product Name, application identifier/bundle ID | Không phân biệt app, ghi đè bản cài, lỗi store |
| **Versioning** | Version, build number/version code | Không xác định được bản build, không update đúng |
| **Screen/Presentation** | Resolution, fullscreen, orientation, safe areas | UI sai tỉ lệ, nội dung bị che |
| **Scripting** | Backend Mono/IL2CPP theo support | Runtime lỗi, thư viện native không tương thích |
| **Architecture** | x64, ARM64 và các kiến trúc target hỗ trợ | Không cài/chạy được trên thiết bị |
| **API compatibility/stripping** | API level, managed stripping | Reflection/serialization bị cắt hoặc API thiếu |
| **Graphics** | Graphics API, color space, HDR/display settings | Shader/driver/render pipeline lỗi |
| **Input** | Legacy Input Manager, Input System hoặc kết hợp theo project | Controls không nhận trên Player |
| **Permissions** | Camera, microphone, file/network permissions | App bị chặn hoặc không dùng được feature |
| **Background/lifecycle** | Run In Background, sleep/resume behavior | Game pause/reconnect sai |
| **Scripting symbols** | Platform/version-specific defines | Code bị loại khỏi build ngoài ý định |

### Bundle/application identifier không chỉ là tên hiển thị

Tên game trên UI và **application identifier** là hai việc khác nhau. Ví dụ `com.company.project` dùng làm package/bundle identifier trên một số nền tảng. Identifier phải tuân thủ yêu cầu platform/store, nhất quán giữa bản update và signing policy. Đổi identifier bừa bãi có thể tạo **ứng dụng khác**, không phải bản nâng cấp của app đã phát hành.

### Version khác build number

Ví dụ:

```text
App Version:          1.4.0   (người dùng nhìn thấy)
Android versionCode:  14007   (mã build tăng theo policy store)
Build revision:       a1b2c3 (commit/source revision của nhóm)
Environment:          staging
Build flavor:         development
```

Giá trị chỉ là ví dụ. Tên trường và giới hạn kiểu dữ liệu thay đổi theo target. Đội ngũ nên có **quy tắc versioning** rõ: release version, internal build ID và code revision không bị nhập nhằng.

## 7. Scripting backend, API compatibility và managed stripping

Đây là nhóm cài đặt thường bị bỏ qua khi thử trong Editor nhưng lỗi trên Player.

### Mono và IL2CPP không phải tên nền tảng

- **Mono backend**: ở một số target/version được hỗ trợ, chạy managed code theo cơ chế Mono.
- **IL2CPP**: dịch managed IL qua mã C++ và toolchain native phù hợp, là lựa chọn/yêu cầu trên nhiều target phát hành.
- Một số target chỉ hỗ trợ hoặc yêu cầu một backend nhất định.

**Không tự đặt “IL2CPP luôn tốt hơn Mono”** cho mọi workflow. Cần đối chiếu backend support, thời gian build, khả năng debug, hiệu năng và nền tảng cụ thể.

### Reflection và code stripping

Nếu game dùng:

- Serialization hoặc reflection dựa vào tên type/member.
- Dependency injection containers.
- Plugins gọi type qua string.
- Json serializers tạo object theo reflection.
- Generic methods chỉ được tham chiếu động.

thì **managed code stripping** có thể xóa những phần code mà build pipeline tưởng không được sử dụng. Một giải pháp phù hợp là thiết kế references tường minh, dùng `[UnityEngine.Scripting.Preserve]` hoặc cấu hình `link.xml` theo tài liệu, rồi test Release IL2CPP.

**Không sửa lỗi stripping bằng cách tắt hết stripping mà không điều tra.** Nó có thể tăng kích thước và che dependencies thiếu. Nếu cần preserve, chỉ giữ type/member thực sự được sử dụng, kiểm chứng với test automation.

### Script defines và code theo platform

```csharp
#if UNITY_ANDROID && !UNITY_EDITOR
    // Logic chỉ dành cho Android Player.
#elif UNITY_IOS && !UNITY_EDITOR
    // Logic chỉ dành cho iOS Player.
#else
    // Nhánh phù hợp với các môi trường còn lại.
#endif
```

Compile-time symbols loại code khỏi build ngay từ bước biên dịch; nếu define sai, class có thể không tồn tại trong Player. **Đừng dùng compiler symbols như cơ chế bảo vệ bí mật**: nếu credentials nằm trong project hoặc được build vào client theo một nhánh target, vẫn có nguy cơ bị lộ.

## 8. Graphics, render pipeline và Quality theo target

Một scene với material và shader hoạt động trong Editor có thể render khác trên Android, iOS hoặc WebGL do GPU, graphics API, shader variants và texture formats.

### Các quyết định cần ghi rõ

| Mục | Điều nên kiểm chứng |
| --- | --- |
| **Render pipeline** | Built-in/URP/HDRP và support cho target |
| **Graphics API** | D3D, Vulkan, Metal, OpenGLES, WebGL tương ứng đúng môi trường |
| **Color space** | Gamma/Linear theo yêu cầu target và material |
| **Texture import** | Compression format và max size theo platform |
| **Quality levels** | Shadows, resolution/render scale, AA, LOD |
| **Shader variants** | Variants có được build/stripping phù hợp không |
| **Frame rate/VSync** | Cấu hình runtime và target refresh modes |
| **HDR/postprocessing** | Đúng khả năng thiết bị, không làm crash hay giật |
| **Lighting data** | Baked lightmaps/probes và scene references được đóng gói |

### Quality override không nên dựa vào máy người xây build

Một chiến lược ổn định hơn:

1. Định nghĩa Quality/URP settings cho từng nhóm target.
2. Build cùng target với profile/test settings được ghi nhận.
3. Khi chạy, chọn quality tier theo chính sách game/device.
4. Đo CPU/GPU frame time trên thiết bị thật.
5. Xác nhận shader/material/VFX đúng khi hạ cấu hình.
6. Không dùng chất lượng cao nhất trên Editor làm chuẩn mặc định cho điện thoại.

**Build thành công không chứng minh render đúng**. Có thể bị pink materials, missing shader variants, khác transparency, shadow artifacts hoặc GPU over-budget dù không có compile error.

## 9. Assets, Addressables và tài nguyên không nằm trong scene

Không phải toàn bộ thư mục `Assets` đều được đóng gói vào Player theo cùng cách. Unity có các cơ chế đóng gói, tham chiếu và tải assets khác nhau.

### Đường đi cơ bản của một asset

```text
Scene được đưa vào build
    │
    ├── Serialized references tới prefab/material/texture
    │      └── Dependencies được Unity đóng gói theo pipeline phù hợp
    │
    ├── Resources.Load("...") nếu asset nằm trong Resources
    │
    ├── Addressables.LoadAssetAsync / LoadSceneAsync
    │      └── Phụ thuộc content build/catalog/bundles đúng workflow
    │
    └── External/cloud content theo thiết kế riêng
```

| Nguồn | Khi nào phù hợp? | Rủi ro |
| --- | --- | --- |
| **Scene references** | Các assets gắn trực tiếp với scene/prefab | Đưa nhiều assets không cần vào build nếu scene quá lớn |
| **Resources folder** | Trường hợp nhỏ, cần load theo path, sử dụng có kiểm soát | Dễ đóng gói quá nhiều và quản lý lifetime khó |
| **Addressables** | Quản lý dependencies, load/unload, content delivery | Phải build content/catalog và kiểm tra distribution |
| **StreamingAssets** | Dữ liệu nguyên trạng cần đọc theo platform policy | Đường truy cập/khả năng ghi khác trên Android/WebGL |
| **PersistentDataPath** | Save/thiết lập runtime ghi ra đĩa | Không phải nơi tự động đưa asset source vào Player |

### Hai lỗi điển hình

**Lỗi A:** Editor tìm asset bằng `AssetDatabase.LoadAssetAtPath` trong gameplay script. `AssetDatabase` thuộc **UnityEditor**, không có trong Player runtime. Cần dùng serialized references, Addressables hoặc cơ chế runtime thích hợp.

**Lỗi B:** Scene Gameplay được tải bằng Addressables nhưng build chỉ làm **Player Build** và quên build/deploy **Addressables content**. Editor có thể chạy bằng chế độ mô phỏng asset database, còn Player không tìm thấy catalog/bundle. Quy trình phát hành phải coi Player build và content build là **những sản phẩm có version/dependency liên kết**.

### Cẩn trọng với kích thước build

Kích thước build có thể tăng bởi:

- Assets không cần bị reference từ scene.
- Texture/audio không nén phù hợp target.
- Resources quá lớn.
- Shader variants.
- Plugin native dư cho một platform.
- Trùng dependencies giữa bundles/build configurations.
- Debug symbols/development artifacts.

Đừng xóa assets theo cảm tính. Dùng **Build Report, Editor log, Memory Profiler/Asset audit** và kiểm tra runtime trước khi quyết định loại/chia bundle.

## 10. Development Build và Release Build cần tách nhau

### Development Build

Có ích để:

- Ghi log chẩn đoán.
- Gắn Profiler và xem CPU/GPU/memory tùy target.
- Cho phép script debugging nếu option/platform hỗ trợ.
- Điều tra crash trên thiết bị đích.
- Xác minh hiện tượng chỉ xảy ra ở Player.

Nhưng Development Build thường không đại diện hoàn toàn cho performance, stripping/optimization và distribution requirements của bản phát hành.

### Release/production Build

- Không bật tùy chọn profiling/debugging ngoài ý định.
- Dùng backend, stripping, graphics và signing theo cấu hình phát hành.
- Kiểm tra xác thực dịch vụ production/staging phù hợp, không nhầm credentials.
- Xác minh privacy/analytics, permissions và logging.
- Test tải scene, asset bundles/Addressables, save migration.
- Kiểm tra bản update từ version cũ nếu có.
- Thu build provenance/hash để phân biệt bản build.

**Không đưa Development Build lên store chỉ vì nó chạy tốt.** Một số debug flags hoặc provisioning settings không phù hợp với bản distribution.

### Ma trận dự kiến

| Thuộc tính | Dev/QA | Release |
| --- | --- | --- |
| Mục tiêu | Repro và đo lỗi | Người dùng cuối |
| Development Build | Thường bật | Thường tắt |
| Script debugging | Khi cần, trên target hỗ trợ | Tắt nếu không có lý do đặc biệt |
| Profiler autoconnect | Khi cần | Tắt |
| Logging | Có kiểm soát, dữ liệu QA | Tối thiểu hóa, không lộ secrets |
| Scripting backend | Có thể phục vụ debugging nhưng cần test giống release | Theo yêu cầu platform/store |
| Managed stripping | Đo và test ở cấu hình tương đương release | Theo cấu hình phát hành |
| Environment | Staging/QA | Production theo release policy |
| Signing | Development/distribution đúng mục đích | Release signing và credentials được kiểm soát |
| Evidence | Stack, logs, profiler, build ID | Smoke test, install/update, telemetry được phép |

## 11. C# Editor script: kiểm tra scene và build Windows Development

Ví dụ này chọn **Windows x64 development build** vì dễ minh họa đầu ra `.exe`. Script phải nằm trong thư mục **Editor** hoặc Editor-only assembly để không được biên dịch vào Player.

Trong project minh họa, tạo thư mục `Assets/Editor` và file `BuildLessonWindows.cs` với mã:

```csharp
#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class BuildLessonWindows
{
    // Các path phải tương ứng với scene có thật trong dự án.
    // Danh sách này là nguồn duy nhất cho demo build.
    private static readonly string[] BuildScenes =
    {
        "Assets/Scenes/00_Bootstrap.unity",
        "Assets/Scenes/10_MainMenu.unity",
        "Assets/Scenes/20_Gameplay.unity"
    };

    [MenuItem("Tools/Build Lesson/Windows x64 Development")]
    public static void BuildWindowsDevelopment()
    {
        const BuildTarget target =
            BuildTarget.StandaloneWindows64;

        if (EditorUserBuildSettings.activeBuildTarget != target)
        {
            throw new InvalidOperationException(
                "Please switch active build target to " +
                "Windows x64 and install its Build Support.");
        }

        ValidateScenes();

        string projectRoot = Path.GetFullPath(
            Path.Combine(Application.dataPath, ".."));

        string outputDirectory = Path.Combine(
            projectRoot, "Builds", "WindowsDev");

        Directory.CreateDirectory(outputDirectory);

        string executablePath = Path.Combine(
            outputDirectory, "GameUnityLesson.exe");

        var options = new BuildPlayerOptions
        {
            scenes = BuildScenes,
            locationPathName = executablePath,
            target = target,
            options =
                BuildOptions.Development |
                BuildOptions.AllowDebugging
        };

        Debug.Log(
            "[BUILD-QA] Building explicit scenes for " +
            target + ", scene count=" + BuildScenes.Length);

        BuildReport report =
            BuildPipeline.BuildPlayer(options);

        if (report == null)
            throw new InvalidOperationException(
                "BuildPipeline did not return a BuildReport.");

        var summary = report.summary;

        Debug.Log(
            "[BUILD-QA] Result=" + summary.result +
            " SizeBytes=" + summary.totalSize +
            " Errors=" + summary.totalErrors +
            " Warnings=" + summary.totalWarnings);

        if (summary.result != BuildResult.Succeeded)
        {
            throw new InvalidOperationException(
                "Unity Player build failed. " +
                "Inspect the BuildReport and Editor log.");
        }
    }

    private static void ValidateScenes()
    {
        if (BuildScenes.Length == 0)
            throw new InvalidOperationException(
                "No scenes configured.");

        for (int index = 0; index < BuildScenes.Length; index++)
        {
            string path = BuildScenes[index];

            if (string.IsNullOrWhiteSpace(path) ||
                !path.StartsWith(
                    "Assets/", StringComparison.Ordinal) ||
                !path.EndsWith(
                    ".unity", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    "Invalid scene path at index " + index);
            }

            SceneAsset scene =
                AssetDatabase.LoadAssetAtPath<SceneAsset>(path);

            if (scene == null)
                throw new InvalidOperationException(
                    "Scene is missing: " + path);

            for (int previous = 0;
                previous < index; previous++)
            {
                if (string.Equals(
                    BuildScenes[previous], path,
                    StringComparison.OrdinalIgnoreCase))
                {
                    throw new InvalidOperationException(
                        "Duplicate scene path: " + path);
                }
            }
        }

        if (!BuildScenes[0].EndsWith(
            "/00_Bootstrap.unity",
            StringComparison.Ordinal))
        {
            throw new InvalidOperationException(
                "Bootstrap must be first in the lesson build.");
        }
    }
}
#endif
```

### Mã này chứng minh điều gì?

1. **Target được khai báo tường minh:** `BuildTarget.StandaloneWindows64`.
2. **Không build nhầm target đang active:** script yêu cầu người dùng Switch Platform trước khi chạy.
3. **Scene list xác định và có thứ tự:** ba scene được truyền trực tiếp vào `BuildPlayerOptions.scenes`.
4. **Scene debug không có trong output:** `90_DebugArena` không được đưa vào mảng.
5. **Preflight kiểm tra asset scene:** không có scene path thiếu/nhầm phần mở rộng hoặc trùng path.
6. **Output nằm dưới `Builds/WindowsDev`:** không ghi Player vào thư mục `Assets`.
7. **Đọc `BuildReport` và thất bại rõ ràng:** nếu build fail thì ném exception để automation/CI có thể phát hiện và điều tra.

### Giới hạn của sample

- Đây là **một bài thực hành trên project có đúng các scene đó**; phải thay path theo project của bạn trước khi chạy.
- Script Editor API không được dùng ở runtime Player. Tạo file trong **Editor assembly**.
- Nó **không tự cài Build Support**, không tự chuyển platform và không tự quyết định target host OS có khả năng xuất build.
- `BuildPlayerOptions.scenes` truyền một **danh sách scene riêng của script**, không nhất thiết là scene list đang được Build Profile UI quản lý. Đây là chủ đích để bảo đảm tính tường minh.
- Script không kiểm tra trạng thái scene **chưa lưu**, prefab reference bị thiếu, signing, plugin native hoặc năng lực chạy trên phần cứng.
- Script không tự chạy smoke test output, không tạo installer, không ký mã và không phát hành.
- Một build thành công với `BuildResult.Succeeded` chưa chứng minh chất lượng, hiệu năng hoặc đúng gameplay.
- Khi CI cần tái lập, còn phải khóa Unity Editor/packages và cấu hình môi trường; output path/temporary files nên được quản lý bởi pipeline.

**Điểm cần nắm:** nếu sử dụng **Build Profiles và scene override**, hãy dùng **profile-aware APIs** của phiên bản đang dùng hoặc một danh sách scene explicit như ở đây. Không trộn ngầm hai nguồn scene list.

## 12. C# runtime: xác nhận Player thật đang chạy bản nào

Một số lỗi chỉ rõ ràng sau khi cài/chạy Player build. Thêm một component diagnostic **chỉ hoạt động khi development hoặc Editor**, tránh log thông tin riêng tư hay secrets.

Tạo file `PlayerBuildProbe.cs` trong thư mục runtime bình thường:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class PlayerBuildProbe : MonoBehaviour
{
    private void Start()
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Scene active = SceneManager.GetActiveScene();

        Debug.Log(
            "[BUILD-QA] AppVersion=" + Application.version +
            " Unity=" + Application.unityVersion +
            " Platform=" + Application.platform +
            " Development=" + Debug.isDebugBuild +
            " Scene=" + active.name +
            " SceneBuildIndex=" + active.buildIndex +
            " GraphicsAPI=" + SystemInfo.graphicsDeviceType,
            this);

        // Không log access tokens, credentials,
        // device serials hoặc player identifiers.
#endif
    }
}
```

### Cách dùng

1. Gắn component vào một GameObject trong **Bootstrap scene**.
2. Tạo **Development Build** theo mục 11.
3. Chạy Player, xem Player log hoặc Console/Profiler nếu target cho phép.
4. Xác nhận **scene đầu tiên là Bootstrap**, platform và graphics API đúng kỳ vọng.
5. Gọi menu/gameplay và kiểm tra các scene tải được.
6. Nếu cần so build CI, thêm một **build revision ID không nhạy cảm** vào tài nguyên cấu hình build được quản lý riêng; không hardcode token backend.
7. Trên Release, code log trong compile guards sẽ không chạy theo mặc định.

### Không suy từ BuildIndex một mình

`Scene.buildIndex` có thể có giá trị đặc biệt cho scene không thuộc build scene list, ví dụ scene được tải theo một đường nội dung khác. Vì vậy, hãy **ghi rõ nguồn scene** (built-in scene hay Addressables) thay vì kết luận mọi scene có `buildIndex < 0` là lỗi.

## 13. Command-line build và CI: build có thể tái lập

Khi dự án phát triển lớn, nhấn Build thủ công dễ tạo khác biệt giữa thành viên hoặc giữa máy QA và máy release. Unity Editor có chế độ **batchmode/executeMethod** để chạy build method trong pipeline tự động; cú pháp và behavior cụ thể phụ thuộc Unity version và shell/OS.

Ví dụ lệnh mang tính minh họa:

```bash
Unity \
  -batchmode \
  -nographics \
  -quit \
  -projectPath "/path/to/MyUnityGame" \
  -executeMethod BuildLessonWindows.BuildWindowsDevelopment \
  -logFile "/path/to/BuildLogs/windows-dev.log"
```

Lệnh này giả định có Unity Editor executable phù hợp trên máy chạy CI, project có script theo mục 11 và **active build target đã được cấu hình đúng**. Ký hiệu `Unity` là placeholder executable, không phải lệnh phổ quát có sẵn trong mọi shell. Không chạy trên máy không có license/toolchain hoặc target support phù hợp.

### Vì sao chỉ exit code chưa đủ?

- Build script có thể catch exception rồi không báo fail, khiến CI tưởng thành công.
- Một Player file tồn tại từ lần build cũ có thể bị tưởng là output mới.
- BuildPipeline có thể trả kết quả Failed/Canceled, phải đọc `BuildReport.summary.result`.
- Cần xác minh output file có thời gian/hash phù hợp build hiện tại.
- Release phải qua ít nhất một **smoke test** và kiểm tra manifest/config.

### Pipeline CI tối thiểu

```text
Source revision + pinned Unity/editor packages
                  │
                  ▼
        Validate build configuration
                  │
                  ▼
             Compile/Build
                  │
                  ▼
        Parse BuildReport + logs
                  │
                  ▼
       Verify output + checksums
                  │
                  ▼
       Automated smoke tests (nếu có)
                  │
                  ▼
        QA device test / release gate
```

### Một build manifest có ích

| Trường | Ý nghĩa |
| --- | --- |
| Build ID | ID duy nhất cho lần build |
| Source revision | Commit/revision đã dùng |
| Unity Editor version | Đúng engine version |
| Package lock/revision | Dependencies có thể tái lập |
| Build target và architecture | Windows x64, Android ARM64... |
| Build profile/config name | Dev/QA/Release |
| Scenes included | Danh sách có thứ tự hoặc manifest hash |
| Scripting backend/stripping | Cấu hình runtime quan trọng |
| Graphics API/Quality profile | Nền tảng rendering |
| Output checksum | Phân biệt artifact và phát hiện thay đổi |
| BuildReport result | Succeeded/Failed với warning/error count |
| Test status | PASS/FAIL/BLOCKED cho smoke/device tests |

**Không ghi credential, keystore password hoặc token vào build manifest công khai.** Chỉ ghi ID môi trường/cấu hình không bí mật và tham chiếu an toàn theo CI system.

## 14. Desktop: Windows, macOS và Linux

### Windows

- Chọn kiến trúc phù hợp, thường x64 cho game desktop hiện đại nếu target cho phép.
- Kiểm tra executable và các thư mục data/engine đi kèm; không chỉ copy `.exe`.
- Test máy sạch không cài Unity Editor.
- Kiểm tra graphics API, fullscreen/window resize, input devices, audio, save path.
- Nếu phát hành qua installer/store, cấu hình signing, permissions và redistributables theo channel.

### macOS

- Kiểm tra kiến trúc CPU và toolchain hỗ trợ, đặc biệt Intel/Apple Silicon nếu cần.
- App bundle có cấu trúc khác Windows.
- Signing/notarization và privacy permissions có thể bắt buộc theo kênh phân phối.
- Test gatekeeper/cấp quyền khi cài trên máy không có dev tools.
- Kiểm tra file paths có phân biệt hoa thường và native plugins tương thích.

### Linux

- Chọn architecture và runtime library requirements phù hợp.
- Kiểm tra executable permissions, packaging và các library native đi kèm.
- Test trên môi trường đại diện cho distro/graphics driver bạn thực sự hỗ trợ.
- Kiểm tra OpenGL/Vulkan, windowing/audio/input theo target.

**Không dùng một bản desktop chạy trên máy tác giả làm bằng chứng đủ cho cả Windows, macOS và Linux.** Các nền tảng có đường native library, signing và graphics khác nhau.

## 15. Android: APK/AAB, kiến trúc và quyền truy cập

Android không phải chỉ là đổi tên output từ `.exe` sang `.apk`.

### Những điểm cần kiểm tra

1. Android Build Support/SDK/NDK/JDK phù hợp Unity version.
2. Package identifier, app version và version code.
3. Minimum/target Android API levels theo yêu cầu package, store và thiết bị.
4. ARM architectures và scripting backend theo target, đặc biệt ARM64 nếu store/SDK yêu cầu.
5. Chế độ **APK** cho thử nghiệm cài trực tiếp hoặc **AAB** cho kênh phân phối tương ứng.
6. Keystore/signing configuration, không để password trong source code/log.
7. Permissions cho camera/microphone/network/location nếu gameplay thực sự dùng, không xin thừa.
8. Orientation, safe area, notch/cutout, status/navigation bars.
9. Graphics API, texture compression, thermal/battery.
10. Install/update/uninstall trên nhiều thiết bị thực.

### APK và AAB không phải hai bản game đồng nhất về cách cài

- **APK** có thể được cài qua quy trình phù hợp, tiện cho smoke tests.
- **AAB** là một định dạng phân phối để store hoặc công cụ phù hợp sinh các APK theo thiết bị, không thường được cài trực tiếp như một file APK.
- Có thể có khác biệt khi phân phối native libs, assets, textures và split APKs; cần test đường cài của cửa hàng thực.

### Kịch bản cần thử

- Cài mới trên thiết bị Android thấp nhất được hỗ trợ.
- Cài update từ version trước, kiểm tra save data không mất.
- Vào game không có Internet nếu thiết kế cho phép offline.
- Đổi app background/foreground, khóa màn hình, quay lại.
- Chuyển giữa Wi-Fi/mạng di động nếu game sử dụng services.
- Đo CPU/GPU/memory sau ít nhất một phiên chơi có ý nghĩa.
- Kiểm tra launch icon, app name, bundle ID và version code.

**Không coi APK chạy được khi debug USB là chứng minh AAB trên store sẽ hoạt động tương đương.** Cần test packaging/distribution channel.

## 16. iOS và WebGL: hai loại đầu ra khác nhau căn bản

### iOS

Unity thường tạo **Xcode project** hoặc một đầu ra theo workflow iOS; quá trình build/sign/install cần toolchain Apple được hỗ trợ. Những điểm cần kiểm tra:

- Bundle identifier và version/build number.
- Minimum iOS version, architecture và platform SDK.
- Signing identity, certificates, provisioning profile và entitlements.
- Camera/microphone/notifications permissions nếu dùng.
- App lifecycle, orientation, safe areas.
- ARM64/IL2CPP và native plugins.
- Install và launch trên thiết bị thật, không chỉ simulator.
- Distribution/test channel, privacy manifest/requirements khi áp dụng.

**Đừng lưu signing secrets vào `Assets`, file Editor script hoặc repository**. CI nên lấy signing credentials qua secret management với quyền truy cập tối thiểu.

### WebGL

WebGL xuất ra một tập **web assets** cần được phục vụ qua web server đúng cấu hình, không phải executable desktop:

- HTTP(S) hosting, đúng MIME types và compression headers.
- Cross-origin settings nếu tải dữ liệu qua domain khác.
- Memory/performance của browser, mobile browser support và cache behavior.
- Các API không hỗ trợ hoặc khác biệt, nhất là threads, file system, sockets và native plugins.
- Fullscreen, keyboard/mouse/touch và browser focus.
- Loading screen và khả năng resume khi tab ẩn.
- WebGL build configuration cho compression và server fallback phù hợp.

**Không mở trực tiếp file HTML bằng `file://` rồi lấy lỗi mạng làm kết luận build hỏng**. Một số tài nguyên/streaming/web assembly cần đúng web server headers. Ngược lại, game chạy trên local server chưa chứng minh production CDN config đúng.

## 17. Build size, thời gian đóng gói và kiểm tra artifact

Một bản build nhỏ không đồng nghĩa game ít dùng RAM; một build lớn không đồng nghĩa FPS thấp. Cần đo các tài nguyên và mục tiêu khác nhau.

### Ví dụ ước lượng kích thước tải xuống

Giả sử build có các thành phần sau, với kích thước **đã được thống kê ở mức logic**:

| Thành phần | Kích thước giả định |
| --- | ---: |
| Player runtime/code | 65 MiB |
| Scene/mesh/material data | 90 MiB |
| Textures | 180 MiB |
| Audio | 75 MiB |
| Các dữ liệu khác | 20 MiB |
| **Tổng logic** | **430 MiB** |

\[
65+90+180+75+20=430\text{ MiB}
\]

Nếu một giải pháp nén giảm tổng dung lượng cần tải xuống **30%** theo giả định, kết quả ước tính:

\[
430\times(1-0{,}30)=301\text{ MiB}
\]

**Đây chỉ là bài toán số học**, không phải dự báo thực tế. Dữ liệu có thể đã nén; APK/AAB/asset bundles, code signing, split packages, compression formats và store delivery có kích thước khác nhau. Muốn biết “người dùng tải bao nhiêu” phải đo artifact phân phối thực.

### Phân biệt bốn chỉ số

- **Source repository size:** thư mục Assets/Library/Packages/source control, không phải build.
- **Player artifact size:** file/folder output Unity tạo.
- **Download size:** dữ liệu người dùng thực sự tải theo kênh phân phối.
- **Installed size/memory use:** dung lượng sau cài và RAM/VRAM runtime; không suy trực tiếp từ download.

### Cách tối ưu đúng

1. Mở **Build Report** để xem kích thước và assets/steps theo công cụ phiên bản.
2. Tìm texture/audio/mesh có size lớn hoặc duplicated assets.
3. Kiểm tra shader stripping và texture compression per platform.
4. Chỉ đưa scenes cần cho target, không gom mọi scene demo vào release.
5. Với Addressables, kiểm soát dependencies và content update bundles.
6. Đo bản build mới trên thiết bị thật sau mỗi thay đổi import/settings.
7. Không giảm quality vô điều kiện: phải cân bằng visual fidelity, loading, memory và hiệu năng.

## 18. Kiểm tra lỗi build theo lớp

| Triệu chứng | Tầng nghi ngờ | Hướng xử lý |
| --- | --- | --- |
| Build không thấy target Android/iOS | Build Support thiếu | Cài module đúng Unity Editor |
| Switch Platform không hoàn tất | Import/package/toolchain | Xem Editor log, module và plugin compatibility |
| Build thành công nhưng mở vào DebugArena | Scene thứ tự sai | Kiểm tra effective scene list, Bootstrap index 0 |
| `Scene 'Gameplay' couldn't be loaded` | Scene chưa đóng gói, tên/path sai | Build scenes hoặc Addressables pipeline |
| Scene load trong Editor nhưng không ở Player | AssetDatabase/Editor-only data hoặc content thiếu | Phân biệt runtime load và Editor APIs |
| Script lỗi `UnityEditor` trong Player | Editor API nằm trong runtime assembly | Chuyển vào Editor-only code/assembly |
| Một plugin native không load được | Sai target architecture/plugin import flags | Kiểm tra plugin settings và ABI |
| IL2CPP fail hoặc reflection type thiếu | Backend/stripping/API incompatibility | Check BuildReport, link/preserve, Player tests |
| Android install thất bại | Signing, ABI, OS/API, package ID | Kiểm tra device logs và store/toolchain |
| iOS export được nhưng không ký/chạy | Xcode/cert/provisioning | Kiểm tra signing và entitlements |
| WebGL trắng màn | Hosting headers, CORS, API/browser errors | Browser console/network và web server |
| Texture/shader màu hồng | Shader variant/graphics API/pipeline | Inspect material/shader and target |
| FPS thấp chỉ trên Android | Compression/quality/GPU/thermal | Profile device, lower tier |
| Game không lưu được save | Dùng đường dẫn chỉ hợp Editor hoặc readonly | `Application.persistentDataPath` theo target |
| Bản Release lỗi, Dev Build ổn | Code stripping, optimization, timing | Test release-like build và symbols |
| Build quá lớn | Asset duplication/Resources/shaders | Build Report/Asset audit |
| Cài update thành app khác | Bundle identifier/signing/version policy | So manifest và signing identity |
| UI bị che trên iPhone notch | Safe area/orientation | Test Player UI responsive |
| Mất network chỉ trên build | Entitlements, permissions, endpoints | Verify network policy, no embedded secrets |
| CI báo success nhưng artifact cũ | Script exit/BuildReport/outdir sai | Fail on BuildResult, clean output, verify hash |
| Player load mất Sound/VFX | Missing references, stripping, asset load path | Test gameplay on target and dependencies |

**Quy trình chẩn đoán:** scene list → target/module → Player Settings → packages/native plugins → build log/BuildReport → output artifact → Player runtime logs/profiler. Đừng sửa thiết lập graphics khi thực ra scene chưa có trong build.

## 19. Ma trận kiểm thử BP-01 đến BP-24

Dùng project lab gồm `00_Bootstrap`, `10_MainMenu`, `20_Gameplay` và `90_DebugArena`. Mỗi ca có kết quả **PASS / FAIL / BLOCKED / NOT RUN**, bằng chứng và build ID.

| Mã | Kiểm thử | Điều kiện đạt |
| --- | --- | --- |
| **BP-01** | Build scenes có đủ Bootstrap/Menu/Gameplay | Không thiếu hoặc trùng đường dẫn |
| **BP-02** | Bootstrap ở vị trí đầu | Player khởi động đúng scene |
| **BP-03** | DebugArena bị loại khỏi Release | Không vô tình đi vào bản phát hành |
| **BP-04** | Build Profile có scene override | Danh sách thực của profile đúng |
| **BP-05** | Scene load bằng tên/path | Tải đúng scene trên Player |
| **BP-06** | Gameplay scene load từ Addressables nếu dùng | Catalog/bundle đã build và phân phối |
| **BP-07** | Target Build Support đã cài | Build không lỗi thiếu module |
| **BP-08** | Target architecture/backend đúng | Native libs và runtime chạy |
| **BP-09** | Package/bundle identifier/version đúng | App update/identifier hợp lệ |
| **BP-10** | Development Build trên Windows x64 | Có log và BuildReport Succeeded |
| **BP-11** | Release-like build cùng scenes | Không lỗi stripping/debug-only |
| **BP-12** | Graphics API/URP/shaders đúng | Không material hồng hoặc camera đen |
| **BP-13** | Quality tier phù hợp thiết bị | Frame-time/memory đạt mục tiêu |
| **BP-14** | Cài bản Android APK trực tiếp | Install/launch/input hoạt động |
| **BP-15** | Kiểm thử Android AAB qua kênh phù hợp | Artifact phân phối hoạt động |
| **BP-16** | iOS signing/build/install trên device | Cài chạy, permissions đúng |
| **BP-17** | WebGL chạy từ đúng web server | Assets/JS/Wasm load, không lỗi headers |
| **BP-18** | Native plugins của từng target | Không dùng plugin sai architecture |
| **BP-19** | Scene/bootstrap với save data cũ | Load/upgrade không mất dữ liệu |
| **BP-20** | Build bằng Editor script | Preflight scene & BuildReport đúng |
| **BP-21** | CI batchmode build, verify checksum | Tái lập build và fail đúng khi lỗi |
| **BP-22** | Build size và asset breakdown | Có số liệu trước/sau tối ưu |
| **BP-23** | UI/input/audio/render trên target | Gameplay đạt chức năng dự kiến |
| **BP-24** | Player build trên thiết bị đích sau 20–30 phút | Không crash, memory/thermal/frame-time phù hợp |

**Không đánh dấu PASS** cho Android/iOS/WebGL/CI/device tests nếu chưa có module, công cụ hoặc thiết bị để chạy thực. Một bản build thành công trong Editor chỉ đạt **kết quả build**, không tự động đạt mọi ca runtime.

### Biên bản nên lưu

- Build ID, source revision, Editor/package versions.
- Profile/target, architecture, scripting backend, graphics API.
- Danh sách scenes có thứ tự hoặc xác minh từ output.
- `BuildReport.summary.result`, warning/error count và size.
- Artifact path/checksum, signing/distribution channel nếu phù hợp.
- Thiết bị/OS, build install và log runtime.
- Screenshots hoặc QA notes cho bootstrap, menu, gameplay, graphics và input.
- Trạng thái từng test case và blocker rõ ràng.

## 20. Bài tập tổng hợp và đáp án tự đối chiếu

### Bối cảnh GAME_UNITY

Một nhóm đang hoàn thiện game 3D gồm:

- `00_Bootstrap.unity` — khởi tạo hệ quản lý và chuyển tới Menu.
- `10_MainMenu.unity` — tạo game mới và mở Settings.
- `20_Gameplay.unity` — gameplay chính.
- `90_DebugArena.unity` — scene test không được đưa vào Release.

Dự án được phát triển trên Windows, muốn tạo bản **Windows x64 Development** trước, rồi chuẩn bị **Android**. Code dùng `SceneManager.LoadSceneAsync(GameScenes.Gameplay)`, một số prefab/tài nguyên sẽ chuyển sang Addressables. Nhóm có CI nhưng chưa xác minh đầu ra từ `BuildReport`.

Giả định bài tính dung lượng:

- Runtime/code: **65 MiB**.
- Scene/mesh/material data: **90 MiB**.
- Textures: **180 MiB**.
- Audio: **75 MiB**.
- Dữ liệu khác: **20 MiB**.
- Một giả thiết nén giúp giảm dung lượng **30%**, chỉ cho mục đích học số học.

### Nhiệm vụ

1. Lập thứ tự scene build và giải thích tại sao Bootstrap ở index 0.
2. Đưa `90_DebugArena` vào/ra build ra sao giữa Dev và Release; vì sao cần kiểm tra **Build Profile scene override**.
3. Giải thích khi nào `SceneManager.LoadSceneAsync` có thể tải scene và khi nào phải dùng Addressables.
4. Kiểm tra target Windows x64, module, graphics API, scripting backend và output path trước build.
5. Tạo `Assets/Editor/BuildLessonWindows.cs` từ mẫu, điều chỉnh path theo project thật.
6. Chạy Build method theo menu Editor hoặc CI; xác minh BuildReport result, warning/error và output file.
7. Gắn `PlayerBuildProbe` vào Bootstrap, cài/chạy Development Build và xác nhận active scene/platform.
8. Tạo Release-like build với scene list tương đương; thử gameplay và reflection/serialization cases.
9. Giải thích vì sao Unity Editor chạy được nhưng Android Player có thể lỗi plugin native hoặc shader.
10. Lập một bảng settings khác nhau giữa Windows và Android: architecture, graphics API, orientation, identifier, permission.
11. Chuẩn bị kế hoạch ký APK/AAB qua keystore phù hợp; vì sao không để password trong C# script?
12. Nếu dùng Addressables cho Gameplay, thêm bước gì vào build/content pipeline?
13. Tính kích thước tổng logic theo dữ liệu trên và kích thước nếu giả định nén giảm 30%.
14. Phân biệt **size tải xuống, size artifact và RAM runtime**.
15. Chạy BP-01 đến BP-24, ghi BLOCKED cho các target chưa có công cụ/thiết bị.
16. Ghi một build manifest gồm scene list, profile name, target, source revision và checksum mà không tiết lộ secrets.

### Đáp án tự đối chiếu

**A. Danh sách scene**

```text
0: Assets/Scenes/00_Bootstrap.unity
1: Assets/Scenes/10_MainMenu.unity
2: Assets/Scenes/20_Gameplay.unity
Excluded for Release: Assets/Scenes/90_DebugArena.unity
```

Bootstrap chạy trước để đảm bảo service/manager được khởi tạo có thứ tự. Nếu Build Profile có scene override, phải xác minh danh sách **effective** hoặc truyền danh sách explicit cho BuildPipeline như mẫu.

**B. `SceneManager.LoadSceneAsync` và Addressables**

Scene được đưa vào build scene list có thể tải qua `SceneManager` theo identifier hợp lệ. Scene cung cấp qua Addressables cần được build vào content/catalog và tải qua Addressables workflow; không tự có trong Player chỉ vì scene tồn tại trong project.

**C. Tổng size logic**

\[
65+90+180+75+20=430\text{ MiB}
\]

Nếu giả định nén giảm 30%:

\[
430\times(1-0{,}30)=301\text{ MiB}
\]

Đây chỉ là phép tính **trên dữ liệu giả định**, không phải kích thước APK/AAB hoặc dữ liệu tải xuống thực tế.

**D. Tại sao phải test Release-like build?**

Vì Development Build và Editor có thể khác về backend, stripping, symbols, graphics/runtime timing và các compiler defines. Một gameplay script có reflection có thể chạy trong Editor nhưng lỗi khi IL2CPP/stripping xử lý theo release settings.

**E. Vì sao không đặt keystore password vào script?**

Vì script/repository có thể bị đọc hoặc chia sẻ, dẫn đến lộ signing credentials. Dùng secret management thích hợp của hệ CI/thiết bị build, phân quyền và rotation theo policy.

**F. Kết quả nào cho thấy một build đã đủ kiểm thử?**

`BuildReport.Succeeded` chỉ chứng minh build pipeline xuất artifact theo điều kiện kỹ thuật. Còn cần **cài/chạy Player**, kiểm tra scene boot/menu/gameplay, assets, graphics, input, save, performance và điều kiện phân phối. Những ca chưa chạy phải ghi **NOT RUN/BLOCKED**.

## 21. Ghi nhớ

- **Build là một phép chuyển dự án thành Player theo cấu hình**, không phải bản sao của Play Mode.
- **Scenes và thứ tự** quyết định điểm bắt đầu và khả năng tải scene; Bootstrap ở index 0 là chiến lược dễ kiểm soát.
- **Build Profiles (Unity 6) và Build Settings cũ** có đường cấu hình khác; scene list có thể được override theo profile.
- **Target platform cần module, toolchain, architecture, backend và graphics phù hợp**; không giả định cùng settings chạy trên mọi thiết bị.
- **Player Settings quan trọng cho identity/version, presentation, scripting, permissions, rendering và input**.
- **Addressables/AssetBundles là đường đóng gói nội dung riêng**; Player build không tự tạo mọi catalog/bundle nếu chưa có bước content build.
- **Development Build phục vụ QA**, Release phải được test theo release-like configuration; không mang debug/profiler settings lên production ngoài ý định.
- **`BuildPlayerOptions.scenes` và `BuildReport`** giúp automation tường minh và phát hiện lỗi sớm.
- **Không có build thành công nào thay cho device test**, đặc biệt Android AAB, iOS signing, WebGL hosting và native plugins.
- **Build provenance** gồm source revision, package versions, scene list, target/profile và output checksum giúp truy vết sự cố.
- **Không lưu signing credentials và API secrets trong Player/repository**.
- **Đo số liệu thật** cho build size, frame time, memory và startup thay vì ước lượng từ Editor.

Câu hỏi quan trọng nhất khi chuẩn bị một bản dựng **GAME_UNITY** là: **“Những scene và tài nguyên nào thật sự được đóng gói, runtime nào chạy chúng trên platform đích, và đã có bằng chứng Player build khởi động/chạy đúng cấu hình chưa?”** Khi trả lời được cả ba, nhóm có thể phát hành có kiểm soát, tái lập kết quả và tránh những lỗi chỉ xuất hiện sau khi game rời khỏi Unity Editor.
