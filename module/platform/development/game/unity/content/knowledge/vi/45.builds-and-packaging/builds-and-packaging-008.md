# Xử lý plugin native, kiến trúc CPU và thư viện theo nền tảng trong Unity

Một trò chơi Unity chạy đúng trong **Editor Windows x64**, nhưng khi chuyển sang **Android ARM64** thì gọi SDK nhận diện thiết bị báo `DllNotFoundException`. Bản iOS lại báo thiếu symbol khi liên kết Xcode, còn bản Windows của người chơi báo thiếu một DLL dù `nativebridge.dll` đã nằm cạnh ứng dụng. Đây là những lỗi điển hình của **plugin native**: mỗi hệ điều hành có cơ chế nạp thư viện, CPU architecture, **ABI (Application Binary Interface)**, dependency và công cụ đóng gói khác nhau. Một file `.dll` chạy được trên PC không thể đơn giản đổi đuôi thành `.so` để chạy trên điện thoại.

Bài thuộc chương **Build và đóng gói** trong module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, quản lý Scene, GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ta thiết kế giao diện native C ABI nhỏ, cấu hình plugin importer, lựa chọn đúng binary theo nền tảng, xử lý dependencies, dựng ma trận build và kiểm tra lỗi trên **Player thực**, không chỉ trên Editor. Mọi ví dụ file C/C++/C# được trình bày **bên trong Markdown**; bài không yêu cầu tạo thư viện bên ngoài ngay trong bước biên soạn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **managed assembly**, **native library**, **Android Java/AAR plugin** và mã JavaScript dành cho WebGL.
2. Giải thích quan hệ giữa **OS – CPU architecture – ABI – scripting backend – plugin binary**.
3. Chọn file `.dll`/`.so`/`.a`/`.framework`/`.xcframework`/`.bundle`/`.aar`/`.jslib` theo target.
4. Dùng **Plugin Inspector** để chỉ định platform/CPU đúng và tránh đóng gói binary sai.
5. Thiết kế P/Invoke qua `[DllImport]` với **C ABI, symbol export, calling convention và kiểu dữ liệu cố định**.
6. Xử lý lỗi `DllNotFoundException`, `EntryPointNotFoundException`, `BadImageFormatException`, lỗi linker, thiếu dependency và thư viện sai kiến trúc.
7. Hiểu khác biệt **IL2CPP AOT** và **Mono JIT** liên quan native interop, code stripping và callback.
8. Xây được **build/smoke-test matrix** cho Windows, Android, iOS, macOS, Linux và WebGL, cùng bài thực hành có đáp án.

## 2. Phân loại plugin trước khi chọn cách tích hợp

| Loại | Ví dụ nội dung | Unity xử lý chủ yếu bằng | Rủi ro đặc trưng |
| --- | --- | --- | --- |
| **Managed .NET assembly** | `GameplaySDK.dll` chứa IL/C#, tham chiếu Unity API. | CLR/Mono hoặc IL2CPP chuyển managed code sang native khi build. | API compatibility, AOT, managed stripping, reflection. |
| **Native dynamic library** | `nativebridge.dll` (Windows), `libnativebridge.so` (Android/Linux), `libnativebridge.dylib` (macOS). | OS loader + P/Invoke, ABI và dependencies. | CPU/OS sai, symbol không export, dependency không tìm thấy. |
| **Native static library** | `libnativebridge.a` trong hệ Apple toolchain. | Linker kết hợp vào binary lúc build. | Lỗi liên kết, duplicate symbols, thiếu architecture slice. |
| **Apple framework / XCFramework** | `SomeSDK.framework` hoặc `SomeSDK.xcframework`. | Xcode linker/embedding/signing theo cấu hình plugin và SDK. | Framework chưa link/embedded, slice sai, signing/privacy metadata. |
| **Android Java plugin** | `sdk.aar` hoặc `sdk.jar`. | Gradle/Android runtime, `AndroidJavaObject`/JNI khi cần. | Manifest merge, duplicate classes, minSdk, Maven dependencies, R8 rules. |
| **Android JNI library** | `libnativebridge.so` trong ABI folder. | Android linker/loader + P/Invoke hoặc JNI. | Không có `arm64-v8a`, thiếu transitive `.so`, JNI signature sai. |
| **WebGL JavaScript plugin** | `.jslib` xuất các hàm vào build WebGL. | Toolchain WebGL/Emscripten + browser. | Không thể nạp desktop `.dll`/`.so` thông thường, browser limitations. |

**Managed `.dll` và native `.dll` không đồng nghĩa.** Tên đuôi giống nhau trên Windows nhưng cấu trúc và cách chạy khác: managed assembly có IL và metadata .NET; native DLL chứa machine code cho CPU/OS tương ứng. Đặt một native DLL vào `Assets/Plugins` không biến nó thành managed assembly tương thích mọi nền tảng.

### 2.1. Những lớp phải khớp

~~~text
Unity C# / MonoBehaviour
         |
         v
Interop layer: DllImport / JNI / JavaScript bridge
         |
         v
Native exported ABI: function name, argument layout,
calling convention, integer/pointer sizes, memory ownership
         |
         v
Binary: PE (.dll), ELF (.so), Mach-O (.a/.dylib/framework)
         |
         v
CPU: x86, x86_64, ARMv7, ARM64, ...
         |
         v
OS loader + SDK/runtime libraries + sandbox/signing
~~~

Ví dụ **Android ARM64** chạy mã machine code AArch64 trong ELF `.so` thuộc ABI `arm64-v8a`; file Windows x64 cũng chạy CPU 64-bit nhưng có định dạng **PE/COFF và API Windows**, không tương thích Android. **64-bit** không đồng nghĩa **cùng kiến trúc**, và cùng kiến trúc ARM64 cũng không có nghĩa iOS Mach-O có thể chạy trên Android ELF.

### 2.2. Định nghĩa ABI theo góc nhìn người tích hợp

Một hợp đồng ABI phải trả lời:

- Tên hàm export chính xác là gì, có bị **C++ name mangling** không?
- Calling convention (ví dụ `cdecl`) là gì?
- `int32_t` có map với `int` 32-bit C# không; `size_t` và pointer thay đổi ra sao khi chuyển 32/64-bit?
- String là UTF-8, UTF-16 hay buffer khác; bên nào cấp phát và giải phóng?
- Array có length riêng không; struct có alignment/packing ra sao?
- Thư viện có yêu cầu main thread, callback thread hay đồng bộ riêng?
- Version ABI có thay đổi giữa hai bản native SDK và mã C# không?

Các lỗi từ câu trả lời sai có thể là **crash native hoặc dữ liệu rác**, không nhất thiết có exception rõ ràng để catch.

## 3. Ma trận nền tảng và kiến trúc CPU

| Target | Kiểu binary phổ biến | Kiến trúc thường gặp | Cách đóng gói/kiểm tra |
| --- | --- | --- | --- |
| **Windows Standalone** | `nativebridge.dll` | x86_64; x86 nếu build/Unity version hỗ trợ. | Plugin Inspector cho Windows + CPU phù hợp, phụ thuộc VC++ runtime. |
| **Linux Standalone** | `libnativebridge.so` | x86_64 (các kiến trúc khác tùy target/version). | ELF tương ứng, dependencies và search path. |
| **macOS Standalone** | `libnativebridge.dylib` hoặc `.bundle`/framework. | x86_64, ARM64, universal binary theo cấu hình. | Mach-O slices, framework embedding, ký mã khi phân phối. |
| **Android** | `libnativebridge.so`, có thể bên trong `.aar`. | `arm64-v8a`; `armeabi-v7a`/x86_64 chỉ khi target và SDK hỗ trợ. | AAB/APK đúng ABI, jniLibs, Gradle dependencies. |
| **iOS/iPadOS** | `.a`, `.framework`, `.xcframework`. | ARM64 cho thiết bị; simulator có slices khác. | Xcode linker, static/dynamic linkage, ký và embed. |
| **WebGL** | `.jslib`, mã WebAssembly có pipeline riêng. | WASM/browser target, **không chạy OS-native binary**. | WebGL plugin/import/build tương thích browser. |
| **Console/XR** | SDK native đã được phê duyệt cho target. | Kiến trúc/ABI riêng theo nền tảng. | Theo vendor SDK, Unity support và certification. |

Đây là ma trận **định hướng**, không phải cam kết rằng mọi phiên bản Unity cho phép build mọi kiến trúc trên mọi OS. Trong Unity, danh sách **Target Architectures** và điều kiện package SDK có thể khác theo Unity release, loại bản build, IL2CPP/Mono và nền tảng.

### 3.1. Android: `arm64-v8a` khác `armeabi-v7a`

