# Sử dụng conditional compilation và cấu hình theo nền tảng

Một project Unity có thể phát hành trên Windows, Android, iOS và WebGL nhưng **không phải mọi đoạn mã đều có thể chạy ở mọi nơi**. Plugin native chỉ hoạt động trên một hệ điều hành; API biên tập như `UnityEditor.AssetDatabase` không tồn tại trong Player; tốc độ khung hình, giới hạn bộ nhớ, input và khả năng GPU thay đổi theo thiết bị. Nếu dùng một lệnh `#if` cho mọi khác biệt, code sẽ trở thành nhiều nhánh khó kiểm thử. Nếu chỉ kiểm tra `Application.platform` ở runtime, project thậm chí có thể **không biên dịch được** trên target thiếu API.

Bài thuộc chương **Thiết bị và nền tảng** của module `GAME_UNITY`, phục vụ việc tổ chức scene, GameObject/prefab, lập trình C#/`MonoBehaviour`, tích hợp hình ảnh, âm thanh, lưu dữ liệu và đo hiệu năng trên thiết bị đích. Ta sẽ biết **khi nào dùng conditional compilation**, **khi nào chọn cấu hình ở runtime**, **khi nào dùng Assembly Definition hoặc asset cấu hình** và cách kiểm tra từng đường build thật. Các ví dụ sử dụng các symbol và API thông dụng trong Unity; cấu hình menu, package và tên build target có thể khác theo phiên bản Unity.

## 1. Ba thời điểm quyết định khác nhau

Một thay đổi theo nền tảng có thể được quyết định tại **biên dịch**, **lúc chạy** hoặc **khi thiết kế nội dung**. Phân biệt ba thời điểm giúp chọn đúng công cụ.

| Thời điểm | Ví dụ câu hỏi | Cơ chế chính |
| --- | --- | --- |
| **Compile-time** | Plugin Android hoặc namespace Editor có được đưa vào assembly này không? | `#if`/`#elif`, scripting define symbols, assembly definition constraints |
| **Runtime** | Ứng dụng này đang chạy trên Android hay Windows? GPU có hỗ trợ tính năng cần thiết không? | `Application.platform`, `SystemInfo`, phát hiện thiết bị/input |
| **Configuration/content** | Máy tầm thấp dùng preset nào? Có bật hiệu ứng trang trí nặng không? | `ScriptableObject`, Quality Settings, build configuration, platform import overrides |

**Ví dụ:** gọi một API chỉ tồn tại ở Android cần **loại đoạn code khỏi Player iOS/WebGL ngay từ lúc biên dịch**. Còn việc đặt 30 hay 60 FPS cho hai điện thoại Android có phần cứng khác nhau lại nên là **cấu hình/runtime policy**, không phải hai nhánh `#if UNITY_ANDROID` vì cả hai cùng được biên dịch thành Android Player.

Một mô hình tổ chức:

```text
                    PROJECT UNITY
                          │
             ┌────────────┴────────────┐
             ▼                         ▼
       Build target              Nội dung + cấu hình
             │                         │
   #if / asmdef / plugin          ScriptableObject,
   platform selection              quality presets
             │                         │
             └────────────┬────────────┘
                          ▼
                  Player được build
                          │
         Application.platform + SystemInfo
                          │
                          ▼
             Chọn tính năng và mức chất lượng
```

Tách rõ **có thể compile một tính năng** và **có nên bật tính năng ấy trên thiết bị hiện tại**. Một Android build hỗ trợ haptics không đảm bảo mọi máy có bộ rung hoặc người dùng cho phép rung; một GPU có compute shader không đảm bảo phép tính đó nhanh hơn CPU trong workload của game.

## 2. Conditional compilation trong C# của Unity

Các chỉ thị `#if`, `#elif`, `#else`, `#endif` được xử lý lúc biên dịch C#. Nhánh không phù hợp **không được biên dịch vào assembly đang build**; đây khác với `if (Application.platform == ...)`, vì câu lệnh `if` runtime vẫn yêu cầu compiler hiểu những type/API xuất hiện trong mọi nhánh C#.

### 2.1. Những scripting symbols thường gặp

| Symbol | Ý nghĩa sử dụng | Điểm cần lưu ý |
| --- | --- | --- |
| `UNITY_EDITOR` | Code đang được compile cho môi trường Unity Editor | **Không có trong Player**; Editor có thể đồng thời đang nhắm Android/iOS |
| `UNITY_EDITOR_WIN` / `UNITY_EDITOR_OSX` / `UNITY_EDITOR_LINUX` | Hệ điều hành chạy **Unity Editor** | Không phải bằng chứng Player phát hành chạy trên OS đó |
| `UNITY_ANDROID` | Đường code cho build target Android | Khi Editor đang chọn Android target, vẫn cần chặn API native không chạy được trong Editor |
| `UNITY_IOS` | Đường code cho iOS | Không đồng nghĩa có thể thử API iOS trên Play Mode của máy phát triển |
| `UNITY_WEBGL` | Đường build WebGL | Browser có giới hạn riêng về filesystem, thread, plugin và networking |
| `UNITY_STANDALONE_WIN` | Standalone Windows | Khác với `UNITY_EDITOR_WIN` |
| `UNITY_STANDALONE_OSX` / `UNITY_STANDALONE_LINUX` | Standalone macOS/Linux | Kiểm tra module build, plugin và package tương thích |
| `DEVELOPMENT_BUILD` | Đường code dành cho Development Build theo môi trường được Unity định nghĩa | Dùng cho diagnostics, **không phải cơ chế bảo mật dữ liệu** |
| Symbol do dự án tạo | Ví dụ `GAME_ENABLE_DIAGNOSTICS` | Scope phải rõ theo Build Profiles/Player Settings hoặc pipeline build |