| ABI Android | Đặc điểm | Điều cần chú ý |
| --- | --- | --- |
| `arm64-v8a` | ARM 64-bit, nhiều thiết bị Android thực hiện đại. | Cần bản `.so` AArch64 tương ứng, không thay bằng ARMv7. |
| `armeabi-v7a` | ARM 32-bit, chỉ dùng nếu target Unity/SDK còn hỗ trợ. | Không gói riêng ARMv7 rồi kỳ vọng Player ARM64 load được. |
| `x86_64` | CPU x86 64-bit, một số emulator/thiết bị đặc thù. | Emulator x86_64 không tải thư viện chỉ có `arm64-v8a`. |

Trong Unity Android Player Settings/Build Profiles, cấu hình **target architecture** phải tương thích với native SDK. Nếu xuất **Android App Bundle (AAB)**, cơ chế phân phối có thể chỉ cung cấp native libraries thích hợp cho từng thiết bị; không suy rằng một AAB chứa mọi ABI giống APK universal. Ngược lại, việc thiếu `arm64-v8a` trong SDK có thể gây lỗi build/install hoặc runtime load trên thiết bị mục tiêu; không “đổi tên” một `armeabi-v7a/libfoo.so` sang `arm64-v8a`.

### 3.2. Apple Silicon, Intel và simulator không giống nhau

Một máy Mac Apple Silicon dùng **ARM64** và một máy Intel dùng **x86_64**, nhưng plugin macOS còn cần **OS/SDK linkage** đúng. Với iOS, binary ARM64 **dành cho thiết bị thật** không tự đáp ứng simulator; `.xcframework` có thể chứa riêng slices/device/simulator. Khi xuất Xcode project, kiểm **đúng SDK variant**, không chỉ thấy một dòng “arm64”.

### 3.3. Graphics API không quyết định native plugin ABI

**Direct3D11/Vulkan/Metal/OpenGL** quyết định đường đồ họa; **ARM64/x86_64** quyết định mã CPU của plugin. Có thể cùng Android ARM64 thử Vulkan rồi OpenGL ES mà **vẫn dùng cùng một `arm64-v8a/libnativebridge.so`**. Nếu SDK native có phần GPU/vendor-specific thì có yêu cầu riêng, nhưng đó là **điều kiện của SDK**, không phải quy tắc thay thế CPU ABI bằng tên Graphics API.

## 4. Plugin Inspector và vị trí thư viện trong Project

Trong Unity, chọn file plugin trong **Project window** để mở **Inspector**. Phần import settings có thể cho đặt **Any Platform**, **Editor**, **Standalone** và các target như **Android**, **iOS**; một số target có mục **CPU**, **OS** hoặc tùy chọn liên kết khác. Hãy ưu tiên cấu hình theo **file cụ thể** và xác nhận các setting thật trên phiên bản Unity đang dùng.

### 4.1. Layout minh họa của một SDK

~~~text
Assets/
└── Plugins/
    ├── NativeBridge/
    │   ├── Runtime/
    │   │   └── NativeMathBridge.cs
    │   ├── Windows/
    │   │   └── x86_64/nativebridge.dll
    │   ├── Linux/
    │   │   └── x86_64/libnativebridge.so
    │   ├── macOS/
    │   │   └── libnativebridge.dylib (universal hoặc từng slice)
    │   ├── Android/
    │   │   ├── arm64-v8a/libnativebridge.so
    │   │   └── armeabi-v7a/libnativebridge.so (nếu hỗ trợ)
    │   ├── iOS/
    │   │   └── NativeBridge.xcframework
    │   └── WebGL/
    │       └── NativeBridge.jslib
    └── OptionalAndroidSdk/
        └── vendor-sdk.aar
~~~

Đây là **sơ đồ minh họa**, không phải yêu cầu mọi đường dẫn đó phải được Unity auto-detect đúng nếu không có settings. Nhiều plugin vendor sử dụng `Assets/Plugins/Android`, `Assets/Plugins/iOS`, `Plugins/x86_64` hoặc thư mục bên trong package UPM; **Plugin Inspector mới là nơi xác nhận phân phối target/CPU**.

### 4.2. Các bước cấu hình trên từng file

1. Chọn **nativebridge.dll x86_64**, bỏ `Any Platform` nếu nó khiến file lọt vào target sai; bật **Editor Windows x86_64** khi cần chạy trong Editor Windows, và Windows Standalone tương ứng.
2. Chọn bản Android `libnativebridge.so`, chỉ bật **Android** và **CPU/ABI** của file đó; với `.aar`, xác nhận cấu trúc `jni/<abi>/...` và metadata/plugin importer thích hợp.
3. Chọn file iOS `.a`/`.framework`/`.xcframework`, chỉ bật **iOS** và setting liên kết/embedding cần thiết theo SDK.
4. Chọn `.dylib`/`.bundle` macOS và `.so` Linux, bật đúng nền tảng/kiến trúc. Không coi cả ba là thư viện tương đương chỉ vì cùng tên hàm.
5. Chọn `.jslib`, chỉ bật **WebGL**; không gói Windows/Android native plugin vào WebGL.
6. Kiểm không có **hai bản cùng tên + cùng ABI** được đưa vào một Player gây duplicate library/symbol; SDK vendor package và bản copy thủ công thường trùng nhau.
7. Lưu setting, build **đúng target**, kiểm artifact tạo ra và chạy Player. Các quy tắc thư mục auto import không thay thế bước xác minh cuối.

**Cẩn thận với Editor:** Build Target đang chọn Android trong Editor Windows **không khiến process Editor biến thành ARM64 Android**. Nếu mã Editor muốn gọi native plugin, nó cần **binary tương thích máy Editor**; nếu không có, wrapper phải trả fallback/cảnh báo thay vì cố P/Invoke file Android.

## 5. Xây một giao diện native C ABI nhỏ, kiểm soát version

Ví dụ `NativeBridge` cung cấp hai hàm:

| C symbol | Ý nghĩa | Hợp đồng |
| --- | --- | --- |
| `GU_GetAbiVersion` | Trả version giao diện native. | Trả `1` cho phiên bản trong bài. |
| `GU_AddChecked` | Cộng hai số nguyên 32-bit có kiểm overflow. | Trả `0` thành công; `1` output pointer null; `2` overflow. |

Việc chọn tên có prefix `GU_` hạn chế đụng symbol của SDK khác trên các target liên kết static. Chúng ta dùng `int32_t` để ABI nhất quán; không truyền trực tiếp `std::string`, `std::vector`, exception C++ hay đối tượng Unity qua biên P/Invoke.

Tạo mã nguồn minh họa **`nativebridge.cpp`** trong dự án native của SDK. Đây là **ví dụ trình bày trong bài**, không phải yêu cầu tạo file mới ngoài cặp Markdown/YAML được giao:

~~~cpp
#include <cstdint>
#include <limits>

#if defined(_WIN32)
    #define GU_EXPORT extern "C" __declspec(dllexport)
    #define GU_CALL __cdecl
#else
    #define GU_EXPORT extern "C" __attribute__((visibility("default")))
    #define GU_CALL
#endif

GU_EXPORT int32_t GU_CALL GU_GetAbiVersion()
{
    return 1;
}

GU_EXPORT int32_t GU_CALL GU_AddChecked(
    int32_t a, int32_t b, int32_t* output)
{
    if (output == nullptr)
        return 1;

    // Cộng bằng 64-bit trước để tránh overflow signed int32.
    const int64_t sum =
        static_cast<int64_t>(a) + static_cast<int64_t>(b);

    if (sum < std::numeric_limits<int32_t>::min() ||
        sum > std::numeric_limits<int32_t>::max())
    {
        *output = 0;
        return 2;
    }

    *output = static_cast<int32_t>(sum);
    return 0;
}
~~~

### 5.1. Lý do phải export C linkage

Nếu dùng một hàm C++ thông thường như `int GU_AddChecked(int, int, int*)`, compiler có thể đổi tên symbol để biểu diễn tham số/namespace (**name mangling**). `[DllImport(EntryPoint = "GU_AddChecked")]` khi đó có thể không tìm thấy tên mong đợi. `extern "C"` tạo tên C linkage; `GU_CALL` bảo đảm calling convention cụ thể trên Windows. Symbol vẫn phải được **export và còn tồn tại trong binary sau khi linker tối ưu**, nhất là với static library.

**Version ABI không phải version game.** Có thể game build 1.8 vẫn gọi native ABI 1; khi thay chữ ký hàm hoặc layout struct, tăng version/giao diện mới có chính sách tương thích. Không để code C# và thư viện native đến từ **hai bản SDK khác nhau** chỉ vì tên file giống nhau.

### 5.2. Những kiểu cần tránh trong ABI ban đầu