**Cảnh báo quan trọng:** điều kiện `UNITY_ANDROID` mô tả **target biên dịch**, còn `UNITY_EDITOR` mô tả **môi trường Editor**. Khi người phát triển đang chỉnh build target Android trong Editor, không nên suy từ `UNITY_ANDROID` rằng mọi dịch vụ JNI/plugin của Android có thể chạy trong Play Mode. Khi truy cập Android runtime/native API, thường cần kiểm tra kết hợp `UNITY_ANDROID && !UNITY_EDITOR`.

Tên symbol và các khả năng theo platform cần được đối chiếu với **Unity version, installed build modules và package** của project. Symbol không bảo đảm máy vật lý có tính năng đó.

### 2.2. Mẫu compile-time có fallback an toàn

Đặt trong `Assets/Game/Runtime/PlatformCompileFeatures.cs`:

```csharp
using UnityEngine;

namespace Game.Runtime
{
    public static class PlatformCompileFeatures
    {
        public static string CompiledEnvironment
        {
            get
            {
#if UNITY_EDITOR
                return "Unity Editor";
#elif UNITY_ANDROID
                return "Android Player";
#elif UNITY_IOS
                return "iOS Player";
#elif UNITY_WEBGL
                return "WebGL Player";
#elif UNITY_STANDALONE_WIN || UNITY_STANDALONE_OSX || UNITY_STANDALONE_LINUX
                return "Desktop Player";
#else
                return "Other supported Player";
#endif
            }
        }

        // Đây chỉ là lời yêu cầu rung đơn giản.
        // Không thể cam kết thiết bị thực sự rung.
        public static void RequestSimpleHaptic()
        {
#if (UNITY_ANDROID || UNITY_IOS) && !UNITY_EDITOR
            Handheld.Vibrate();
#else
            // Editor, WebGL và desktop: không làm gì.
#endif
        }
    }
}
```

Bất kể target nào, các phần khác của game đều có thể gọi `PlatformCompileFeatures.RequestSimpleHaptic()`; chỉ phần implementation bên trong thay đổi khi compile. Điều này tạo một **giao diện ổn định** cho gameplay, tránh rải `#if` khắp lớp `PlayerController`, `UIManager` và `GameManager`.

**Giới hạn của ví dụ:** `Handheld.Vibrate()` không kiểm tra chi tiết khả năng rung, chính sách OS hay lựa chọn tắt rung của người dùng. Trước khi gọi từ sự kiện gameplay, nên kiểm tra **local preference** và điều kiện tính năng của thiết bị; với game yêu cầu haptic tinh vi, cần adapter/plugin thích hợp.

Một lỗi thường thấy:

```csharp
// Sai: trình biên dịch vẫn phải hiểu AndroidJavaClass trên
// các target khác nếu kiểu/API không khả dụng ở đó.
if (Application.platform == RuntimePlatform.Android)
{
    // Gọi native plugin Android tại đây không tự
    // làm code tương thích iOS/WebGL.
}
```

Dòng mã chỉ dành Android nên nằm trong **implementation/platform assembly** được bảo vệ bởi conditional compilation; còn quyết định có bật tính năng trên một máy Android cụ thể thuộc runtime/configuration.

### 2.3. Bảo vệ toàn bộ reference, không chỉ lời gọi

Một số lỗi build vẫn xảy ra dù đã bọc method body:

```csharp
// Anti-pattern: dùng UnityEditor ở scope ngoài #if
// của một assembly sẽ build vào Player.
using UnityEditor;

public sealed class BadRuntimeTool : MonoBehaviour
{
#if UNITY_EDITOR
    private void RefreshAssets()
    {
        AssetDatabase.Refresh();
    }
#endif
}
```

Ở Player, `using UnityEditor;` nằm ngoài nhánh vẫn không hợp lệ. Tương tự, một **field type, base class, attribute, generic constraint hoặc method signature** sử dụng kiểu Editor-only/platform-only ở ngoài `#if` cũng khiến biên dịch thất bại.

Cách tốt hơn với **cả class thuộc Editor tool**: đặt class vào **thư mục `Editor/` và Editor-only assembly**. Với một đoạn hỗ trợ Inspector thật sự nhỏ trong runtime class, bọc **cả `using` lẫn đoạn sử dụng** trong `#if UNITY_EDITOR`. Không cần bọc mọi `Debug.Log` thành `#if`: log runtime có thể có ích, còn diagnostics cần cấu hình riêng.

## 3. Chọn lúc dùng #if và lúc dùng runtime condition

`Application.platform` trả về **RuntimePlatform của tiến trình đang chạy**, không phải yêu cầu compile một branch cho hệ điều hành khác. Trong Editor Play Mode, nó biểu diễn môi trường Editor tương ứng, kể cả khi Build Target đang chọn Android.

Ví dụ phân nhóm thiết bị cho **chính sách chất lượng**:

```csharp
using UnityEngine;

public enum DeviceGroup
{
    Desktop,
    Mobile,
    Browser,
    Other
}

public static class DeviceGroupResolver
{
    // Nhận tham số để có thể unit test mà không cần
    // thay môi trường hệ điều hành khi chạy Editor.
    public static DeviceGroup Resolve(RuntimePlatform platform)
    {
        switch (platform)
        {
            case RuntimePlatform.Android:
            case RuntimePlatform.IPhonePlayer:
                return DeviceGroup.Mobile;

            case RuntimePlatform.WebGLPlayer:
                return DeviceGroup.Browser;

            case RuntimePlatform.WindowsPlayer:
            case RuntimePlatform.OSXPlayer:
            case RuntimePlatform.LinuxPlayer:
                return DeviceGroup.Desktop;

            default:
                return DeviceGroup.Other;
        }
    }
}
```

Hàm này dùng **API UnityEngine có mặt trong runtime** và không cần gọi API native riêng của bất kỳ platform nào. Nó có thể được **test bằng cách truyền RuntimePlatform giả định**, nhưng một test như vậy **không tương đương chạy build iOS/Android thật**.

### 3.1. Đừng dùng platform name thay cho khả năng thiết bị

Trên cùng Android, một GPU có thể hỗ trợ compute shaders nhưng máy khác thì không; ngay cả khi hỗ trợ, tốc độ có thể khác. Dùng kiểm tra runtime theo **tính năng cụ thể**:

```csharp
using UnityEngine;

public static class DeviceCapabilities
{
    public static bool MayUseComputeEffects()
    {
        // Điều kiện cần về hỗ trợ chức năng,
        // không phải bảo đảm hiệu năng tốt.
        return SystemInfo.supportsComputeShaders;
    }

    public static bool IsBatterySensitivePlatform()
    {
        // Chỉ là nhóm để chọn policy ban đầu;
        // không phải kết luận máy đang quá nhiệt.
        return Application.isMobilePlatform;
    }
}
```

Ví dụ `SystemInfo.supportsComputeShaders` trả `true` không có nghĩa **mọi compute shader của bạn** chạy được: còn target graphics API, format texture, workgroup size, shader variant và độ chính xác. Phải kiểm tra trên build thật.

**Input cũng vậy:** không đồng nhất “mobile = touch” và “desktop = keyboard”. Android có thể dùng tay cầm, PC có màn hình cảm ứng, console có nhiều thiết bị. Với Input System package, phát hiện và quản lý **thiết bị thực sự kết nối, action maps và UI focus** thay vì chỉ dùng `#if UNITY_ANDROID` để bật mọi điều khiển cảm ứng.

### 3.2. Quy tắc quyết định nhanh

| Bài toán | Nên dùng | Vì sao |
| --- | --- | --- |
| API plugin Android không tồn tại trên iOS/WebGL | `#if` hoặc Android-only assembly | Player khác không phải compile API đó |
| Công cụ chỉnh prefab bằng `AssetDatabase` | Editor-only assembly | Player không có API Editor |
| Mobile muốn 30 FPS, desktop muốn 60 FPS mặc định | Runtime + config asset | Không cần tạo các bản mã khác nhau chỉ vì con số |
| Hai điện thoại Android có khả năng GPU khác nhau | `SystemInfo` + benchmark/preset | `UNITY_ANDROID` không phân biệt máy |
| Người chơi có bật rung hoặc subtitles không | Local settings/runtime | Đây là lựa chọn cá nhân, không phải target compile |
| Có package/tính năng optional khi build | Version Define/asmdef + feature flag | Giới hạn dependency đúng assembly |
| UI chọn layout theo kích thước/safe area | Runtime responsive layout | Cùng platform vẫn có tỉ lệ màn hình khác nhau |
| Cấu hình nén texture Android/iOS khác nhau | Texture Importer platform overrides | Đây là **pipeline asset**, không phải nhánh C# runtime |

## 4. Scripting Define Symbols và các feature flags

Ngoài symbols Unity cung cấp, project có thể định nghĩa **symbol riêng** như `GAME_ENABLE_DIAGNOSTICS` hoặc `GAME_USE_NATIVE_SHARE` cho một nhóm build. Các symbol thường được cấu hình trong **Player Settings → Scripting Define Symbols** của build target hoặc qua hệ thống Build Profiles/pipeline theo phiên bản.

Ví dụ:

```csharp
public static class BuildFeatures
{
    public static bool HasExtraDiagnostics
    {
        get
        {
#if GAME_ENABLE_DIAGNOSTICS
            return true;
#else
            return false;
#endif
        }
    }
}
```

Điểm quan trọng:

- Symbol là **công tắc biên dịch**, không tự động thay đổi sau khi Player đã phát hành. Nếu một chức năng cần bật/tắt theo server, mức độ máy hoặc lựa chọn người chơi, dùng **runtime configuration/feature management** có kiểm tra quyền.
- Symbol có thể được khai báo **theo target**; thay target/Build Profile phải kiểm tra lại danh sách, tránh Android Development Build dùng cài đặt của Windows.
- Giảm số lượng symbol tùy ý. Các tổ hợp như “cloud save on/off × analytics on/off × 4 platforms × 3 renderer variants” có thể tạo nhiều biến thể build khó kiểm thử.
- Không dùng `#if` để cất API key, private token hoặc chống gian lận. Code nằm trong Player có thể bị phân tích; bí mật và thẩm quyền phải nằm ở nơi thích hợp, thường phía server.
- Không tự dùng tên `UNITY_*` như custom symbols của project; chúng mang ý nghĩa hệ thống và có thể gây nhầm lẫn.

Nếu code phụ thuộc package tùy chọn, **Assembly Definition Version Defines** có thể khai báo symbol tương ứng khi package/version được thỏa; tên và yêu cầu version phải cấu hình đúng trong Inspector. Kiểu nào được tham chiếu còn phụ thuộc **Assembly Definition References**; một `using` hoặc `#if` **không tự thêm assembly reference**.

## 5. Assembly Definition và plugin compatibility

Các nhóm phát triển thường chia mã thành:

```text
Assets/Game/
├── Runtime/
│   ├── Game.Runtime.asmdef
│   ├── PlatformConfig.cs
│   ├── DeviceGroupResolver.cs
│   └── Gameplay/
├── Platforms/
│   ├── Android/
│   │   ├── Game.Platform.Android.asmdef
│   │   └── AndroidIntegration.cs
│   └── Editor/
│       ├── Game.Platform.Editor.asmdef
│       └── PlatformBuildChecks.cs
└── Content/Config/
    ├── DesktopProfile.asset
    ├── MobileProfile.asset
    └── BrowserProfile.asset
```

**Ranh giới phụ thuộc nên theo một chiều:**

```text
Game.Platform.Editor ──► Game.Runtime
Game.Platform.Android ─► Game.Runtime

Game.Runtime ──X──► Game.Platform.Editor
Game.Runtime ──X──► Android-only implementation
```

Ví dụ tinh gọn của một Android-only asmdef, theo schema phổ biến của Unity:

```json
{
  "name": "Game.Platform.Android",
  "references": ["Game.Runtime"],
  "includePlatforms": ["Android"]
}
```

Một Editor-only asmdef tương ứng dùng `"includePlatforms": ["Editor"]`. Trong **Inspector của asmdef**, xác nhận Include Platforms/Exclude Platforms và assembly references đúng theo target. **Không chỉ dựa vào tên folder** hoặc tên file để kết luận Player có đưa mã đó vào hay không khi dự án dùng nhiều asmdef.

Đối với **native plugin** (.aar, .framework, .dll hoặc thư viện theo platform), còn phải cấu hình **Plugin Import Settings** cho target tương thích. Một C# bridge có `#if` đúng nhưng plugin native bị import cho sai platform vẫn có thể gây lỗi linking, runtime load hoặc build.

### 5.1. Một interface ổn định để gameplay không biết plugin

Thiết kế một hợp đồng ở runtime:

```csharp
public interface IPlatformHaptics
{
    void PlaySelection();
}
```

Implementation sử dụng `Handheld.Vibrate` hoặc SDK native có thể thuộc platform-specific assembly; một implementation `NoOpHaptics` không làm gì cho môi trường không hỗ trợ. Ở **composition root/bootstrap**, chọn implementation phù hợp với target/build và capability runtime. Gameplay chỉ gọi `IPlatformHaptics.PlaySelection()`, không phụ thuộc trực tiếp Android Java hoặc iOS native API.

**Lưu ý dependency:** interface thuộc `Game.Runtime`, implementation nằm ở assembly tùy platform; **bootstrap** phải nằm ở assembly có thể tham chiếu implementation tương ứng hoặc đăng ký qua installer được compile đúng target. Không bắt `Game.Runtime` gọi ngược một class không tồn tại trong Player khác. Nếu haptic không quan trọng, ví dụ `PlatformCompileFeatures.RequestSimpleHaptic()` ở mục 2 là phiên bản tối giản của cùng ý tưởng.

### 5.2. Conditional API trong Inspector/Editor khác với Player

Trong Editor, bạn có thể cần menu kiểm tra cấu hình:

```csharp
// Chỉ đặt đoạn này trong file/assembly Editor-only.
using UnityEditor;
using UnityEngine;

public static class PlatformBuildChecks
{
    [MenuItem("Tools/Game/Print Active Build Target")]
    private static void PrintTarget()
    {
        Debug.Log(EditorUserBuildSettings.activeBuildTarget);
    }
}
```

`EditorUserBuildSettings.activeBuildTarget` trả **target đang chọn trong Editor**, không phải platform của một Player đang chạy ở thiết bị khác. Với việc xác minh build, thêm kiểm tra plugin compatibility, scene list, quality profiles và define symbols vào quy trình build của dự án; chỉ in tên target chưa đủ là validation.

**Không đưa file này vào assembly runtime**. Khi Player build, compiler không có namespace `UnityEditor`.

## 6. Cấu hình theo nền tảng bằng ScriptableObject

Conditional compilation thích hợp để loại mã không tương thích, nhưng **giá trị gameplay và chất lượng có thể được lưu bằng asset** để nhà thiết kế điều chỉnh mà không sửa C# mỗi lần. Ví dụ muốn Android/WebGL/desktop có mức target FPS và VFX trang trí khác nhau.

### 6.1. Asset cấu hình có contract rõ

`PlatformPerformanceProfile.cs`, nằm ở runtime assembly:

```csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "Game/Platform/Performance Profile")]
public sealed class PlatformPerformanceProfile : ScriptableObject
{
    [SerializeField, Min(15)] private int targetFrameRate = 60;
    [SerializeField, Range(0, 4)] private int vSyncCount = 0;
    [SerializeField] private bool enableCosmeticVfx = true;

    public int TargetFrameRate => targetFrameRate;
    public int VSyncCount => vSyncCount;
    public bool EnableCosmeticVfx => enableCosmeticVfx;
}
```

Các asset này chỉ chứa **tham số kỹ thuật và biểu diễn**, không nên chứa thông tin bí mật hoặc dữ liệu người chơi. Đặt profile trong thư mục nội dung và **tham chiếu serialized từ scene/bootstrap** để Unity đưa asset cần thiết vào Player; không gọi `AssetDatabase.LoadAssetAtPath` trong Player.