| Kiểu native | Rủi ro | Phương án an toàn hơn |
| --- | --- | --- |
| `long` | Có thể rộng 32 bit trên Windows và 64 bit trên một số ABI khác. | Dùng `int32_t`/`int64_t` nếu yêu cầu chiều rộng cố định. |
| `size_t`, `void*` | Kích thước phụ thuộc 32/64-bit. | Bên C# dùng `UIntPtr`/`IntPtr`, không ép vào `int`. |
| `bool` native | Kích thước và marshaling C++/C# có thể khác. | Trả `int32_t` với 0/1 và định nghĩa rõ. |
| `std::string`/`std::vector` | C++ ABI/allocator phụ thuộc toolchain. | Buffer bytes + length + encoding UTF-8 được ghi trong contract. |
| Con trỏ tới buffer nội bộ | Không rõ vòng đời/memory owner. | Có hàm copy buffer hoặc release API minh bạch. |
| Struct hỗn hợp | Padding, alignment và packing khác. | `StructLayout(LayoutKind.Sequential)` và layout test trên từng target. |
| Hàm C++ ném exception xuyên ABI | Exception handling giữa runtime khác nhau. | Bắt exception phía native, trả status code + thông báo có giới hạn. |

Nếu sau này phải nhận callback từ native sang C#, hãy định nghĩa calling convention, lưu delegate khỏi bị GC thu hồi và dùng cơ chế AOT callback phù hợp IL2CPP (ví dụ `MonoPInvokeCallback` khi cần). **Không gọi UnityEngine GameObject/Transform tùy ý từ native worker thread**; marshal event về Unity main thread.

## 6. C#: P/Invoke wrapper tránh gọi sai nền tảng

Unity thường gọi C ABI qua `System.Runtime.InteropServices.DllImportAttribute`. Một **tên thư viện logic** `nativebridge` có thể được loader ánh xạ sang `nativebridge.dll` trên Windows hoặc `libnativebridge.so` trên Android/Linux. Với thư viện **static được link vào app iOS**, cách dùng phổ biến là `__Internal`. Chi tiết tìm thư viện và cách đặt tên phải kiểm theo Unity/OS/SDK version.

Tạo `NativeMathBridge.cs` trong mã Unity runtime. Ví dụ **cố ý trả Unavailable trong Editor** để không đòi phải cài sẵn native binary tương ứng OS của máy dev; chỉ Player thực trên target được hỗ trợ mới gọi plugin. Điều này giúp kiểm API contract độc lập trước khi kiểm native loader:

~~~csharp
using System;
using System.Runtime.InteropServices;

public enum NativeAddStatus
{
    Ok = 0,
    NullOutput = 1,
    Overflow = 2,
    AbiMismatch = 10,
    Unavailable = 11,
    LoadFailure = 12
}