### 6.2. Chọn profile theo runtime platform

`PlatformPerformanceBootstrap.cs`:

```csharp
using UnityEngine;

public sealed class PlatformPerformanceBootstrap : MonoBehaviour
{
    [SerializeField] private PlatformPerformanceProfile desktop;
    [SerializeField] private PlatformPerformanceProfile mobile;
    [SerializeField] private PlatformPerformanceProfile browser;
    [SerializeField] private PlatformPerformanceProfile fallback;

    // Chỉ được tắt các GameObject hiệu ứng trang trí,
    // không chứa collider hoặc feedback bắt buộc.
    [SerializeField] private GameObject[] cosmeticVfxRoots;

#if UNITY_EDITOR
    [SerializeField] private bool previewMobileInEditor;
#endif

    private void Awake()
    {
        DeviceGroup group =
            DeviceGroupResolver.Resolve(Application.platform);

#if UNITY_EDITOR
        // Để kiểm tra logic chọn asset trong Play Mode,
        // KHÔNG mô phỏng GPU/OS mobile.
        if (previewMobileInEditor)
            group = DeviceGroup.Mobile;
#endif

        PlatformPerformanceProfile selected = Select(group);

        if (selected == null)
        {
            Debug.LogError(
                "Không có PlatformPerformanceProfile hợp lệ.", this);
            return;
        }

        QualitySettings.vSyncCount = selected.VSyncCount;
        Application.targetFrameRate = selected.TargetFrameRate;

        if (cosmeticVfxRoots == null)
            return;

        for (int i = 0; i < cosmeticVfxRoots.Length; i++)
        {
            GameObject root = cosmeticVfxRoots[i];
            if (root != null)
                root.SetActive(selected.EnableCosmeticVfx);
        }
    }

    public PlatformPerformanceProfile Select(DeviceGroup group)
    {
        PlatformPerformanceProfile result;

        switch (group)
        {
            case DeviceGroup.Desktop:
                result = desktop;
                break;

            case DeviceGroup.Mobile:
                result = mobile;
                break;

            case DeviceGroup.Browser:
                result = browser;
                break;

            default:
                result = fallback;
                break;
        }

        return result != null ? result : fallback;
    }
}
```

Trong scene bootstrap có `PlatformPerformanceBootstrap`, kéo ba asset `DesktopProfile`, `MobileProfile`, `BrowserProfile` và một `FallbackProfile` vào Inspector. Đảm bảo tất cả asset được tham chiếu, không để field thiếu rồi phát hành.

**Lưu ý quan trọng về ví dụ:**

- `QualitySettings.vSyncCount` và `Application.targetFrameRate` có **mức ưu tiên khác nhau theo platform**. Trên nhiều thiết bị mobile, VSync count có thể bị bỏ qua và `targetFrameRate` quyết định giới hạn; trên desktop khi bật VSync, `targetFrameRate` không luôn có hiệu lực như người viết mong muốn. Cần kiểm tra refresh rate/frame pacing thực tế trên Player.
- Một giá trị 60 FPS **không bảo đảm đạt 60 FPS**: GPU/CPU, nhiệt, OS và tần số màn hình vẫn giới hạn. `targetFrameRate` là một yêu cầu/giới hạn, không phải bộ tối ưu.
- `previewMobileInEditor` chỉ thử **mapping/config logic**; không mô phỏng Android, GPU tile-based, permissions hoặc thông số cảm ứng. Nó cũng không biên dịch lại Player-specific branch.
- Không tắt hệ thống **ảnh hưởng gameplay** khi `enableCosmeticVfx = false`. Nếu GameObject chứa hitbox, âm thanh báo nguy hiểm hoặc nhiệm vụ bắt buộc, cấu trúc prefab phải được tách trước.
- Sự lựa chọn cấu hình có thể thay đổi khi người chơi chọn quality tier, dynamic resolution hoặc thiết bị quá nhiệt. Lúc đó cần một policy rõ thứ tự ưu tiên: **platform baseline → device capability → user setting → runtime adaptation**, không để nhiều script `Awake` tự ghi `QualitySettings` cạnh tranh.
- Nếu dùng URP/HDRP, thông số như render scale, renderer features, MSAA và shadows có **API/package riêng**. Không giả định đổi `vSyncCount` sẽ tự giảm render scale hoặc VRAM.

## 7. Platform còn ảnh hưởng build settings, asset và OS

### 7.1. Import asset theo platform

Texture/sprite atlas, audio và shader có thể có **platform import overrides** khác nhau:

- Texture compression format và max resolution cho Android/iOS/desktop; kiểm tra tương thích GPU, alpha và chất lượng.
- Audio compression/load type/streaming ảnh hưởng RAM, CPU decode và thời gian phát; đo trên thiết bị đích.
- Shader variant stripping/graphics API có thể làm shader hiển thị khác Player so với Editor.
- Architecture, IL2CPP/AOT, managed stripping và linker có thể tạo khác biệt giữa build, đặc biệt code dựa vào reflection hoặc native bindings.

Đây là vấn đề **pipeline build và asset**, không phải đặt thêm `#if` quanh mọi `Texture2D` hay `AudioSource`. Với shader không xuất hiện trong Player, điều tra pipeline/variant stripping trước khi quy kết `Application.platform`.

### 7.2. File lưu, quyền truy cập và browser

`Application.persistentDataPath` là điểm khởi đầu hợp lý cho dữ liệu lưu trò chơi trong nhiều nền tảng, nhưng **không được giả định cấu trúc thư mục vật lý và quyền truy cập giống Windows trên Android/iOS/WebGL**. WebGL hoạt động trong sandbox trình duyệt; khả năng lưu bền vững và đồng bộ dữ liệu ra storage phụ thuộc cơ chế filesystem/browser và cấu hình Unity. Mobile còn bị ảnh hưởng bởi lifecycle, permissions và OS có thể tạm dừng ứng dụng.

Không dùng `Application.dataPath` làm đường dẫn ghi save vì trên nhiều nền tảng nội dung build là read-only hoặc không phải thư mục dự án. Kiểm tra lỗi I/O, dung lượng trống, quyền và việc khôi phục dữ liệu bằng **build thật**.

Một conditional flag `UNITY_WEBGL` có thể dùng để loại API không được hỗ trợ, nhưng một cơ chế save/reconnect có nhiều khác biệt runtime vẫn cần **adapter/capability checks và test thực**. Không tuyên bố WebGL hoàn toàn không thể lưu: một số phương án lưu được hỗ trợ nhưng có giới hạn khác native disk.

### 7.3. Scene lifecycle, input, hiển thị và màn hình

- Điện thoại có safe area, notches, orientation và thao tác suspend/resume; thiết kế UI theo **kích thước/safe area thực tế** thay vì cho rằng “Android = màn hình 16:9”.
- PC có window resize, nhiều màn hình, tay cầm và màn hình cảm ứng; phát hiện input qua hệ thống input thực.
- Graphics feature và memory budget phải được đo ở **resolution/render scale thực**, không chỉ tên preset.
- Đối với dedicated server/headless builds (nếu dự án hỗ trợ), camera/UI/audio VFX nên có chính sách riêng; code gameplay vẫn phải hoạt động khi không có thiết bị hiển thị. Kiểm tra symbol/server subtarget theo Unity version.

Không nên lạm dụng `#if` để “đưa camera ra khỏi server” nếu có thể tổ chức thành **client presentation assembly/component** tách khỏi server gameplay; tách module thường dễ bảo trì hơn hàng trăm nhánh compile lồng nhau.

## 8. Kiểm thử conditional compilation không chỉ bằng Play Mode

Mục tiêu là **mỗi đường compile được chọn phải được build**, đồng thời mỗi đường cấu hình phải chạy đúng trên thiết bị.

### 8.1. Các lớp kiểm tra

1. **Static review:** kiểm tra imports/fields/type signatures/asmdef và plugin import settings; phát hiện `UnityEditor` trong runtime hoặc API native không được bảo vệ.
2. **Editor unit test:** xác nhận resolver/config mapping bằng input giả lập, test fallback và điều kiện thiếu asset. Điều này **chưa** xác nhận Android/iOS native plugin.
3. **Player build compilation:** build Windows, Android, iOS, WebGL (chỉ những target dự án thực sự hỗ trợ, có module build phù hợp) để mọi nhánh `#if` liên quan được compiler/linker kiểm tra.
4. **Smoke test Player:** khởi chạy scene, audio, input, save, camera, UI, plugin, shader và kiểm tra Console/Player log.
5. **Device capability test:** thử máy khác nhau trong cùng platform group, ví dụ Android thấp/cao; kiểm tra adaptive quality, touch/gamepad, bộ nhớ.
6. **Performance test:** Unity Profiler/Frame Debugger/GPU profiler, frame time p50/p95, CPU/GPU/GC, RAM/VRAM, battery/thermal trên thiết bị đích.
7. **Regression khi thay define/profile:** lặp những target/profile bị ảnh hưởng; không mặc định build Windows chứng minh iOS an toàn.

### 8.2. NUnit test cho logic chọn nhóm

`DeviceGroupResolverTests.cs` trong test assembly:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class DeviceGroupResolverTests
{
    [TestCase(RuntimePlatform.Android, DeviceGroup.Mobile)]
    [TestCase(RuntimePlatform.IPhonePlayer, DeviceGroup.Mobile)]
    [TestCase(RuntimePlatform.WindowsPlayer, DeviceGroup.Desktop)]
    [TestCase(RuntimePlatform.OSXPlayer, DeviceGroup.Desktop)]
    [TestCase(RuntimePlatform.WebGLPlayer, DeviceGroup.Browser)]
    [TestCase(RuntimePlatform.WindowsEditor, DeviceGroup.Other)]
    public void MapsRuntimePlatformToExpectedGroup(
        RuntimePlatform platform, DeviceGroup expected)
    {
        Assert.AreEqual(expected, DeviceGroupResolver.Resolve(platform));
    }
}
```

Test cố tình cho `RuntimePlatform.WindowsEditor` thành `Other`. Đó là tín hiệu nhắc **Editor Play Mode không phải Desktop Player**; nếu muốn preview desktop, dùng override rõ ràng hoặc default profile. Đừng “sửa” test bằng cách giả định `WindowsEditor == WindowsPlayer` trong mọi logic về tính năng hệ điều hành.

**Điều mà test này không chứng minh:** `#if UNITY_ANDROID` có biên dịch thành công trên Android hay không, Haptics có thực sự rung, GUI có đúng safe area, shader có hiển thị hoặc thiết bị có chạy được 60 FPS. Những vấn đề ấy bắt buộc **build và chạy ở target phù hợp**.

### 8.3. Checklist smoke test cho các target