public static class NativeMathBridge
{
    private const int ExpectedAbiVersion = 1;

#if UNITY_IOS && !UNITY_EDITOR
    private const string NativeLibrary = "__Internal";
#elif !UNITY_EDITOR && (UNITY_ANDROID || UNITY_STANDALONE_WIN || UNITY_STANDALONE_OSX || UNITY_STANDALONE_LINUX)
    private const string NativeLibrary = "nativebridge";
#endif

#if !UNITY_EDITOR && (UNITY_IOS || UNITY_ANDROID || UNITY_STANDALONE_WIN || UNITY_STANDALONE_OSX || UNITY_STANDALONE_LINUX)
    [DllImport(NativeLibrary,
        EntryPoint = "GU_GetAbiVersion",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int GetNativeAbiVersion();

    [DllImport(NativeLibrary,
        EntryPoint = "GU_AddChecked",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int AddNative(
        int a, int b, out int result);
#endif

    public static NativeAddStatus TryAdd(
        int a, int b, out int result)
    {
        result = 0;

#if !UNITY_EDITOR && (UNITY_IOS || UNITY_ANDROID || UNITY_STANDALONE_WIN || UNITY_STANDALONE_OSX || UNITY_STANDALONE_LINUX)
        try
        {
            if (GetNativeAbiVersion() != ExpectedAbiVersion)
                return NativeAddStatus.AbiMismatch;

            int code = AddNative(a, b, out result);

            if (code == 0)
                return NativeAddStatus.Ok;

            result = 0;
            if (code == 1)
                return NativeAddStatus.NullOutput;
            if (code == 2)
                return NativeAddStatus.Overflow;

            return NativeAddStatus.LoadFailure;
        }
        catch (DllNotFoundException)
        {
            return NativeAddStatus.LoadFailure;
        }
        catch (EntryPointNotFoundException)
        {
            return NativeAddStatus.LoadFailure;
        }
        catch (BadImageFormatException)
        {
            return NativeAddStatus.LoadFailure;
        }
#else
        return NativeAddStatus.Unavailable;
#endif
    }
}
~~~

### 6.1. Cách đọc wrapper đúng

- `UNITY_IOS && !UNITY_EDITOR` dùng `[DllImport("__Internal")]` cho symbol **đã được link vào Player iOS**. Nếu SDK là framework động, packaging/linking và cách tìm library có thể cần hướng dẫn riêng của vendor.
- Các build Android/Windows/macOS/Linux dùng tên logic `nativebridge`, không cố viết đường dẫn đầy đủ tới folder ABI vào `DllImport`.
- `#if !UNITY_EDITOR` tránh gọi một plugin Android khi đang Play Mode trên PC; Editor được test qua **policy mock**, không phải binary production.
- `ExpectedAbiVersion` chặn trường hợp **managed wrapper** và thư viện không cùng ABI version, ngay cả khi loader tìm được hai symbol.
- `out int` tương ứng `int32_t* output`: native sẽ ghi 4 byte vào vùng hợp lệ do interop tạo; không dùng `out long` trên một số target rồi làm hỏng bộ nhớ.
- Các `catch` chỉ giúp xử lý **một số lỗi load/bind**. Nếu native viết sai pointer, access violation hoặc bị OS kill, Unity C# **không bảo đảm có thể bắt exception rồi tiếp tục chạy**.

**Không coi catch là phương án fallback toàn diện.** Nếu plugin là dịch vụ bắt buộc để khởi động, hiển thị một thông báo “thiết bị/bản build không tương thích” và dừng tính năng liên quan. Nếu chỉ là tối ưu hóa tùy chọn, có thể dùng thuật toán managed thay thế **sau khi đã xác minh tính đúng**. Đừng giả vờ `Ok` khi native load thất bại.

### 6.2. Đoạn mã runtime smoke một lần trên Player

Tạo `NativeBridgeSmoke.cs`, đặt trên Scene khởi động `PluginTestScene`:

~~~csharp
using UnityEngine;

public sealed class NativeBridgeSmoke : MonoBehaviour
{
    private void Start()
    {
        NativeAddStatus status =
            NativeMathBridge.TryAdd(19, 23, out int sum);

        if (status != NativeAddStatus.Ok || sum != 42)
        {
            Debug.LogError(
                "NativeBridge FAIL: " + status +
                ", returned=" + sum);
            return;
        }

        Debug.Log("NativeBridge PASS: 19 + 23 = 42");
    }
}
~~~

Đây là **smoke test trên Player**, không phải unit test của toolchain. Chạy trên đúng thiết bị mới xác nhận có binary, dependency, entry point và ABI hợp lệ. Trong Editor, wrapper trả `Unavailable` theo thiết kế, nên không chấm FAIL Editor như thể đó là lỗi Android. Không để marker `PASS` chỉ dựa vào việc GameObject được tạo; phải kiểm **status = Ok và sum = 42**.

## 7. Android: `.so`, `.aar`, JNI và Gradle dependencies

### 7.1. Binary native theo ABI

Một plugin Android dùng NDK có thể đóng gói như sau:

~~~text
vendor-sdk.aar
├── AndroidManifest.xml
├── classes.jar
├── jni/
│   ├── arm64-v8a/libnativebridge.so
│   └── armeabi-v7a/libnativebridge.so
└── ... metadata/resources của SDK ...
~~~

Hoặc Unity có thể import `.so` riêng, miễn Plugin Inspector và quá trình Gradle packaging đưa chúng tới **đúng ABI folder** trong APK/AAB. **Không đóng gói cùng một `libnativebridge.so` cho arm64-v8a hai lần** (một bản từ AAR và một bản copy bên ngoài) rồi giải quyết bằng cách chọn bừa `pickFirst`; cần loại bỏ duplicate có chủ đích để bảo đảm đúng version.

Nếu thư viện chứa JNI bridge, `Java/Kotlin` gọi các hàm `JNIEXPORT` theo tên/mapping phù hợp hoặc dùng `JNI_OnLoad`. Nếu C# gọi trực tiếp C ABI qua P/Invoke, lớp Java không bắt buộc cho chính hàm đó. Các SDK hoàn chỉnh thường có cả Java API lẫn native dependencies; hãy theo hướng dẫn của vendor.

### 7.2. Gọi Java API từ Unity là một lớp tích hợp khác

Ví dụ SDK đóng gói class Java `com.gameunity.device.DeviceApi` có static method `getSdkVersion()`:

~~~csharp
using UnityEngine;

public static class AndroidSdkVersionProbe
{
    public static string Read()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        using (var cls =
            new AndroidJavaClass("com.gameunity.device.DeviceApi"))
        {
            return cls.CallStatic<string>("getSdkVersion");
        }
#else
        return "Unavailable outside Android Player";
#endif
    }
}
~~~

Code này **chỉ hoạt động nếu class/method thực sự tồn tại trong AAR/JAR**; tên ở trên là ví dụ. Lỗi `AndroidJavaException` hoặc `ClassNotFoundException` cần kiểm nội dung APK/AAB, package name, R8/ProGuard và library dependencies, không sửa bằng cách gọi lại trong `Update`. Nếu plugin yêu cầu `Activity`/UI thread của Android, việc gọi SDK phải tuân hợp đồng thread đó; không thay bằng Unity main thread một cách tùy tiện.

### 7.3. Những điểm kiểm Gradle/Android

| Nguồn lỗi | Dấu hiệu | Hướng kiểm |
| --- | --- | --- |
| Thiếu `arm64-v8a` | Android ARM64 báo không tìm thấy native library. | Liệt kê `jni/<abi>` trong AAR và `lib/<abi>` trong APK đã build. |
| Trùng cùng tên `.so` | Gradle packaging conflict hoặc chạy sai phiên bản. | Gỡ bản duplicate, thống nhất vendor SDK version. |
| Thư viện transitive chưa đóng gói | `dlopen failed: library "...so" not found`. | Kiểm `DT_NEEDED` và mọi ABI của dependencies. |
| Duplicate Java classes | Gradle build fail. | Kiểm AAR/JAR và Maven dependencies, không giữ hai bản SDK. |
| `minSdkVersion` không phù hợp | Gradle/manifest merge error hoặc chạy lỗi runtime. | So minSdk/targetSdk theo Unity và SDK vendor. |
| R8/ProGuard bỏ class dùng reflection | Java class/method chỉ mất trong Release. | Dùng consumer rules/keep rules có chủ đích. |
| Manifest conflict | Android manifest merger fail. | Kiểm merged manifest, quyền và provider names. |
| Quyền Android missing | SDK báo permission denied. | Chỉ khai báo quyền thật sự cần, xử lý runtime permission đúng OS. |
| JNI signature sai | `UnsatisfiedLinkError`. | Kiểm tên hàm export/signature/JNI_OnLoad và mapping package. |

Không sửa Gradle templates tùy tiện chỉ để qua bước build mà bỏ qua nguyên nhân. **Custom Gradle Template**, AndroidX/Jetifier và plugin dependency resolver phụ thuộc Unity version; mỗi thay đổi cần được kiểm lại trên Player và môi trường CI.

## 8. iOS: liên kết static, framework và XCFramework

Ứng dụng iOS Unity thường được build qua **Xcode project**. Phần native iOS không thể xử lý bằng cách copy `nativebridge.dll` từ Windows. SDK có thể cung cấp:

- `libnativebridge.a`: static library liên kết khi build.
- `NativeBridge.framework`: framework có thể là **static** hoặc **dynamic**, tùy cách SDK đóng gói.
- `NativeBridge.xcframework`: container có thể chứa nhiều biến thể theo **platform, device/simulator và architecture**. Nó không tự bảo đảm biến thể cần dùng đã có.
- `.mm` hoặc `.m` source dùng Objective-C/Objective-C++ để làm lớp chuyển tiếp giữa API Apple/Swift và C ABI.

Với một **static plugin** được link trực tiếp vào ứng dụng, P/Invoke thường dùng:

~~~csharp
using System.Runtime.InteropServices;

public static class IosNativeExample
{
#if UNITY_IOS && !UNITY_EDITOR
    [DllImport("__Internal",
        EntryPoint = "GU_GetAbiVersion",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int GetAbiVersion();

    public static int ReadAbi() => GetAbiVersion();
#else
    public static int ReadAbi() => -1;
#endif
}
~~~

**Giới hạn:** `__Internal` chỉ tìm symbol đã được liên kết/hiển thị phù hợp trong Player iOS. Nếu SDK cung cấp **dynamic framework** cần load/link/embedding đặc thù, hãy dùng hướng dẫn chính thức của SDK và cấu hình Xcode/Unity tương ứng; không gán `__Internal` bừa cho mọi framework rồi mong hoạt động.

### 8.1. Kiểm thử hai vấn đề riêng: device và simulator

| Bản build | Architecture có thể thấy | Điều phải xác nhận |
| --- | --- | --- |
| **iOS device** | ARM64 | SDK có binary cho **iOS device arm64**, không chỉ simulator. |
| **iOS Simulator trên Apple Silicon** | ARM64 simulator | Slice phải là **iOS Simulator arm64**, không nhầm với iOS device arm64. |
| **iOS Simulator trên Intel Mac** | x86_64 simulator (nếu target hỗ trợ). | Có slice simulator tương ứng; version Xcode/Unity phù hợp. |

Trong `.xcframework`, hai thư viện đều có thể ghi “arm64” nhưng có **platform triples** khác nhau. Nếu linker báo đang build cho iOS device mà cố link binary dành cho simulator, cần thay đúng **slice SDK**, không chỉ xóa architecture khỏi Build Settings.

### 8.2. Lỗi Xcode thường gặp

| Thông báo điển hình | Nguyên nhân có thể | Kiểm và sửa |
| --- | --- | --- |
| `Undefined symbols for architecture arm64: _GU_AddChecked` | Hàm không export hoặc thư viện chưa được link, binary sai version. | Kiểm symbol, build target và static library/framework linkage. |
| `framework not found` | Search paths hoặc import/embedding sai. | Kiểm framework có trong Xcode project, target membership và đường dẫn. |
| `building for iOS, but linking ... iOS Simulator` | Sai platform slice. | Chọn đúng SDK variant của XCFramework. |
| `dyld: Library not loaded` | Dynamic framework không được embedded/đúng `@rpath`. | Kiểm Embed & Sign, runpath và signing theo vendor SDK. |
| App bị từ chối ký/notarization/entitlements | SDK/plugin có signing hoặc capability không hợp lệ. | Kiểm Xcode signing/capabilities và yêu cầu Apple/platform. |
| Chỉ Release/IL2CPP crash trong callback | Delegate bị thu hồi, signature/packing sai, native gọi sai thread. | Kiểm callback lifetime, AOT, marshal và native symbol/ABI. |

Các Unity version có thể sinh **UnityFramework target** và app target riêng trong Xcode; việc phải link framework vào target nào phụ thuộc SDK/dạng thư viện. Nếu vendor có post-process build script, kiểm script đang tác động đúng target và không thêm framework trùng. Không mở rộng editor build scripts ngoài phạm vi bài; chỉ sửa dự án theo chính sách của nhóm khi triển khai thực tế.

### 8.3. Plugin iOS có thể còn yêu cầu nhiều thứ hơn mã native

Một SDK dùng camera, microphone, tracking hoặc analytics có thể yêu cầu **Info.plist usage descriptions**, entitlements hoặc **privacy manifest** theo SDK/nền tảng/điều kiện phát hành hiện hành. Không tự thêm mọi quyền để tránh crash: chỉ xin đúng quyền cần thiết, giải thích cho người chơi và kiểm bản build tại thời điểm phát hành. Cần lưu ý code signing, background lifecycle và hạn chế của từng runtime; **plugin biên dịch thành công chưa chứng minh được phép gọi mọi API hệ điều hành**.

## 9. Windows, Linux và macOS: transitive dependencies và loader

### 9.1. Windows: DLL có mặt nhưng vẫn `DllNotFoundException`

Giả sử `nativebridge.dll` phụ thuộc `vendorcrypto.dll` và **Microsoft Visual C++ runtime**. Dù file `nativebridge.dll` đã được đóng gói, Windows loader vẫn có thể thất bại nếu thư viện con hoặc đúng runtime không tồn tại. Error ở Unity đôi khi chỉ nói **không tải được `nativebridge`**, không chỉ ra rõ tên thư viện phụ thuộc thiếu.

~~~text
Unity Player x86_64
    |
    +--> nativebridge.dll (PE x64)
             |
             +--> vendorcrypto.dll (PE x64)
             |
             +--> vcruntime...dll / OS runtime
~~~

**Hướng kiểm đúng thứ tự:**

1. Kiểm Unity Player đang chạy **x86_64 hay x86**, sau đó kiểm **PE Machine Type** của mọi DLL.
2. Kiểm tên DLL thực tế và Plugin Inspector Windows CPU. DLL x86 không load trong process x64.
3. Kiểm **dependencies của chính nativebridge.dll**, kể cả các thư viện phụ thuộc cấp tiếp theo.
4. Kiểm SDK cần Visual C++ runtime phiên bản phù hợp, và cách triển khai được cấp phép.
5. Kiểm exported symbols/calling convention: chỉ khi library đã nạp thành công mà symbol thiếu mới chuyển sang `EntryPointNotFoundException`.
6. Test **máy sạch** không có development SDK/runtime được cài sẵn, tránh “chạy trên máy lập trình” che lỗi dependency.

Một số công cụ Windows chuyên dụng có thể xem PE import table/exports, ví dụ **Visual Studio `dumpbin /headers`, `/dependents`, `/exports`** hoặc công cụ phân tích dependency hiện đại. Chỉ dùng nguồn binary tin cậy; không tải/copy các DLL hệ thống từ website không xác thực để “lấp file thiếu”.

### 9.2. Linux: ELF class, `DT_NEEDED` và runtime compatibility

Trên Linux, `.so` phải là **ELF đúng CPU/ABI**; các `DT_NEEDED` phải được giải quyết qua search path phù hợp. Một bản `libnativebridge.so` được build với phiên bản `glibc` mới hơn hệ thống người chơi có thể báo thiếu symbol version ngay cả khi architecture khớp.

Một vài lệnh chẩn đoán **để chạy trong môi trường kiểm thử của dự án** (không phải lệnh bắt buộc của bài viết):

~~~text
file libnativebridge.so
readelf -h libnativebridge.so
readelf -d libnativebridge.so
nm -D --defined-only libnativebridge.so
~~~

Đọc `Machine`, `ELFCLASS64`, `NEEDED`, `RPATH/RUNPATH` và symbol `GU_AddChecked`. Trong nhiều hệ thống, `$ORIGIN` ở runpath giúp tìm dependency được đóng gói cạnh plugin, nhưng cần xem security policy/loader của target. Không dùng `LD_LIBRARY_PATH` toàn hệ thống như giải pháp phát hành mặc định. **Không chạy `ldd` trên thư viện không tin cậy** vì một số trường hợp có rủi ro thực thi mã thông qua loader; ưu tiên phân tích tĩnh bằng `readelf`/`objdump`.

### 9.3. macOS: Mach-O slices, `@rpath` và ký mã

Với macOS, lỗi thường nằm ở kiến trúc khác nhau giữa **Intel x86_64** và **Apple Silicon ARM64**, hoặc ở cách tìm một `.dylib` phụ thuộc. Các lệnh kiểm phổ biến:

~~~text
lipo -info libnativebridge.dylib
otool -L libnativebridge.dylib
nm -gU libnativebridge.dylib
codesign --verify --verbose libnativebridge.dylib
~~~

Kiểm `@rpath`, `@loader_path` và dependencies; một `.bundle`/framework còn có yêu cầu embedding/signing riêng. Khi phân phối app đã **hardened runtime/notarized**, plugin native cũng cần tuân chính sách ký, entitlements và notarization phù hợp. Không tắt Gatekeeper/hardened runtime trên máy người chơi để che lỗi đóng gói.

### 9.4. Bảng phân biệt nhanh ba lỗi phổ biến

| Cảnh báo | Ý nghĩa điển hình | Kiểm trước |
| --- | --- | --- |
| `DllNotFoundException: nativebridge` | Loader không tìm/nạp được thư viện **hoặc dependency của nó**. | Platform import, file binary, CPU, transitive dependencies/search path. |
| `EntryPointNotFoundException: GU_AddChecked` | Thư viện nạp được nhưng tên/symbol export không thấy. | `extern "C"`, `EntryPoint`, mangling, visibility, version. |
| `BadImageFormatException` hoặc loader “wrong architecture” | Binary sai format/CPU/process bitness, hoặc không phải native library hợp lệ. | PE/ELF/Mach-O, x86/x64/ARM64, target output. |

Các lỗi có thể hiện thành **linker failure** khi build iOS hoặc **native crash** thay vì một exception C# cụ thể. Không lấy thông báo phổ biến này làm bằng chứng cuối cùng mà không đối chiếu **Player log + công cụ của OS**.

## 10. WebGL: `.jslib` không phải bản `.so` cho browser

WebGL Player chạy trong sandbox browser với WebAssembly/JavaScript toolchain. Browser **không load trực tiếp native Windows DLL, Android ELF `.so` hoặc iOS Mach-O library**. Nếu SDK chỉ phát hành các binary OS-native, cần **một implementation WebGL tương thích** hoặc tắt tính năng kèm fallback có giải thích rõ ràng.

Một plugin JavaScript nhỏ dành riêng cho WebGL có thể export `GU_AddBrowserInts`:

~~~javascript
mergeInto(LibraryManager.library, {
  GU_AddBrowserInts: function(a, b) {
    // Demo đơn giản cho số nhỏ đã được giới hạn.
    return (a + b) | 0;
  }
});
~~~

Mã C# gọi JavaScript function từ WebGL build:

~~~csharp
using System.Runtime.InteropServices;

public static class WebGlMathBridge
{
#if UNITY_WEBGL && !UNITY_EDITOR
    [DllImport("__Internal", EntryPoint = "GU_AddBrowserInts")]
    private static extern int AddInBrowser(int a, int b);
#endif

    public static bool TryAddSmallInts(
        int a, int b, out int result)
    {
        result = 0;

        // Giữ demo ở biên nhỏ; JS |0 có semantics 32-bit wrap.
        if (a < -1000 || a > 1000 ||
            b < -1000 || b > 1000)
            return false;

#if UNITY_WEBGL && !UNITY_EDITOR
        result = AddInBrowser(a, b);
        return true;
#else
        return false;
#endif
    }
}
~~~

**Không trộn semantics:** hàm `GU_AddBrowserInts` dùng `|0` và **không phải cùng ABI/overflow policy** với native `GU_AddChecked`; ví dụ giới hạn input để tránh nhập nhằng. Muốn tất cả target có cùng contract, hãy định nghĩa status/error behavior giống nhau và viết adapter riêng cho WebGL. API của `.jslib`, JavaScript glue code và WebAssembly memory access thay đổi theo Unity/Emscripten version; kiểm trong **WebGL Player trên browser** chứ không chỉ Editor.

Một số SDK có thể build **WebAssembly module** theo pipeline được Unity/WebGL hỗ trợ, nhưng điều đó không cho phép nạp tùy ý `.so` desktop. Ngoài ABI, browser có **CORS, threading/SIMD capabilities, file/storage và memory limits** riêng; đừng để plugin gọi Win32/AndroidJNI từ WebGL.

## 11. IL2CPP/AOT, managed stripping và native interop

Scripting backend quyết định đường biên dịch **managed C#**, nhưng **không tự biên dịch lại một DLL Windows native sang ARM64 Android**:

| Yếu tố | Ảnh hưởng tới plugin | Cách xác minh |
| --- | --- | --- |
| **Mono** | Thực thi managed code theo runtime hỗ trợ, có thể JIT trên một số target. | Kiểm .NET API compatibility và loader native của Editor/Player. |
| **IL2CPP AOT** | Chuyển managed IL thành C++/native cho platform, xử lý interop theo pipeline AOT. | Build target thực, test DllImport, callback và stripping. |
| **Managed code stripping** | Có thể loại class/method chỉ được tham chiếu gián tiếp bằng reflection/serialization. | Linker logs, `link.xml` hoặc preserve annotations có chọn lọc. |
| **Native linker stripping** | Có thể bỏ symbols/static object file không được xem là cần. | Kiểm exported C symbols, linker flags và cách link SDK. |
| **64-bit process** | Thay kích thước pointer và alignment. | `IntPtr.Size` cho pointer width, nhưng **không** nhận diện đầy đủ CPU/OS. |
| **Release/Development Build** | Optimization, strip, code signing, symbol availability có thể khác. | Test cả Development và Release trên Player target. |

### 11.1. Cạm bẫy AOT phổ biến

- **P/Invoke signature sai:** `C# long` là 64-bit, nhưng C/C++ `long` không nhất quán trên mọi ABI; dùng `int32_t`/`int64_t`.
- **Callback delegate:** native giữ function pointer lâu hơn lifetime của delegate, GC thu hồi hoặc AOT không có trampoline phù hợp. Giữ delegate ở field/static lifetime rõ; dùng `MonoPInvokeCallback` khi yêu cầu.
- **Generic/Reflection:** method chỉ gọi qua reflection có thể bị stripping/không được AOT tạo code cho một số closed generic cần thiết. Dùng preserve rules **tối thiểu** và test bản Release.
- **Thread affinity:** SDK native gọi callback ở thread riêng; không cập nhật GameObject trực tiếp trong callback đó.
- **Dữ liệu trả về:** unmanaged buffer/string cần owner và release API; không dùng `Marshal.PtrToStringAnsi` rồi mặc định mọi platform là UTF-8 nếu SDK chưa cam kết encoding.
- **Object handle:** không giữ `IntPtr` tới object native sau khi thư viện đã shutdown/unload hoặc scene/app lifecycle thay đổi.

**Không chữa mọi lỗi IL2CPP bằng cách tắt stripping toàn dự án.** Trước tiên xác định class/method thực sự bị loại, thêm `[Preserve]`/`link.xml` có phạm vi hẹp hoặc reference rõ, sau đó đo lại kích thước build và hành vi Player.

## 12. Kiểm quy tắc đóng gói trước khi chạy native library

Plugin Inspector và công cụ build phải kiểm **binary thật**. Tuy nhiên có thể thêm một **quy tắc đơn giản bằng C# thuần** để phát hiện cấu hình bất hợp lý ngay trong unit tests, chẳng hạn “Windows x64 nhưng lấy ELF” hoặc “WebGL nhưng lấy Android `.so`”.

Tạo `PluginArtifactPolicy.cs` trong một managed runtime assembly không phụ thuộc UnityEngine:

~~~csharp
public enum TargetPlatform
{
    Windows,
    Linux,
    MacOS,
    Android,
    IOS,
    WebGL
}

public enum CpuFamily
{
    X86_64,
    Arm64,
    Arm32,
    Wasm
}

public enum NativeArtifactKind
{
    PeDll,
    ElfSo,
    MachODylib,
    AppleStaticA,
    AppleXcframework,
    WebJslib
}

public static class PluginArtifactPolicy
{
    // Bộ quy tắc CHỈ dành cho các target mà bài thực hành
    // đang cấu hình, không thay thế tài liệu Unity/vendor SDK.
    public static bool IsFormatPlausible(
        TargetPlatform target,
        CpuFamily cpu,
        NativeArtifactKind kind)
    {
        switch (target)
        {
            case TargetPlatform.Windows:
                return cpu == CpuFamily.X86_64 &&
                    kind == NativeArtifactKind.PeDll;

            case TargetPlatform.Linux:
                return cpu == CpuFamily.X86_64 &&
                    kind == NativeArtifactKind.ElfSo;

            case TargetPlatform.MacOS:
                return
                    (cpu == CpuFamily.X86_64 ||
                     cpu == CpuFamily.Arm64) &&
                    kind == NativeArtifactKind.MachODylib;

            case TargetPlatform.Android:
                return
                    (cpu == CpuFamily.Arm64 ||
                     cpu == CpuFamily.Arm32 ||
                     cpu == CpuFamily.X86_64) &&
                    kind == NativeArtifactKind.ElfSo;

            case TargetPlatform.IOS:
                return cpu == CpuFamily.Arm64 &&
                    (kind == NativeArtifactKind.AppleStaticA ||
                     kind == NativeArtifactKind.AppleXcframework);

            case TargetPlatform.WebGL:
                return cpu == CpuFamily.Wasm &&
                    kind == NativeArtifactKind.WebJslib;

            default:
                return false;
        }
    }
}
~~~

**Không dùng `IsFormatPlausible == true` để khẳng định thư viện load được.** Nó chỉ so **metadata do người test nhập**; chưa mở file kiểm Machine Type, Xcode slice, symbol, ABI version, dependencies, signing, GPU hoặc runtime support. Với Android `.aar` là **container**, phải unpack để kiểm từng `.so` bên trong; vì thế `Aar` cố ý không xuất hiện như một CPU-specific native binary trong enum.

### 12.1. NUnit cho quy tắc target–binary

Tạo `PluginArtifactPolicyTests.cs` trong EditMode Test Assembly:

~~~csharp
using NUnit.Framework;

public sealed class PluginArtifactPolicyTests
{
    [Test]
    public void AndroidArm64_UsesElfSharedLibrary()
    {
        Assert.IsTrue(PluginArtifactPolicy.IsFormatPlausible(
            TargetPlatform.Android,
            CpuFamily.Arm64,
            NativeArtifactKind.ElfSo));
    }

    [Test]
    public void WindowsX64_CannotUseAndroidElf()
    {
        Assert.IsFalse(PluginArtifactPolicy.IsFormatPlausible(
            TargetPlatform.Windows,
            CpuFamily.X86_64,
            NativeArtifactKind.ElfSo));
    }

    [Test]
    public void IosDevice_RequiresAppleBinary()
    {
        Assert.IsTrue(PluginArtifactPolicy.IsFormatPlausible(
            TargetPlatform.IOS,
            CpuFamily.Arm64,
            NativeArtifactKind.AppleXcframework));

        Assert.IsFalse(PluginArtifactPolicy.IsFormatPlausible(
            TargetPlatform.IOS,
            CpuFamily.Arm64,
            NativeArtifactKind.PeDll));
    }

    [Test]
    public void WebGl_DoesNotLoadDesktopDll()
    {
        Assert.IsFalse(PluginArtifactPolicy.IsFormatPlausible(
            TargetPlatform.WebGL,
            CpuFamily.Wasm,
            NativeArtifactKind.PeDll));

        Assert.IsTrue(PluginArtifactPolicy.IsFormatPlausible(
            TargetPlatform.WebGL,
            CpuFamily.Wasm,
            NativeArtifactKind.WebJslib));
    }
}
~~~

**NUnit ở trên không nạp native plugin**. Nó chỉ khóa cách đội dự án phân loại package. Để chắc chắn SDK chạy, phải **build và thực thi `NativeBridgeSmoke` trên từng Player target**. Nếu project có cách đọc metadata binary/PluginImporter tự động, có thể mở rộng build validation theo đúng Unity Editor API của version đang dùng, nhưng không phụ thuộc một API giả định trong bài.

## 13. Quy trình build–kiểm artifact–chạy trên thiết bị

Quy trình chuẩn cho mỗi target:

~~~text
1. Chọn Unity version + package SDK version + build revision
                       |
                       v
2. Xác định target OS, CPU ABI, scripting backend
                       |
                       v
3. Kiểm binary native thực: format, arch, exported symbols,
   dependencies và chữ ký/giấy phép nếu liên quan
                       |
                       v
4. Cấu hình Plugin Inspector và target-specific dependencies
                       |
                       v
5. Build Player / Gradle APK-AAB / Xcode project / WebGL output
                       |
         +-------------+-------------+
         |                           |
      Build fail                  Build success
         |                           |
         v                           v
   Xem linker,                 Kiểm output package:
   Gradle/IL2CPP logs           đúng ABI và các dependency?
                                     |
                                     v
                        Chạy Player trên target thật
                                     |
                                     v
                       NativeBridgeSmoke: 19 + 23 = 42?
                                     |
                              +------+------+
                              |             |
                             PASS          FAIL
                              |             |
                       Chạy gameplay     Log và khoanh vùng
                       + performance     loader/symbol/ABI
~~~

### 13.1. Ma trận smoke tối thiểu

| Ca | Build/điều kiện | Binary bắt buộc | Kỳ vọng |
| --- | --- | --- | --- |
| **W1** | Windows Player x86_64 | PE x64 `nativebridge.dll` và dependencies. | `NativeBridge PASS: 19 + 23 = 42`. |
| **L1** | Linux Player x86_64 | ELF x86_64 `libnativebridge.so`. | Đúng symbol/dependency, smoke PASS. |
| **M1** | macOS Apple Silicon | Mach-O ARM64 slice, ký phù hợp. | Plugin load được và smoke PASS. |
| **M2** | macOS Intel nếu hỗ trợ | Mach-O x86_64 slice. | Không bị lỗi sai architecture. |
| **A1** | Android ARM64 Player/IL2CPP | `arm64-v8a/libnativebridge.so` hoặc AAR chứa đúng ABI. | Không `UnsatisfiedLinkError`, smoke PASS. |
| **A2** | Android emulator x86_64 **nếu product hỗ trợ** | `x86_64/libnativebridge.so`. | Không dùng nhầm ARM64 plugin. |
| **I1** | iOS device ARM64/Xcode | Library/framework có iOS-device ARM64 slice, đã link/signed. | Không undefined symbol, smoke PASS. |
| **I2** | iOS Simulator **nếu cần** | Đúng simulator slice theo máy. | Không link nhầm iOS-device slice. |
| **B1** | WebGL Player/browser | `.jslib` và wrapper WebGL riêng. | Test browser `GU_AddBrowserInts`; không thử nạp OS-native `.so`. |

Chỉ giữ những ca **được sản phẩm tuyên bố hỗ trợ**. Nếu game không hỗ trợ Linux hoặc iOS Simulator, không bắt buộc thêm build đó vào release gate. Tuy nhiên nếu SDK vendor quảng cáo đa nền tảng, mỗi target trong phạm vi sản phẩm phải có **binary và đường test riêng**, không dùng kết quả W1 để đánh dấu A1/I1 PASS.

### 13.2. Cần xem gì trong output?

| Artifact | Câu hỏi kiểm tra |
| --- | --- |
| **Windows Player** | Native DLL được đặt đúng chỗ do Unity đóng gói? Có transitive DLL và đúng bitness? |
| **Android APK/AAB** | Có `lib/<abi>/libnativebridge.so` (trong APK/split phù hợp) và AAR/JNI classes cần thiết? |
| **Xcode project/IPA** | Static lib/framework được link đúng target; dynamic framework embedded/signed; đúng device slice? |
| **macOS .app** | Có plugin và dependencies đúng architecture, code signing/notarization không bị phá? |
| **Linux Player** | Có ELF .so + dependencies tương thích môi trường runtime, không phụ thuộc máy build? |
| **WebGL build** | Plugin JS được compile/link vào WebAssembly/browser glue đúng version, không còn call tới OS-native library? |

Khi xem binary, sử dụng **công cụ SDK** thay vì suy theo tên file:

~~~text
Windows: dumpbin /headers, /dependents, /exports
Linux:   file, readelf -h/-d, nm -D
macOS:   lipo -info, otool -L, nm, codesign --verify
Android: unzip -l vendor-sdk.aar, inspect APK/AAB by Android tooling
iOS:     Xcode build log, linker diagnostics, XCFramework slice list
WebGL:   Browser DevTools/Player log + build output
~~~

Đây là danh sách công cụ tham khảo cho người triển khai, **không phải bằng chứng đã chạy chúng trong bài**. Việc thực thi phải tuân theo quyền của môi trường phát triển. Nếu SDK đóng gói dưới định dạng riêng, sử dụng công cụ được nhà cung cấp hỗ trợ.

### 13.3. Giữ kích thước build có kiểm soát

Giả sử hai bản Android native plugin có kích thước **chưa nén**:

| ABI | `libnativebridge.so` |
| --- | ---: |
| `arm64-v8a` | **5,8 MiB** |
| `armeabi-v7a` | **4,1 MiB** |

Một APK universal đóng gói cả hai có thể chứa tổng khoảng `5,8 + 4,1 = 9,9 MiB` **chỉ riêng dữ liệu hai file native trước nén**, chưa kể alignment, assets, resources và những thư viện phụ thuộc. Khi phân phối bằng AAB/ABI splits, thiết bị mục tiêu thường chỉ nhận phần ABI thích hợp, nhưng **không được** lấy 5,8 MiB làm kích thước tải về chính xác: compression, bundle metadata và delivery settings còn ảnh hưởng kết quả.

**Không bỏ ABI cần thiết chỉ để giảm MB** khi sản phẩm vẫn công bố hỗ trợ thiết bị đó. Ngược lại, không gửi mọi SDK CPU variant vào mọi build chỉ vì `Any Platform` giúp “build không báo lỗi”.

### 13.4. Quản lý phiên bản và nguồn gốc plugin

- Lưu SDK/vendor version, platform binary version, ABI version và giấy phép kèm theo.
- Chỉ nhận SDK từ **nguồn xác thực**, kiểm checksum/chữ ký của gói phát hành khi nhà cung cấp hỗ trợ.
- Không cho phép **DLL search path hijacking** bằng cách load library từ đường dẫn do người dùng nhập hoặc thư mục không đáng tin.
- Giữ các binaries của cùng một release đồng bộ; không trộn C# wrapper mới với Android `.so` cũ trong cache CI.
- Khi có bản SDK sửa lỗi bảo mật, rebuild và chạy lại ma trận Player mục tiêu; không chỉ cập nhật Editor .dll.
- Với script post-process Gradle/Xcode của vendor, quản lý version và review thay đổi; không để hai integration cùng sửa cấu hình theo cách khó truy vết.

## 14. Bài thực hành: SDK mở được Editor nhưng Android và iOS lỗi

### 14.1. Dữ kiện giả định

Team `ForestRunner` tích hợp SDK C++ `NativeBridge` để thực hiện một phép kiểm và sắp tới sẽ dùng API camera. Dự án Unity chọn **IL2CPP** cho các Player phát hành. Plugin đang có:

| Bản | Nội dung gói SDK được cung cấp |
| --- | --- |
| Windows | `nativebridge.dll` — **PE x86_64**, ABI version 1, export `GU_GetAbiVersion` và `GU_AddChecked`. |
| Android | `libnativebridge.so` chỉ có **armeabi-v7a**, ABI version 1. |
| iOS | `NativeBridge.xcframework` chỉ chứa **iOS Simulator arm64** slice, ABI version 1. |
| Linux | `libnativebridge.so` — ELF x86_64, ABI version 1. |
| macOS | Chưa có binary native. |
| WebGL | Chưa có `.jslib` hoặc implementation browser. |

SDK Windows còn phụ thuộc `vendorcrypto.dll` PE x64, nhưng file đó **chỉ có trên máy developer**, không nằm trong package phát hành.

Các triệu chứng trong buổi kiểm thử:

1. **Editor Windows** có đủ SDK DLL và chạy được demo native cũ.
2. **Windows Player trên máy QA sạch** báo `DllNotFoundException` cho `nativebridge`.
3. **Android Player ARM64** báo loader không tìm thấy thư viện native.
4. **iOS device ARM64** báo linker đang chọn thư viện dành cho simulator hoặc thiếu slice phù hợp.
5. Một developer đề xuất bật `Any Platform` cho tất cả plugin và đổi đuôi `nativebridge.dll` thành `libnativebridge.so` để “đủ file”.

### 14.2. Yêu cầu

1. Xác định lỗi nào do **dependency**, lỗi nào do **CPU ABI/platform slice**, lỗi nào do **cấu hình importer**.
2. Đưa ra danh sách SDK binaries cần yêu cầu vendor bổ sung cho **Android ARM64, iOS device và macOS** nếu game muốn phát hành ba target đó.
3. Chọn `DllImport`/`EntryPoint` phù hợp cho static iOS và dynamic Android/Windows; nêu lý do C ABI `extern "C"` quan trọng.
4. Giải thích vì sao bật `Any Platform` hoặc đổi đuôi file không chữa được architecture mismatch.
5. Kiểm dependency Windows `vendorcrypto.dll` và chỉ cách xác minh trên máy QA không cài development SDK.
6. Nếu Android chỉ hỗ trợ ARM64, có cần đưa bản ARMv7 vào release không? Giải thích theo cấu hình hỗ trợ thực của game.
7. Chạy `PluginArtifactPolicyTests` để kiểm format/CPU metadata; sau đó chạy `NativeBridgeSmoke` trên các Player đã đủ binary.
8. Nếu game cần WebGL, đề xuất đường thay thế cho SDK không có browser build.
9. Lập bảng trạng thái **BLOCKED / PASS / NOT TESTED** cho từng target sau các hành động sửa, không suy từ Editor.
10. Đánh giá kích thước dữ liệu hai Android plugin variants theo số liệu `5,8 MiB` và `4,1 MiB` ở mục 13 nếu dự án cần cả hai.

### 14.3. Đáp án tự đối chiếu

| Câu hỏi | Lời giải |
| --- | --- |
| Vì sao Windows Editor chạy nhưng Player QA không load? | Khả năng cao **thiếu transitive dependency `vendorcrypto.dll`**; kiểm loader/import table, runtime và đúng x64, không chỉ tìm `nativebridge.dll`. |
| Android có ARMv7 .so nhưng Player cần ARM64? | **Thiếu `arm64-v8a/libnativebridge.so`**; không thể tự đổi thư mục/đuôi để biến máy ARMv7 thành AArch64. |
| iOS có slice arm64 simulator; device ARM64 dùng được không? | **Không**; cần **iOS device ARM64 slice** phù hợp toolchain/SDK. |
| Mac Apple Silicon muốn build plugin native cần gì? | Mach-O **macOS ARM64** (và x86_64 nếu còn hỗ trợ Intel), không phải iOS device ARM64. |
| WebGL có thể dùng Windows DLL không? | **Không**; cần `.jslib`/WebAssembly-compatible implementation hoặc fallback/tắt tính năng. |
| Tại sao `DllImport("nativebridge")` trên Android? | Unity/Android loader thường tìm `libnativebridge.so` theo tên logic; phải có file đúng ABI trong Player. |
| Tại sao static iOS thường `DllImport("__Internal")`? | Hàm C export được **link vào binary iOS** và tra cứu từ symbol nội bộ, không load DLL Windows. |
| `DllNotFoundException` có chứng minh file chính không tồn tại không? | **Không**; có thể file chính có mặt nhưng một **dependency** hoặc architecture/loader vẫn lỗi. |
| Nếu `EntryPointNotFoundException`? | Kiểm **C ABI symbol export, mangling, version và chữ ký** sau khi thư viện load được. |
| Có nên bật `Any Platform` cho một native DLL x64? | **Không**, dễ đưa sai file vào Android/iOS hoặc target khác. |
| ARM64-only Android game có bắt buộc giữ ARMv7? | **Không**, nếu sản phẩm chính thức chỉ hỗ trợ ARM64 theo yêu cầu Unity/store/SDK tại thời điểm phát hành. |
| Hai binary Android 5,8 và 4,1 MiB tổng bao nhiêu? | **9,9 MiB trước nén** khi package chứa cả hai; thiết bị AAB split có thể không nhận cả hai. |
| NUnit policy PASS có xác nhận nạp thư viện thành công? | **Không**; cần Player smoke, output package và OS logs. |
| Native trả `GU_GetAbiVersion = 2` trong khi wrapper đòi 1? | Trả `AbiMismatch`; phải nâng contract tương thích hoặc dùng đúng SDK version, không cố gọi tiếp. |
| Máy QA hiện PASS mà phát hành macOS/WebGL được chưa? | **Chưa**; hai target không có implementation nên trạng thái **BLOCKED/NOT TESTED**. |

### 14.4. Một báo cáo sửa lỗi mẫu

~~~text
Scenario        : ForestRunner NativeBridge integration
Revision        : <build revision> / Unity + IL2CPP version
Editor Windows  : not release evidence
Windows x64     : BLOCKED - vendorcrypto.dll not packaged
Android ARM64   : BLOCKED - missing arm64-v8a libnativebridge.so
iOS Device      : BLOCKED - missing device ARM64 framework slice
macOS ARM64     : BLOCKED - no macOS native SDK
WebGL           : NOT TESTED - no compatible implementation
Native ABI      : expected version 1, GU_AddChecked expected
Smoke result    : record status and sum on actual Player
Owner           : SDK integrator + build engineer
Next validation : verify packages, rebuild Player, rerun matrix
~~~

Đây là **báo cáo giả định**, không phải kết quả đã chạy trên máy người dùng. Sau khi vendor bổ sung binary/dependency, đổi trạng thái từng target **chỉ khi build, output inspection và Player smoke đều thực sự PASS**.

## 15. Bảng xử lý lỗi nhanh trước khi hỏi nhà cung cấp SDK

| Triệu chứng | Kiểm bước đầu | Điều không nên làm |
| --- | --- | --- |
| Windows Player báo `DllNotFoundException` | Kiểm PE CPU, transitive DLL, Visual C++ runtime, Plugin Inspector và output. | Tải DLL ngẫu nhiên từ Internet hoặc copy System32 vào Project. |
| Android báo `dlopen failed` | Kiểm APK/AAB đúng `lib/<abi>`, dependency `DT_NEEDED` và `logcat`. | Đổi tên bản ARMv7 thành ARM64. |
| Android Gradle `duplicate .so` | Tìm SDK được import hai lần hoặc AAR trùng `jniLibs`. | Thêm `pickFirst` mù quáng để che việc chọn sai SDK. |
| iOS linker `undefined symbol` | Kiểm C symbol export, static link và target/slice của framework. | Chỉ sửa `[DllImport]` mà không xem Xcode linker log. |
| iOS device không link được framework arm64 | Xác nhận slice dành cho **device**, không phải simulator. | Coi mọi ARM64 slice tương đương. |
| macOS bị OS chặn library | Kiểm signing, hardened runtime, dependencies và `@rpath`. | Hướng dẫn người chơi tắt bảo vệ hệ điều hành. |
| Linux báo `GLIBC_... not found` | Kiểm build toolchain và glibc symbol version. | Copy thư viện glibc hệ thống tùy tiện vào thư mục app. |
| Library load nhưng `EntryPointNotFoundException` | Kiểm `extern "C"`, symbol export, EntryPoint và ABI version. | Tắt IL2CPP ngay mà chưa kiểm symbol. |
| Native call trả số rác/chạy crash | Kiểm calling convention, pointer/struct layout, thread và owner buffer. | Catch mọi exception rồi tiếp tục dùng dữ liệu hỏng. |
| Editor chạy, IL2CPP Release crash | Kiểm AOT callbacks, stripping, ABI và binary Release thật. | Tắt mọi stripping/safety check không có bằng chứng. |
| Plugin hoạt động ở Windows nhưng WebGL fail | Thiếu implementation browser/JS interop. | Import DLL Windows vào WebGL bằng `Any Platform`. |
| Một Scene chạy nhưng Scene khác crash lúc tắt SDK | Callback còn active, native handle đã free, shutdown sai thứ tự. | Reinitialize SDK mỗi frame hoặc bỏ hết cleanup. |
| Package mới “fix” lỗi cũ nhưng mất feature khác | SDK wrappers/binaries lệch version, Gradle/Pod dependencies thay. | Chỉ thay một `.so` trong release mà không chạy regression. |

### 15.1. Phân tầng khi điều tra

**Build không xong:** bắt đầu từ compiler, C# API compatibility, IL2CPP conversion, Gradle/Xcode linker và duplicate dependencies. Chưa tới giai đoạn chạy nên không chờ `NativeBridgeSmoke` để giải thích lỗi build.

**Build xong nhưng app không mở:** kiểm OS loader, package ABI, dynamic frameworks, signing, startup initialization và native crash log. Nếu SDK tự chạy `JNI_OnLoad`/static initializer lúc startup, lỗi có thể xuất hiện **trước khi Scene đầu tiên hiển thị**.

**App mở nhưng gọi hàm lỗi:** kiểm `DllImport` library name, symbol export, calling convention, ABI version và argument marshaling. Chạy smoke với số nhỏ, không nhảy ngay sang hàm SDK phức tạp.

**Chỉ một thiết bị/OS lỗi:** đối chiếu CPU/driver/OS version, SDK binary variant, target-specific runtime và permission; không suy từ một thiết bị rằng toàn bộ nền tảng hỏng.

**Chỉ khi đổi Scene hoặc thoát app mới crash:** kiểm native resource lifetime, callback, thread đang chạy và quy tắc shutdown. Không free native handle khi C# component khác còn gọi qua P/Invoke.

## 16. Checklist nghiệm thu plugin native trong GAME_UNITY

- **Biết loại plugin:** managed DLL, native PE/ELF/Mach-O, Android AAR/JNI, Apple framework hoặc WebGL `.jslib`.
- **Biết đúng target:** OS, CPU ABI, Unity version, scripting backend, build profile và kiến trúc máy Editor khác Player.
- **Chỉ một bản phù hợp cho mỗi target/ABI:** Plugin Inspector không đưa DLL Windows vào Android hoặc bundle device iOS vào simulator.
- **C ABI có hợp đồng:** tên export, calling convention, version, kiểu int/pointer, string encoding, memory owner và thread affinity.
- **Có kiểm tra dependency:** Windows VC++ runtime/DLL, Android `DT_NEEDED`/Gradle, iOS frameworks, macOS `@rpath`/signing, Linux glibc.
- **Có kiểm IL2CPP/AOT:** callback delegate, stripping/reflection và Release Player build; không dựa hoàn toàn vào Mono Editor.
- **Có đường fallback hợp lệ:** tính năng tùy chọn có thể báo Unavailable, nhưng không báo PASS giả hoặc chạy code native từ sai platform.
- **Có kiểm artifact sau build:** APK/AAB, Xcode output/IPA, Windows/Linux/macOS Player và WebGL bundles được kiểm bằng công cụ đúng định dạng.
- **Có smoke trên thiết bị:** `GU_GetAbiVersion == 1`, `GU_AddChecked(19,23) == 42`; status/OS log được lưu làm evidence.
- **Có regression và version lock:** SDK mới phải chạy lại ABI/CPU/dependencies/smoke, không trộn wrappers và binaries khác release.
- **Có bảo mật chuỗi cung ứng:** nguồn binary đáng tin, license/signature phù hợp, không tải plugin từ endpoint không kiểm chứng để thực thi.
- **Có báo cáo tái hiện:** build revision, target/ABI, file native/dependency, error code, OS log, bước test và issue owner.

## Ghi nhớ

**Plugin native chỉ được xem là tích hợp thành công khi binary, ABI, dependencies và Player target thực sự khớp.** Hãy tách **managed .NET DLL** khỏi **native DLL/.so/.a/framework**, đặt **Plugin Inspector theo OS và kiến trúc CPU**, dùng **C ABI có symbol export và kiểu dữ liệu cố định** cho `DllImport`, kiểm **AAR/JNI trên Android**, **link/slices/signing trên iOS/macOS**, dependencies trên Windows/Linux và **JavaScript interop riêng cho WebGL**. Unit tests chỉ xác minh quy tắc; câu trả lời cuối nằm ở **build artifact đã kiểm và smoke test trên thiết bị đích**. Không chữa lỗi loader bằng cách đổi đuôi file, bật `Any Platform` tràn lan hay tắt bảo vệ hệ điều hành. Khi đóng gói đúng, game Unity có thể dùng sức mạnh của SDK native mà không làm giảm độ tin cậy của các bản phát hành đa nền tảng.