| Target | Nhánh/config cần kiểm tra | Tình huống thường lỗi |
| --- | --- | --- |
| Editor Play Mode | `UNITY_EDITOR`, preview profile nếu có | Tưởng API native đã được thử nhưng thực tế dùng branch Editor |
| Windows Player | Standalone path, input PC, window resize | Plugin Android vẫn bị reference trong runtime |
| Android Player | Android branch, permissions, haptics, texture format | Native binding/architecture sai, build nhưng crash khi gọi |
| iOS Player | iOS branch, signing/native plugins, permissions | Không link được framework, AOT hoặc entitlement thiếu |
| WebGL Player | Browser branch, storage/input/lifecycle | Code không tương thích browser, shader/graphics API khác |
| Server build nếu hỗ trợ | Gameplay độc lập UI/camera/audio presentation | Logic phụ thuộc `Camera.main` hoặc scene client |

Mọi mục cần **kịch bản định nghĩa được**, không chỉ ghi “chạy tốt”. Ví dụ Android: mở scene, tương tác nút haptic, tắt rung local, lưu/đọc save, bật/tắt ứng dụng, đổi input từ touch sang gamepad, chạy trận đông VFX và kiểm tra p95.

## 9. Những lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Play Mode không lỗi, Android build báo type UnityEditor | `using`/field Editor API nằm trong runtime assembly | Chuyển file sang Editor-only hoặc bọc toàn bộ reference thích hợp |
| Code Android compile nhưng crash trong Editor khi gọi JNI | `UNITY_ANDROID` được dùng mà thiếu chặn Editor | Dùng `UNITY_ANDROID && !UNITY_EDITOR` hoặc adapter đúng môi trường |
| Branch iOS chưa bao giờ được kiểm thử | Team chỉ chọn Android target trong Editor | Build iOS thật ở môi trường hỗ trợ và test thiết bị |
| Asset profile khác nhau nhưng máy vẫn dùng cùng cấu hình | Script không gán đúng reference hoặc bị một script khác ghi đè | Log profile selected, kiểm tra bootstrap ownership và thứ tự apply |
| Đặt 60 FPS nhưng Player chỉ chạy 30 | VSync, refresh rate, thermal/CPU/GPU, OS | Profile frame timing và đọc cấu hình áp dụng thực tế |
| Input cảm ứng không hoạt động trên laptop touch | Gắn `UNITY_ANDROID` với chức năng touch | Dựa vào thiết bị input/capabilities thay vì platform name |
| Shader hồng trên WebGL nhưng Editor đúng | Shader/API/variant stripping không tương thích | Kiểm tra WebGL Player, graphics settings và shader pipeline |
| Save chạy trên PC nhưng lỗi mobile/browser | Giả định filesystem desktop và quyền truy cập | Dùng path/API phù hợp, handle I/O và test sandbox |
| Code được bảo vệ `#if` nhưng vẫn lỗi linker | Native plugin import/platform/architecture không phù hợp | Kiểm tra Plugin Inspector và target build settings |
| Build không có tính năng dù package đã cài | Define constraints/asmdef references thiếu | Cấu hình Version Defines, references và package scope |
| Editor không thể giả lập hành vi mobile chính xác | Preview chỉ đổi biến runtime, không đổi OS/GPU | Luôn thử Development/Release Player trên thiết bị |
| Thay nhiều symbol rồi không biết bản nào chạy | Build profiles thiếu ghi log/version | Lưu build manifest, defines, package versions và test matrix |

## 10. Bài thực hành: một project, ba mục tiêu phát hành

### 10.1. Bối cảnh và dữ kiện

Game Unity `SkyHarbor` có các scene `MainMenu`, `Harbor` và `BossArena`; dùng prefab enemy, Input System, UI Toolkit hoặc uGUI theo lựa chọn dự án, âm thanh và save game. Team muốn hỗ trợ **Windows Player, Android Player và WebGL Player**. Chính sách thử nghiệm ban đầu:

| Đích | Mục tiêu FPS | Cấu hình ban đầu | Ràng buộc |
| --- | --- | --- | --- |
| Windows Player | 60 | DesktopProfile, nhiều hiệu ứng trang trí | Có thể dùng bàn phím, chuột, tay cầm |
| Android Player | 30 ở máy thấp, 60 ở máy cao | MobileProfile, VFX nhẹ hơn khi cần | Cảm ứng hoặc gamepad; một số máy không có haptics |
| WebGL Player | 30 theo cấu hình sản phẩm | BrowserProfile, tránh API/native plugin không hỗ trợ | Sandbox trình duyệt, đa tỉ lệ màn hình |
| Unity Editor | Dùng preview để test config | Không đại diện Player | Cần xác nhận `UNITY_EDITOR` |

Các giá trị FPS chỉ là **mục tiêu của bài tập**, không phải lời hứa mọi thiết bị sẽ đạt.

Team hiện gặp các lỗi:

- Một script gameplay có `using UnityEditor;` và dùng `AssetDatabase` để load enemy prefab khi runtime.
- Code dùng `#if UNITY_ANDROID` rồi gọi một Android Java service trực tiếp trong `Awake()`, nhưng Editor đang chọn Android target.
- Một MonoBehaviour đặt `QualitySettings.vSyncCount = 1`, một script khác luôn đặt `Application.targetFrameRate = 30`, không có owner cấu hình.
- UI chỉ bật touch controls bằng `#if UNITY_ANDROID`, làm PC cảm ứng không có cách thao tác, còn Android gắn gamepad vẫn bị ép giao diện touch.
- Hệ thống save ghi vào đường dẫn tương đối `Assets/Saves/slot1.json`, chưa kiểm thử sandbox.
- `MobileProfile` tắt cả GameObject chứa **VFX trang trí và collider của bẫy**, khiến máy thấp không phát hiện va chạm.

**Yêu cầu:**

1. Phân loại sáu lỗi trên thành lỗi **compile-time**, **runtime capability/policy**, **asset/configuration** hoặc **filesystem/gameplay correctness**. Nêu cách sửa ngắn gọn.
2. Viết một đoạn `#if` có fallback để chỉ gọi `Handheld.Vibrate()` trong Android/iOS Player; giải thích vì sao cần `!UNITY_EDITOR`.
3. Thiết kế bố cục folder/asmdef: `Game.Runtime`, Editor tool và Android-specific integration; chỉ rõ hướng references.
4. Thiết kế `ScriptableObject` profiles và một bootstrap duy nhất cho policy target FPS/VFX; làm sao giữ feedback bắt buộc của bẫy?
5. Nêu lý do unit test `DeviceGroupResolver` không thay thế việc build Windows/Android/WebGL.
6. Thiết kế checklist ít nhất tám bước để kiểm tra ba Player targets, bao gồm build compile, input, UI, audio, save, đồ họa, FPS và scene lifecycle.

### 10.2. Tự đối chiếu

**Câu 1.** `UnityEditor` trong runtime là **compile-time dependency sai**: chuyển sang Editor-only assembly, để Player dùng serialized prefab reference hoặc content loading runtime phù hợp. Native Android trong Editor cần guard `UNITY_ANDROID && !UNITY_EDITOR` và adapter. Hai script cùng thay frame policy là **xung đột ownership/config**; gom vào một bootstrap và kiểm tra `vSyncCount` theo platform. Touch control phải dựa vào input device và user preferences, không chỉ compile target. Save path tương đối vào `Assets/` không phù hợp Player: dùng `Application.persistentDataPath` và chính sách I/O theo platform. VFX chứa collider làm ảnh hưởng gameplay: tách collider/gameplay feedback khỏi cosmetic roots.

**Câu 2.** Ví dụ `#if (UNITY_ANDROID || UNITY_IOS) && !UNITY_EDITOR` bao quanh `Handheld.Vibrate();`, với nhánh else không làm gì. `!UNITY_EDITOR` tránh chạy native/player-only behavior trong Play Mode khi Editor đang nhắm mobile; vẫn cần capability và user setting ở runtime.

**Câu 3.** `Game.Runtime` chứa interface, gameplay, config và loader data; `Game.Platform.Editor` (Editor-only) tham chiếu runtime; `Game.Platform.Android` (Android-only) tham chiếu runtime. `Game.Runtime` không tham chiếu ngược về hai assembly platform/editor. Native plugins có import settings riêng.

**Câu 4.** Dùng `DesktopProfile`, `MobileProfile`, `BrowserProfile` và fallback. Một bootstrap lấy `Application.platform`/`SystemInfo`, chọn profile và ghi `QualitySettings`/`Application.targetFrameRate` theo policy rõ. Chỉ tắt các GameObject hiệu ứng **thuần trang trí**; collider và thông tin nhận biết bẫy phải vẫn hoạt động/đọc được.

**Câu 5.** Unit test mapping chứng minh branch của một hàm với input giả, **không biên dịch các symbol của target khác**, không link native plugin, không kiểm tra graphics API, permissions, sandbox, performance hay lifecycle trên OS thực. Phải build và chạy từng Player target trong ma trận hỗ trợ.

**Câu 6.** Ví dụ: (a) compile Windows/Android/WebGL và rà asmdef/plugin; (b) kiểm tra không còn UnityEditor runtime; (c) Player mở các scene đúng; (d) input keyboard/touch/gamepad theo thiết bị; (e) UI safe area/aspect ratio và focus; (f) audio feedback/haptics không crash; (g) save/load theo persistent path, xử lý lỗi I/O; (h) shader/texture/alpha và VFX; (i) đo p50/p95 frame time trên thiết bị đích; (j) test pause/resume, scene unload, memory và crash logs.

### 10.3. Tiêu chí hoàn thành

- Phân biệt rõ **conditional compilation**, **runtime platform checks** và **ScriptableObject/build configuration**.
- Dùng đúng `UNITY_EDITOR`, `UNITY_ANDROID`, `UNITY_IOS`, `UNITY_WEBGL` và các symbol standalone trong phạm vi phù hợp.
- Không để API Editor/native platform sai lọt vào Player khác; hiểu tác động của asmdef, custom symbols và plugin import settings.
- Thiết kế một chính sách config có ownership rõ, phát hiện khả năng GPU/input trên thiết bị thay vì dựa duy nhất vào tên OS.
- Dùng Unity Profiler/Player logs và build thật để kiểm tra cả mã, nội dung và frame time trên các target.
- Bảo đảm tối ưu theo platform không làm sai gameplay, mất dữ liệu lưu hoặc tạo lỗi UI/âm thanh.

**Kết quả cần đạt:** người học áp dụng được conditional compilation trong Unity C# để cô lập code phụ thuộc Editor và hệ điều hành, tổ chức assembly/feature flags đúng giới hạn, triển khai cấu hình runtime theo nhóm thiết bị và khả năng phần cứng bằng ScriptableObject, đồng thời kiểm chứng sự tương thích, tính đúng gameplay và hiệu năng của từng Player build trên thiết bị đích.
