# Đối chiếu lời gọi plugin trên bản IL2CPP với Editor khi bật loại bỏ mã không dùng

## Mục tiêu học tập

Một dự án Unity dùng plugin C++ để xử lý dữ liệu hoặc một thuật toán cần chạy native. Trong Editor, `DllImport` hoạt động bình thường; nhưng khi build **IL2CPP** với **Managed Stripping Level** cao, Player có thể không tìm thấy thư viện, symbol, lớp C# được gọi gián tiếp, hoặc crash vì ABI không khớp. Các lỗi này có biểu hiện tương tự nhưng nằm ở **những tầng hoàn toàn khác nhau**.

Bài thuộc chương **Plugin C++ cho Unity** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene/GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **đối chiếu lời gọi thật giữa Editor và IL2CPP Player**, xác định code nào bị loại bỏ, thư viện nào được đóng gói và tính đúng của hợp đồng native.

Sau bài học, bạn có thể:

1. Phân biệt Unity Editor/Mono với Player dùng IL2CPP AOT, và đường build có **UnityLinker**.
2. Chỉ ra sự khác nhau giữa **managed code stripping**, **Strip Engine Code**, native linker dead stripping và plugin packaging.
3. Thiết kế C ABI sử dụng `extern "C"`, kiểu dữ liệu rõ kích thước, `CallingConvention` và mã lỗi.
4. Viết plugin C++ có hai hàm export; gọi từ C# trong cả Editor lẫn Player với input xác định.
5. Cấu hình Windows DLL, Android ARM64 .so và iOS static plugin/`__Internal`.
6. So cùng một target ở mức stripping thấp/cao mà **không đổi các biến khác**.
7. Dùng `[Preserve]` hoặc `link.xml` cho type/method chỉ được truy cập qua reflection.
8. Kiểm callback native→managed trong IL2CPP với `MonoPInvokeCallback` và delegate lifetime.
9. Chẩn đoán `DllNotFoundException`, `EntryPointNotFoundException`, lỗi linker, native crash và lỗi do AOT.
10. Lập bảng test/evidence trên thiết bị thực, không ngộ nhận Editor PASS đồng nghĩa Player PASS.

> **Điểm quyết định:** lỗi IL2CPP chưa chắc là do stripping. `[Preserve]` **không** thêm một file .so còn thiếu vào APK, **không** sửa C++ name mangling và **không** khôi phục một entry point native đã bị linker loại.

---

## 1. Hiểu pipeline trước khi debug

~~~mermaid
flowchart TD
    A["C# scripts + managed assemblies"] --> B["Managed code stripping / UnityLinker"]
    B --> C["IL2CPP chuyển phần CIL còn lại sang C++"]
    C --> D["Native compiler + linker của target"]
    D --> E["Player executable + native plugin"]
    E --> F["DllImport / ABI / native implementation"]
    G["Editor: managed runtime Mono"] --> H["Host-native DLL/.so/.dylib"]
    H --> F
~~~

Trong Editor, các script được chạy bởi runtime của **Editor**, không có nghĩa code đang chạy bằng IL2CPP chỉ vì Player Settings đã chọn IL2CPP. Trong IL2CPP Player, Unity thực hiện managed stripping, chuyển assemblies sang C++, rồi biên dịch/link thành executable cho platform.

| Thuật ngữ | Đối tượng bị tác động | Không làm gì? |
| --- | --- | --- |
| **Managed Stripping Level** | Managed C#/.NET assemblies; type, method, field có thể bị loại vì static analysis không thấy đường gọi. | Không thay đổi CPU architecture hoặc tự tạo native DLL. |
| **[Preserve] / link.xml** | Root/dependencies trong UnityLinker cho managed code. | Không giúp loader tìm được native .so vắng mặt. |
| **Strip Engine Code** | Native code/module Unity Engine không cần trong IL2CPP Player. | Không tương đương loại các entry points trong DLL bên thứ ba. |
| **Native dead stripping** | Function/object trong static library/executable theo native linker. | Không xử lý bằng `link.xml` C# một cách trực tiếp. |
| **Plugin Inspector** | Đưa đúng binary native vào từng target/CPU. | Không sửa phương thức C++ export sai tên. |
| **IL2CPP AOT** | Sinh machine code trước khi Player chạy; giới hạn runtime code generation, reverse P/Invoke và generic paths. | Không tự đồng nghĩa với UnityLinker strip. |

Thao tác tắt hoặc giảm stripping chỉ nên dùng để **khoanh vùng**; không mặc định là bản sửa cuối cùng. Với Unity 6.x, tên và lựa chọn mức stripping có thể thay đổi theo patch/backend; ghi **mức đang hiển thị trong Player Settings**, không đoán giá trị mặc định.

Nguồn: [Unity Managed Code Stripping](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping.html), [How stripping affects content](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping-content.html).

## 2. Vì sao Editor và IL2CPP Player có thể khác?

| Lượt chạy | Managed runtime | Native binary | Kết luận hợp lệ |
| --- | --- | --- | --- |
| Editor Windows x64 | Editor/Mono. | DLL x64 của Editor. | Chứng minh host plugin và C ABI hoạt động trong Editor. |
| Windows x64 Player Mono (nếu hỗ trợ) | Mono Player. | DLL x64 được đóng gói. | Phân biệt lỗi Editor/Player package. |
| Windows x64 Player IL2CPP mức thấp | IL2CPP. | **Cùng DLL** Windows x64. | Kiểm IL2CPP/PInvoke tại mức stripping thấp. |
| Windows x64 Player IL2CPP mức cao | IL2CPP. | **Cùng DLL** Windows x64. | So với mức thấp để nghi ngờ stripping. |
| Android ARM64 Player IL2CPP | IL2CPP. | `libNativeSum.so` ARM64. | Kiểm Android loader/ABI/Plugin Importer. |
| iOS Player IL2CPP | IL2CPP. | .a hoặc native source được liên kết tĩnh. | Kiểm `__Internal` và Xcode link. |

**Không đổi cả target lẫn stripping rồi kết luận do stripping.** Ví dụ Editor trên Windows và Android khác **CPU, OS, library format, native toolchain, code stripping và đôi khi các compiler flags**. Một phép so có kiểm soát cần Windows Player IL2CPP mức thấp vs mức cao trước; sau đó mới lặp lại trên Android ARM64.

**Chứng cứ bắt buộc:** Unity version, Build Profile, architecture, IL2CPP/Mono, stripping level, Development/Release, native plugin hash, Plugin Inspector, output log và device.

## 3. Định nghĩa một hợp đồng C ABI nhỏ

Bài sẽ dùng native plugin tên **NativeSum** với hai hàm:

| Export | Đầu vào | Đầu ra | Kỳ vọng |
| --- | --- | --- | --- |
| `NP_GetContractVersion` | Không có. | `int32_t`. | Trả **1**. |
| `NP_SumInt32` | `const int32_t* values`, `int32_t count`, `int64_t* result`. | Mã trạng thái `int32_t`. | Trả **0**, tổng **9** với [3, -1, 7]. |

\[
3+(-1)+7=9.
\]

Quy ước lỗi: `0` = thành công, `-1` = tham số/pointer không hợp lệ, `-2` = số phần tử vượt 4.096. Plugin không cấp phát/trả pointer cần free, không dùng C++ exceptions xuyên ABI.

**Vì sao không dùng `std::string`, `std::vector` hay `bool`?** C++ class layout, template ABI, allocator và marshalling không được đảm bảo tương thích giữa Unity C#, Windows DLL, NDK và iOS. Dùng kiểu số có kích thước rõ giúp cô lập lỗi loader/stripping. Ngay cả từ khóa C++ `long` cũng có độ rộng khác nhau giữa các ABI; trong demo dùng `int64_t`.

### C++: NativeSum.cpp

~~~cpp
#include <cstdint>

#if defined(_WIN32)
    #define NP_EXPORT extern "C" __declspec(dllexport)
#else
    #define NP_EXPORT extern "C" \
        __attribute__((visibility("default")))
#endif

NP_EXPORT std::int32_t NP_GetContractVersion()
{
    return 1;
}

NP_EXPORT std::int32_t NP_SumInt32(
    const std::int32_t* values,
    std::int32_t count,
    std::int64_t* result)
{
    if (result == nullptr ||
        count < 0 ||
        (count > 0 && values == nullptr))
        return -1;

    if (count > 4096)
        return -2;

    std::int64_t total = 0;

    for (std::int32_t i = 0; i < count; ++i)
        total += values[i];

    *result = total;
    return 0;
}
~~~

**Hợp đồng kỹ thuật:**

- `extern "C"` yêu cầu liên kết tên kiểu C, tránh **C++ name mangling**.
- `NP_EXPORT` bảo đảm symbol được export bằng cách phù hợp với toolchain mẫu. Build bằng compiler **cho đúng target architecture**, không chỉ đổi đuôi DLL thành .so.
- `int32_t` ↔ C# `int`, `int64_t` ↔ C# `long`. Chữ ký native và P/Invoke phải giống cả số lượng tham số lẫn calling convention.
- Mảng thuộc caller, plugin chỉ đọc **trong thời gian đồng bộ** của lời gọi; không giữ pointer lại.
- `result` phải là con trỏ hợp lệ; native chỉ ghi khi đầu vào đã qua validation.
- Không cho exception C++ thoát qua boundary; trả mã trạng thái.
- Contract version giúp chẩn đoán việc Player vô tình đóng gói **bản .so/.dll cũ**.

### Trường hợp iOS static link

Với iOS IL2CPP, các native symbols thường được nối vào Xcode target và C# dùng `[DllImport("__Internal")]`. Nếu static archive/target membership/export không đúng, **Xcode link có thể lỗi undefined symbol trước khi Player chạy**. `[Preserve]` của C# không sửa được một archive thiếu.

Nguồn: [Unity Native Plug-ins](https://docs.unity3d.com/2023.2/Documentation/Manual/NativePlugins.html), [Unity iOS plug-ins](https://docs.unity3d.com/2019.4/Documentation/Manual/PluginsForIOS.html).

## 4. C# DllImport: một wrapper, một hợp đồng

Tạo `NativeSumBridge.cs`. Trên iOS **Player** dùng `__Internal`; trên Editor và các target standalone/Android dùng tên plugin động `NativeSum`. Với WebGL/console khác, mẫu trả `UnsupportedPlatform` thay vì giả vờ có binary tương ứng.

~~~csharp
using System;
using System.Runtime.InteropServices;

public enum NativeProbeStatus
{
    Ok,
    UnsupportedPlatform,
    MissingLibrary,
    MissingEntryPoint,
    InvalidBinary,
    ContractMismatch,
    NativeError,
    UnexpectedResult
}

public static class NativeSumBridge
{
#if UNITY_IOS && !UNITY_EDITOR
    private const string LibraryName = "__Internal";
#elif UNITY_EDITOR || UNITY_ANDROID || UNITY_STANDALONE
    private const string LibraryName = "NativeSum";
#endif

#if UNITY_EDITOR || UNITY_ANDROID || UNITY_IOS || UNITY_STANDALONE
    [DllImport(
        LibraryName,
        EntryPoint = "NP_GetContractVersion",
        ExactSpelling = true,
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int GetVersion();

    [DllImport(
        LibraryName,
        EntryPoint = "NP_SumInt32",
        ExactSpelling = true,
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int Sum(
        [In] int[] values,
        int count,
        out long output);
#endif

    public static NativeProbeStatus Probe(
        out long sum,
        out string detail)
    {
        sum = 0L;
        detail = "NOT_RUN";

#if UNITY_EDITOR || UNITY_ANDROID || UNITY_IOS || UNITY_STANDALONE
        try
        {
            int version = GetVersion();

            if (version != 1)
            {
                detail = "Contract version=" + version;
                return NativeProbeStatus.ContractMismatch;
            }

            int[] values = { 3, -1, 7 };
            int status = Sum(values, values.Length, out sum);

            if (status != 0)
            {
                detail = "Native status=" + status;
                return NativeProbeStatus.NativeError;
            }

            if (sum != 9L)
            {
                detail = "Expected 9, got " + sum;
                return NativeProbeStatus.UnexpectedResult;
            }

            detail = "Version=1; count=3; result=9";
            return NativeProbeStatus.Ok;
        }
        catch (DllNotFoundException)
        {
            detail = "Native library or dependency not found";
            return NativeProbeStatus.MissingLibrary;
        }
        catch (EntryPointNotFoundException)
        {
            detail = "Native exported symbol not found";
            return NativeProbeStatus.MissingEntryPoint;
        }
        catch (BadImageFormatException)
        {
            detail = "Invalid native binary/architecture";
            return NativeProbeStatus.InvalidBinary;
        }
#else
        detail = "NativeSum not implemented on target";
        return NativeProbeStatus.UnsupportedPlatform;
#endif
    }
}
~~~

### Cách đọc mẫu

1. `[DllImport]` là P/Invoke declaration, **không tự đóng gói thư viện**.
2. `EntryPoint` được chỉ định tường minh, và native dùng `extern "C"` để tên export ổn định.
3. `CallingConvention.Cdecl` khớp chữ ký C ABI của mẫu. Không đoán convention từ việc x64 có thể tình cờ chạy.
4. C# `int[]` là input array dùng đồng bộ; native không được lưu pointer sau khi hàm trả về.
5. `out long` cho output `int64_t*`; không cần native allocator.
6. Trên **iOS Editor** nhánh `UNITY_EDITOR` vẫn dùng thư viện của **host Editor**, không gọi static code iOS trong `__Internal`.
7. Nếu thư viện không tồn tại, code **trả trạng thái lỗi**. Không fallback trả 9 hardcode.
8. Một số lỗi ABI nghiêm trọng gây **process crash/native fault**, không thể bắt bằng `catch (Exception)` trong C#.
9. iOS static link có thể **không tới runtime** nếu Xcode báo undefined symbols.

**Không nên để mỗi MonoBehaviour tự định nghĩa `DllImport`**: khó đồng bộ kiểu/mã lỗi và dễ tạo wrapper khác nhau giữa Editor/Player. Có một lớp adapter và chỉ expose API đã kiểm chứng cho gameplay.

## 5. Smoke scene có đường gọi thực

Tạo scene `NativeProbeScene` và một GameObject `NativeProbeRunner` gắn script:

~~~csharp
using UnityEngine;

public sealed class NativeProbeRunner : MonoBehaviour
{
    private void Start()
    {
        NativeProbeStatus result =
            NativeSumBridge.Probe(
                out long sum,
                out string detail);

        string report =
            "NATIVE_PROBE result=" + result +
            " sum=" + sum +
            " detail=" + detail +
            " environment=" +
            (Application.isEditor ? "EDITOR" : "PLAYER") +
            " platform=" + Application.platform +
            " unity=" + Application.unityVersion +
            " appVersion=" + Application.version;

        if (result == NativeProbeStatus.Ok)
            Debug.Log(report);
        else
            Debug.LogError(report);
    }
}
~~~

- **Thêm scene vào Build Profiles/Scenes included in build**, không chỉ chạy scene trong Editor.
- Test script chạy **một lần ở Start**, không tự gọi hàng nghìn lần mỗi frame.
- `Application.isEditor` chỉ phân biệt Editor/Player, **không xác định backend là Mono hay IL2CPP** và không cho biết stripping level; thông tin này phải đến từ **Build Report/CI**.
- Nếu Editor không có thư viện native đúng host OS, ghi `EDITOR_NOT_AVAILABLE` hoặc lỗi loader; không gọi một kết quả giả lập là PASS.
- Một đường gọi **trực tiếp** từ MonoBehaviour trong scene giúp UnityLinker thấy `NativeSumBridge.Probe` và các methods P/Invoke liên quan.

**Kết quả mong đợi, chưa đo:**

~~~text
NATIVE_PROBE result=Ok sum=9
detail=Version=1; count=3; result=9
~~~

Nếu Editor trả 9 nhưng IL2CPP trả lỗi, giữ log nguyên nhân, kiểm từng tầng theo mục 12. Không sửa hoặc disable stripping trước khi biết loại lỗi.

## 6. Import native plugin theo đúng target và architecture

| Nền tảng | Bản native | Cần chứng minh |
| --- | --- | --- |
| **Windows Editor x64** | `NativeSum.dll` x64. | Plugin Inspector bật Editor/Windows x86_64, các dependent DLL sẵn. |
| **Windows Player x64** | `NativeSum.dll` x64. | Plugin Inspector Standalone Windows, DLL nằm trong output Player. |
| **macOS Editor** | .dylib/.bundle hoặc binary phù hợp host architecture. | Apple Silicon/Intel/universal đúng, có dependency/signing phù hợp. |
| **Linux Editor** | `libNativeSum.so` x64. | ELF đúng architecture/dependencies và search path. |
| **Android ARM64** | `libNativeSum.so` từ Android NDK cho arm64-v8a. | APK/AAB thực chứa `lib/arm64-v8a` và native dependencies. |
| **iOS IL2CPP** | .a/.mm/.cpp được Xcode liên kết. | C# `__Internal`, native target membership, linker export/dSYM. |
| **WebGL** | Không load DLL/.so tùy ý như standalone. | Phải có giải pháp bridge WebGL riêng (.jslib/Wasm nếu hỗ trợ). |

### Plugin Inspector: các lỗi thường gặp

- Để `Any Platform` khiến Unity chọn nhầm file DLL của Windows khi build Android.
- Thư viện native đã import nhưng **Editor** không được bật; chỉ Player có file.
- Android .so là `armeabi-v7a` nhưng project chỉ tạo ARM64 Player.
- Windows có cả plugin x86/x64 trùng tên, chọn sai thư viện.
- iOS .a có architecture không phù hợp với Xcode device.
- Hai SDK vendor mang cùng tên thư viện nhưng khác ABI/contract version.
- Thiếu dependent native library ngay cả khi thư viện chính nằm trong Player.

**Kiểm artifact cuối**, không chỉ xem file trong `Assets`. Tùy build format, thư viện có thể nằm trong Plugin folder của Player, native lib directory trong APK hoặc target Xcode.

~~~bash
# Chỉ là các lệnh người học dùng ở máy QA/toolchain.
# Windows developer shell:
dumpbin /exports NativeSum.dll
dumpbin /dependents NativeSum.dll

# Linux/Android NDK:
readelf -Ws libNativeSum.so
nm -D --defined-only libNativeSum.so

# Android APK:
unzip -l game.apk

# Xcode/macOS static library:
nm -gU libNativeSum.a
~~~

Một file xuất hiện trong APK **không chứng minh đã load được**. Logcat còn phải không có `dlopen failed` do thiếu dependency, sai architecture hoặc min OS/NDK runtime. Với Xcode, `nm`/link map cần cho thấy symbol đúng target và native archive đã được linked.

Nguồn: [Unity Plugin Inspector](https://docs.unity3d.com/2023.2/Documentation/Manual/PluginInspector.html), [Android Native Plugins](https://docs.unity3d.com/2022.3/Documentation/Manual/android-native-plugins-import.html), [Desktop Native Plugins](https://docs.unity3d.com/2023.2/Documentation/Manual/PluginsForDesktop.html).

## 7. Những gì managed stripping có thể làm mất

UnityLinker loại code mà static analysis coi là không reachable. Các đường dẫn C# **gián tiếp** làm công cụ khó suy ra root hơn:

- `Type.GetType(name)`, `GetMethod(name)`, `MethodInfo.Invoke` với tên từ runtime config.
- SDK tìm handler qua reflection, attribute hoặc serializer registration.
- Type trong plugin assembly chỉ được tìm theo string nhưng không tham chiếu trực tiếp từ scene.
- Generic implementation được gọi qua metadata/runtime pattern mà IL2CPP không nhìn thấy đủ.
- AssetBundle/Addressables cần type trong Player nhưng build scenes không tạo root thích hợp.
- Reverse P/Invoke callback không có wrapper/static reference đúng.

**Không khẳng định mọi reflection đều bị strip.** UnityLinker nhận diện được một số pattern; phải tái hiện path thật và so **same target/ABI với stripping levels khác nhau**.

### Dấu hiệu nghi stripping thay vì native loader

- `NativeSumBridge.Probe` gọi **trực tiếp** hoạt động, nhưng handler tìm bằng `Type.GetType` trở thành null **chỉ trên build stripping cao**.
- Lỗi runtime `MissingMethodException` hoặc type lookup thiếu, không có loader failure.
- Thêm targeted preservation rồi rebuild **cùng stripping level cao** làm handler hoạt động trở lại.
- Native DLL/.so và exports giữ nguyên hash/architecture giữa hai bản so sánh.

Ngay cả khi thỏa các dấu hiệu, cần kiểm tên type/assembly và điều kiện linker riêng. Một lỗi cấu hình assembly name cũng khiến `Type.GetType` trả null ở mức stripping thấp.

## 8. Ví dụ C# entry point chỉ được tìm qua reflection

~~~csharp
namespace NativeLab
{
    public static class OptionalDiagnosticEntry
    {
        public static string Label()
        {
            return "native-probe-ready";
        }
    }
}
~~~

Một hệ cấu hình có thể gọi nó bằng tên:

~~~csharp
using System;
using System.Reflection;

public static class ReflectionDiagnostics
{
    public static string ResolveLabel(
        string assemblyQualifiedName)
    {
        Type type = Type.GetType(assemblyQualifiedName);

        if (type == null)
            return "TYPE_MISSING";

        MethodInfo method = type.GetMethod(
            "Label",
            BindingFlags.Public | BindingFlags.Static);

        if (method == null)
            return "METHOD_MISSING";

        object result = method.Invoke(null, null);
        return result as string ?? "INVALID_RESULT";
    }
}
~~~

Chuỗi dùng trong project không có asmdef:

~~~text
NativeLab.OptionalDiagnosticEntry, Assembly-CSharp
~~~

Với asmdef/plugin assembly, thay `Assembly-CSharp` bằng **tên assembly thật**. Test chỉ có ý nghĩa nếu không vô tình tham chiếu tĩnh tới `OptionalDiagnosticEntry` từ các script khác.

### Giữ method bằng `[Preserve]`

~~~csharp
using UnityEngine.Scripting;

namespace NativeLab
{
    public static class OptionalDiagnosticEntry
    {
        [Preserve]
        public static string Label()
        {
            return "native-probe-ready";
        }
    }
}
~~~

### Giữ method bằng `Assets/link.xml`

~~~xml
<linker>
  <assembly fullname="Assembly-CSharp">
    <type fullname="NativeLab.OptionalDiagnosticEntry">
      <method name="Label"/>
    </type>
  </assembly>
</linker>
~~~

**Hai cách thể hiện cùng mục đích**, không nhất thiết dùng cả hai. `[Preserve]` trên method giữ method và managed dependencies liên quan. `link.xml` nằm trong `Assets` hoặc thư mục con, có thể tham chiếu assemblies từ packages nhưng không tự dùng một `link.xml` nằm trong package. Với overload, cần method signature chính xác và test với UnityLinker.

**Không preserve mọi assembly cho nhanh.** Hãy xác định handler nào thực sự được tạo động, giải thích vì sao linker không thấy reference và giữ phạm vi nhỏ.

Nguồn: [Preserving Code using Annotations](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping-preserving.html), [Link XML Formatting](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping-xml-formatting.html).

## 9. Chẩn đoán theo tầng thay vì thử lỗi ngẫu nhiên

~~~mermaid
flowchart TD
    A["Editor OK, Player lỗi"] --> B{"Có build thành công?"}
    B -- Không --> C["Compile/Xcode/native link log"]
    B -- Có --> D{"Managed entry method tồn tại?"}
    D -- Không --> E["UnityLinker/AOT/reflection"]
    D -- Có --> F{"Native library trong artifact?"}
    F -- Không --> G["Plugin Importer/packaging/ABI"]
    F -- Có --> H{"Có đúng exported symbol?"}
    H -- Không --> I["extern C/EntryPoint/visibility/linker"]
    H -- Có --> J{"ABI & marshalling khớp?"}
    J -- Không --> K["CallingConvention/types/ownership"]
    J -- Có --> L["Native logic/threading/OS API"]
~~~

| Triệu chứng | Tầng ưu tiên | Cách xác minh |
| --- | --- | --- |
| `DllNotFoundException` Windows | DLL/dependency/package. | Player output, import filters, `dumpbin /dependents`. |
| `DllNotFoundException` Android | ELF .so, ABI hoặc native loader. | APK lib directory, Logcat `dlopen failed`, dependency symbols. |
| `EntryPointNotFoundException` | Export name bị mangled/hidden hoặc sai `EntryPoint`. | `nm`, `readelf`, `dumpbin /exports`. |
| iOS Xcode undefined symbol | Static archive không linked hoặc symbol missing. | Xcode linker command, target membership, `nm`/link map. |
| Native crash, không có C# stack | Dangling pointer, ABI mismatch, out-of-bounds, thread. | Tombstone/dSYM/native symbols và device logs. |
| `Type.GetType` null ở stripping cao | Managed type bị loại hoặc reflection path thiếu. | Same-target level A/B, targeted preservation. |
| `MissingMethodException` | Method bị strip hoặc sai name/signature. | Assembly/linker evidence và reflection flags. |
| Callback chạy Editor nhưng IL2CPP không gọi | AOT wrapper, delegate lifetime, native registration. | Static method + `MonoPInvokeCallback`, callback signature. |
| DLL load nhưng sum sai | Integer widths/calling convention/marshalling. | C ABI header, type alignment, return/out parameters. |
| Editor OK, Android fail, Windows IL2CPP OK | Android-specific package/ABI/dependency. | Không suy do stripping trước khi xem APK. |
| Development OK, Release fail | Khác stripping/config, native compiler optimization hoặc timing. | So build settings, same native source/hash, logs. |

**Không dùng một `catch (Exception) { return 9; }` để che nguyên nhân.** Smoke test phải báo lỗi thật; một crash native có thể không được bắt bởi C# exception handling.

## 10. Reverse P/Invoke: native gọi lại C# trên IL2CPP

Ngoài C# gọi native, plugin thực tế còn gọi **ngược** về managed code qua function pointer: progress decoder, SDK callbacks, audio events. Trên AOT/IL2CPP, Unity áp dụng ràng buộc:

- Method callback phải **static**, có `[MonoPInvokeCallback]` đúng delegate signature.
- Delegate phải có **strong reference** đủ lâu cho khoảng native code còn giữ function pointer.
- Calling convention và argument layout phải khớp native.
- Khi hủy object/scene/unload, native phải **ngừng callbacks**, unregister và chờ những lần gọi đang chạy nếu có.
- Native worker thread **không được** tự động truy cập Unity GameObject/Transform/UI; đưa công việc về main thread.

### C++: thêm exports cho phép thử callback

Bổ sung vào `NativeSum.cpp`, sử dụng lại `NP_EXPORT` ở mục 3:

~~~cpp
using NP_EventCallback = void (*)(std::int32_t);

static NP_EventCallback g_callback = nullptr;

NP_EXPORT void NP_RegisterCallback(NP_EventCallback callback)
{
    g_callback = callback;
}

NP_EXPORT std::int32_t NP_FireTestEvent()
{
    if (g_callback == nullptr)
        return -1;

    // Lab only: same-thread, synchronous callback.
    g_callback(73);
    return 0;
}
~~~

### C#: static callback có AOT annotation

~~~csharp
using System;
using System.Runtime.InteropServices;
using AOT;

public static class NativeCallbackSmoke
{
#if UNITY_IOS && !UNITY_EDITOR
    private const string Lib = "__Internal";
#elif UNITY_EDITOR || UNITY_ANDROID || UNITY_STANDALONE
    private const string Lib = "NativeSum";
#endif

#if UNITY_EDITOR || UNITY_ANDROID || UNITY_IOS || UNITY_STANDALONE
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate void NativeEventHandler(int code);

    private static readonly NativeEventHandler Handler =
        OnNativeEvent;

    private static int lastCode;

    [MonoPInvokeCallback(typeof(NativeEventHandler))]
    private static void OnNativeEvent(int code)
    {
        // This lab calls back on the same thread.
        // Never access UnityEngine scene from a
        // real background native callback.
        lastCode = code;
    }

    [DllImport(Lib, EntryPoint = "NP_RegisterCallback",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern void Register(
        NativeEventHandler callback);

    [DllImport(Lib, EntryPoint = "NP_FireTestEvent",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int Fire();

    public static bool RunOnce()
    {
        lastCode = 0;
        Register(Handler);

        try
        {
            return Fire() == 0 && lastCode == 73;
        }
        finally
        {
            Register(null);
        }
    }
#else
    public static bool RunOnce() => false;
#endif
}
~~~

**Mẫu chỉ dùng một thread và một callback đồng bộ.** Nó chưa phải code callback từ nhiều native workers; cần lock/atomic queue, lifecycle handshake và main-thread dispatcher nếu plugin thật phát events bất đồng bộ. C++ đã chấp nhận `nullptr` nên `Register(null)` có ý nghĩa trong ví dụ. Không áp dụng giả định đó cho SDK chưa công bố API unregister.

`MonoPInvokeCallback` là yêu cầu AOT để có reverse wrapper phù hợp. Chỉ gắn `[Preserve]` lên method callback mà bỏ annotation AOT **không đủ**. Với generic callbacks có thêm giới hạn sinh code; không khẳng định IL2CPP có JIT để tạo mọi kiểu khi runtime.

Nguồn: [Unity Scripting Restrictions](https://docs.unity3d.com/6000.0/Documentation/Manual/scripting-restrictions.html).

## 11. AOT không đồng nghĩa managed stripping

| Hiện tượng | Nhóm nguyên nhân |
| --- | --- |
| Reflection lookup mất handler ở mức stripping cao. | Managed reachability/code stripping. |
| Generic specialization không có ở IL2CPP. | AOT code generation và static reachability. |
| Reverse callback không có wrapper tương ứng. | AOT signature/annotation. |
| Runtime code generation/JIT API không hỗ trợ. | IL2CPP AOT restrictions. |
| Native DLL không được load. | Plugin packaging/native loader. |
| iOS static symbol không được link. | Native toolchain/static archive/linker. |
| P/Invoke trả sai do C++ `long` width. | ABI/marshalling. |

Khi reflection type đã được giữ bằng `link.xml` nhưng một generic method vẫn thất bại, cần tạo **đường tham chiếu cụ thể cho AOT instantiation** hoặc đổi API; không thêm preserve đại trà rồi hứa giải quyết mọi generics.

**Một số quy trình native cũng có linker dead-strip riêng**. Code C++ không referenced từ static archive có thể bị bỏ theo native linker flags; đây không phải UnityLinker managed stripping.

## 12. Ma trận build A/B để kết luận nguyên nhân

| Run | Target | Managed backend và stripping | Mục tiêu |
| --- | --- | --- | --- |
| **E1** | Windows Editor x64. | Editor managed runtime. | Kiểm DLL host và tổng 9. |
| **W1** | Windows Player x64. | Mono nếu target còn hỗ trợ. | Kiểm native DLL có được đóng gói. |
| **W2** | Windows Player x64. | IL2CPP, mức stripping thấp khả dụng. | Kiểm IL2CPP/ABI. |
| **W3** | Windows Player x64. | IL2CPP, mức stripping cao. | So với W2 trên cùng target/native DLL. |
| **W4** | Windows Player x64. | IL2CPP mức cao + targeted preserve. | Xác nhận fix reflection ở **mức cao**. |
| **A1** | Android ARM64 device. | IL2CPP mức thấp. | Kiểm .so/NDK/ABI. |
| **A2** | Android ARM64 device. | IL2CPP mức cao. | So stripping trên cùng Android target. |
| **I1** | iOS device. | IL2CPP, `__Internal`. | Kiểm Xcode static linking và callback. |
| **R1** | Cùng target IL2CPP. | Reflection-only entry. | Kiểm preserve đúng assembly/method. |
| **C1** | Cùng target IL2CPP. | Reverse callback. | Kiểm code 73 và unregister. |

Cố định **native binary hash**, scene, input, Unity package/patch, Build Profile, architecture, build variant; chỉ thay mức stripping khi làm W2/W3. Nếu toolchain tự rebuild native DLL khác nhau, ghi cả hash/compile options và **không tuyên bố phép so chỉ đổi một biến**.

### Phiếu kết quả mỗi build

~~~yaml
scenario: "NATIVE-SUM-COMPARE"
platform: "WindowsPlayer"
architecture: "x64"
unityVersion: "ghi bản patch thật"
backend: "IL2CPP"
managedStrippingLevel: "giá trị thật trong Unity"
stripEngineCode: "ghi true/false nếu có"
developmentBuild: "true/false"
nativeLibraryHash: "SHA256 thực"
artifactHash: "SHA256 Player thực"
pluginImporterEvidence: "screenshot/log đường dẫn"
expectedContract: 1
expectedStatus: 0
expectedSum: 9
observedStatus: "NOT_RUN"
observedSum: "NOT_RUN"
exceptionOrNativeLog: "log/stack trace thực"
conclusion: "NOT_DETERMINED"
~~~

Tên/giá trị ví dụ **không phải kết quả chạy thật**. `Application.isEditor` trong smoke log chỉ báo Editor vs Player; không đoán IL2CPP/stripping từ runtime.

## 13. Thử plugin khi được gọi qua nhánh ít xuất hiện

Một dự án không chỉ gọi native ở `Start`. Thực tế plugin có thể nằm ở các đường hiếm:

- Voice denoiser chỉ chạy khi người chơi bật microphone.
- AI search plugin chỉ dùng khi một loại enemy xuất hiện.
- Asset decoder chỉ chạy khi tải content pack mới.
- Callback chỉ được SDK native gọi sau khi mạng/auth đã sẵn sàng.
- UI debug/hotfix tool chỉ khởi tạo type dựa trên tên từ config.

Vì vậy **smoke test trực tiếp** chứng minh P/Invoke đi qua loader/ABI, nhưng **không tự chứng minh mọi entry reflection/callback còn tồn tại**. Bài QA phải kích hoạt cả đường gọi thật mà sản phẩm sử dụng sau khi có permission, sau khi tải scene và sau khi quay app từ nền lên.

Ví dụ lời gọi denoiser:

~~~text
Launch game           → no native call
Login                 → no native call
Open co-op voice      → user sees permission explanation
Grant microphone      → SDK constructs handler by name
Start native stream   → register callback
Exit voice/scene      → unregister then release stream
~~~

Nếu handler được tìm bằng tên động, hãy test nó ở stripping cao và ghi kết quả; nếu native gọi callback từ worker thread, kiểm queue/dispatcher và lifetime theo policy.

## 14. Marshaling, ownership và lỗi dễ hiểu nhầm

| Kiểu/đối tượng | Quy tắc an toàn |
| --- | --- |
| `int32_t` / `int64_t` | C# `int`/`long`, đúng signedness/size. |
| `float` / `double` | C# `float`/`double`, kiểm NaN/Infinity. |
| Native `bool` | Dùng số nguyên 0/1 hoặc marshal tường minh theo ABI, tránh width mặc định. |
| `char*` | Chốt UTF-8/length, không dựa vào encoding mặc định mọi platform. |
| `wchar_t*` | Kích thước khác nhau theo platform; tránh hợp đồng text nếu chưa thiết kế. |
| `struct` | `[StructLayout(LayoutKind.Sequential)]`, kiểm alignment/packing/offsets. |
| `std::string` / `std::vector` | Không truyền trực tiếp qua C ABI. |
| Native pointer | Quy định ai alloc/free, khi nào hết hạn, không dùng sau unload/pool. |
| Delegate callback | Static method, AOT annotation, root delegate, unregister và thread policy. |
| Native exception | Chặn trong C++ và trả status; không throw qua C boundary. |

**Vì sao không dùng string trong lab?** Khi C++ trả `char*`, C# phải biết allocator, encoding, lifetime và cách free tương ứng. Unity Editor/IL2CPP có thể xử lý khác nếu contract thiếu. Mảng số trong bài loại biến số đó để tập trung vào **stripping và native availability**.

Nếu native plugin là SDK âm thanh/rendering có worker threads, không thao tác `GameObject` hoặc `UnityEngine.UI` từ native callback thread. Dùng một thread-safe queue rồi xử lý cập nhật scene trên Unity main thread.

## 15. Đo performance khi đã xác minh tính đúng

**P/Invoke không tự miễn phí**. Nhiều lời gọi rất nhỏ có thể tốn chi phí marshalling/scheduling; ít lời gọi batch có thể tốt hơn nhưng vẫn có giá gom/copy dữ liệu.

Ví dụ **ước tính**, không phải benchmark:

- 1.000 NPC, mỗi NPC gọi 1 native method mỗi frame.
- Game chạy 60 FPS.

\[
1000 \times 60 = 60\,000\ \text{lời gọi/giây}.
\]

Nếu chuyển thành **một lời gọi batch mỗi frame** thì số lần crossing có thể giảm còn **60 lần/giây**. Điều đó **không** có nghĩa tốc độ gameplay tăng 1.000 lần: phải đo cả chi phí tạo buffer, chuyển dữ liệu, thuật toán C++, đồng bộ và GC.

### Khi profile

- Unity CPU Profiler trên **Player đúng backend**.
- Native profiler/stack symbols cho C++.
- `GC.Alloc` từ tạo mảng/delegate/string.
- So mảng cấp mới với buffer tái sử dụng.
- Kiểm native thread locks, callback frequency và latency.
- Development Build/Deep Profile có overhead; so cùng build variants và không lấy Editor FPS làm Player GPU/CPU benchmark.

Một phép thử sum=9 chỉ xác nhận **functional contract**, không chứng minh lợi ích hiệu năng.

## 16. Bài thực hành: InteropLab trong Editor và IL2CPP

### 16.1. Dữ kiện đầy đủ

Game mẫu **InteropLab** có plugin `NativeSum`, script `NativeSumBridge` và scene `NativeProbeScene`. Hợp đồng:

- `NP_GetContractVersion()` trả **1**.
- `NP_SumInt32([3,-1,7],3,out result)` trả **0** và `result=9`.
- Trên Windows Editor/Player dùng DLL x64; trên Android dùng .so `arm64-v8a`; iOS là nhánh tùy chọn cần thiết bị/Xcode và `__Internal`.
- Test Windows IL2CPP **cùng target** với stripping thấp và cao; không đổi hàm/số liệu/hình thức native DLL.
- Test thêm `OptionalDiagnosticEntry.Label()` khi chỉ được gọi bằng reflection string.
- Callback test gửi event code **73** qua native→managed.
- Lưu Unity patch, build hash, native lib hash, plugin import flags, managed level, logs.
- **Không cung cấp số đo thực**; chưa có compile/run/Profiler ở bước viết bài.

### 16.2. Nhiệm vụ người học

1. Build C++ thành plugin native phù hợp host Windows Editor và Windows x64 Player.
2. Import trong Plugin Inspector, bật đúng Editor/Standalone Windows x64, kiểm export names.
3. Viết `NativeSumBridge.cs` và `NativeProbeRunner.cs`; thêm scene vào Player build.
4. Chạy Editor; nếu plugin host tồn tại, đối chiếu contract/status/sum.
5. Build Windows x64 **IL2CPP mức stripping thấp**; chạy Player, lưu log/artifact hash.
6. Build lại với mức stripping **cao**; không đổi native DLL/scene, so output.
7. Nếu lỗi, phân loại bằng ma trận mục 9 **trước khi thêm `[Preserve]`**.
8. Tạo reflection path ở mục 8; chạy thấp/cao. Nếu mất method, giữ đúng method bằng `[Preserve]` hoặc `link.xml`; **rebuild ở mức cao** để kiểm fix.
9. Build Android ARM64 .so bằng NDK, kiểm APK chứa đúng native library và chạy device/emulator đúng ABI, đọc Logcat.
10. Nếu có Xcode và iPhone test, thử iOS static plugin với `__Internal` và đối chiếu link error/runtime.
11. Thêm callback exports/C# ở mục 10; test event 73, unregister và lifecycle.
12. Cố ý bỏ plugin khỏi Android build **trên bản test riêng**, xác định tại sao `[Preserve]` không sửa được.
13. Hoàn thành 24 ca kiểm thử ở mục 17; ghi PASS/FAIL/NOT_RUN/BLOCKED từ evidence thực.
14. Viết kết luận nguyên nhân đúng lớp: **managed strip, AOT, packaging, native linker, ABI hay chưa xác định**.

### 16.3. Tự đối chiếu

- Kết quả mong đợi của `NativeSumBridge.Probe` là `Ok`, version=1, status=0, sum=9.
- Thiếu plugin binary/dependency → loader failure hoặc `DllNotFoundException`, không phải method đã bị linker managed xóa.
- Có DLL nhưng thiếu export tên `NP_SumInt32` → `EntryPointNotFoundException`/link error; `[Preserve]` không giúp.
- Reflection-only entry **có nguy cơ** bị stripping cao; một preservation đúng method/assembly có thể sửa.
- Native→managed callback yêu cầu **static + MonoPInvokeCallback + delegate lifetime**.
- Editor PASS không đủ để kết luận Windows/Android/iOS Player PASS.
- Với iOS static library, lỗi linker có thể xuất hiện **trước khi chạy game**.
- Không có Player/Device/toolchain thì ghi `NOT_RUN`, không tự suy PASS.

## 17. Ma trận kiểm thử 24 tình huống

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **T01** | Editor host plugin x64 đúng. | Gọi C++ thật, version=1 và sum=9. |
| **T02** | Editor thiếu plugin host. | Báo lỗi rõ; không dùng số 9 giả. |
| **T03** | C++ thiếu `extern "C"`. | Inspect export list và nhận diện mangled symbol. |
| **T04** | Windows Player x64 có native DLL. | DLL/dependencies đúng output Player, lời gọi chạy. |
| **T05** | Windows Mono Player nếu có. | Đối chiếu Editor/Player packaging. |
| **T06** | Windows IL2CPP stripping thấp. | Version/status/sum hợp lệ. |
| **T07** | Windows IL2CPP stripping cao. | Cùng input/plugin hash, kết quả không đổi. |
| **T08** | Reflection-only handler, mức cao. | Handler được tìm thấy hoặc có bằng chứng stripping và fix. |
| **T09** | `link.xml` sai assembly name. | Chẩn đoán mismatch, không kết luận sai do native ABI. |
| **T10** | `link.xml` đúng method trong Assets. | Handler chạy ở mức cao, không preserve toàn assembly. |
| **T11** | Plugin Inspector bỏ Android target. | APK output phát hiện thiếu .so; không gắn PASS. |
| **T12** | Android ARM64 có .so đúng. | APK chứa đúng ABI; Player trả sum=9. |
| **T13** | Android có .so nhưng thiếu dependency. | Logcat/loader chỉ ra dependency. |
| **T14** | Đổi native symbol name. | Lỗi entrypoint được phân loại đúng. |
| **T15** | Sai calling convention/type width. | Sửa contract, kiểm binary; không quy cho stripping. |
| **T16** | Native count=0. | Status=0, sum=0. |
| **T17** | Native count âm hoặc lớn hơn 4096. | Status -1/-2, không truy cập quá buffer. |
| **T18** | iOS static lib nếu có. | Xcode link và `__Internal` gọi thành công trên device. |
| **T19** | AOT static callback. | Managed callback nhận 73, có annotation đúng. |
| **T20** | Unregister callback/unload. | Không gọi stale delegate sau khi hủy. |
| **T21** | Callback đến từ worker thread. | Không dùng Unity API ngoài main thread, có dispatcher. |
| **T22** | Release-like IL2CPP mức cao. | Direct/reflection/callback paths đều được thử. |
| **T23** | Đo 1.000 calls/frame và batch. | Chỉ kết luận khi có Player profiler, không suy 1.000×. |
| **T24** | Báo cáo root cause. | Có artifact hash, logs, build matrix và bản fix đúng tầng. |

**Lưu ý cho T17:** `NativeSumBridge.Probe` truyền `values.Length` không âm; muốn thử count âm phải dùng **test harness native có kiểm soát**, không sửa count tùy tiện rồi cho pointer không hợp lệ để gây crash.

Các ca trên là **đề cương kiểm thử**, không phải kết quả đã chạy. Với target chưa có toolchain/hardware, ghi `NOT_RUN` hoặc `BLOCKED`.

## 18. Checklist trước khi giao plugin cho nhóm Unity

- [ ] Có hợp đồng C ABI, export names, calling convention, mã trạng thái và version.
- [ ] C++ dùng `extern "C"`/visibility phù hợp; C# `DllImport` khớp cả return/args.
- [ ] Mỗi platform có native binary/source đúng architecture và dependent libraries.
- [ ] Plugin Inspector được kiểm cho Editor và **từng Player target**.
- [ ] Cả Editor và Player thực sự gọi C++, không dùng fallback mock.
- [ ] Có log version/status/sum nhưng không log tokens/PII.
- [ ] So stripping trên **cùng Player target**, không đổi ABI/plugin giữa hai lượt.
- [ ] Entry methods được gọi trực tiếp sẽ có static call path hoặc root phù hợp.
- [ ] Reflection-only paths được giữ chính xác bằng `[Preserve]`/`link.xml` khi cần.
- [ ] Không preserve toàn bộ assembly một cách mặc định.
- [ ] Không nhầm native missing exports với UnityLinker managed stripping.
- [ ] Reverse P/Invoke có static callback/`MonoPInvokeCallback` và rooted delegate.
- [ ] Native callback lifetime/thread-safety/unregister được chứng minh.
- [ ] Có kiểm Editor host, Windows IL2CPP, Android ARM64 và iOS nếu thuộc scope.
- [ ] Có test missing DLL, missing entry, bad ABI, native crash và reflection.
- [ ] Không trả C++ std::string/vector qua ABI hoặc quên ownership của pointer.
- [ ] Dùng performance profiling Player, không xem hợp đồng sum=9 là benchmark.
- [ ] Không dùng tối ưu/tắt stripping để che gốc lỗi chưa giải quyết.
- [ ] Có release artifact hash/build report/device/OS/symbols và hướng rollback.
- [ ] Các ca chưa thực hiện được ghi NOT_RUN/BLOCKED, không tuyên bố đã PASS.
- [ ] Không gọi ví dụ đã compile/test thật nếu chỉ được viết trong tài liệu.

## 19. Kết luận và tài liệu tham khảo

**Đối chiếu plugin C++ giữa Unity Editor và IL2CPP Player phải dựa trên cùng một hợp đồng, cùng dữ liệu và bằng chứng về mỗi tầng.** UnityLinker có thể loại code C# chỉ được kích hoạt động; dùng `[Preserve]` hoặc `link.xml` có mục tiêu để giữ các entry points đó. Nhưng plugin native còn phụ thuộc **platform/CPU, Plugin Inspector, exports, static/dynamic linking, marshalling và AOT callbacks**. Những phần này cần **cách kiểm khác nhau**, không thể khắc phục bằng một annotation chung.

Bắt đầu từ một API nhỏ **[3,-1,7] → 9**, rồi mở rộng đường gọi reflection và reverse callback. Chỉ sau khi Editor/Player PASS thật trên target mới cân nhắc tối ưu batch calls, cache buffer hoặc triển khai vào gameplay và audio.

**Nguồn chính thức để đối chiếu khi triển khai:**

1. [Unity 6 — Managed Code Stripping](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping.html): UnityLinker và reachability.
2. [Unity 6 — How stripping affects content](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping-content.html): nội dung bị strip và engine modules.
3. [Unity 6 — Preserving code using annotations](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping-preserving.html): `[Preserve]` và `link.xml`.
4. [Unity — Link XML formatting](https://docs.unity3d.com/6000.0/Documentation/Manual/managed-code-stripping-xml-formatting.html): lựa chọn assembly/type/method.
5. [Unity — Native Plug-ins](https://docs.unity3d.com/2023.2/Documentation/Manual/NativePlugins.html): C ABI và lời gọi native.
6. [Unity — Plugin Inspector](https://docs.unity3d.com/2023.2/Documentation/Manual/PluginInspector.html): platform/CPU import rules.
7. [Unity — Android Native Plug-ins](https://docs.unity3d.com/2022.3/Documentation/Manual/android-native-plugins-import.html): .so/architecture.
8. [Unity — iOS Native Plug-ins](https://docs.unity3d.com/2019.4/Documentation/Manual/PluginsForIOS.html): `__Internal` và static link.
9. [Unity — Desktop Native Plug-ins](https://docs.unity3d.com/2023.2/Documentation/Manual/PluginsForDesktop.html): Windows/macOS/Linux.
10. [Unity — Windows C++ source IL2CPP plugins](https://docs.unity3d.com/2023.2/Documentation/Manual/WindowsPlayerCPlusPlusSourceCodePluginsForIL2CPP.html): alternative static linking.
11. [Unity 6 — Scripting Restrictions](https://docs.unity3d.com/6000.0/Documentation/Manual/scripting-restrictions.html): reverse P/Invoke và AOT.
12. [Unity — IL2CPP overview](https://docs.unity3d.com/2023.2/Documentation/Manual/IL2CPP.html): build pipeline C#→C++.
13. [Unity — PreserveAttribute](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Scripting.PreserveAttribute.html): API.
14. [Unity — Managed Stripping Level](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.SetManagedStrippingLevel.html): Player Settings API.
15. [Unity — Strip Engine Code](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings-stripEngineCode.html): khác managed stripping.

> **Phạm vi và giới hạn:** bài dùng Unity 6, P/Invoke, IL2CPP và native C ABI; các file C++/C#/XML là **mẫu học tập**, không phải plugin đã build. Cần xác minh API theo Unity patch, toolchain/NDK/Xcode và platform targets thực; không có Unity compilation, Play Mode, APK/iOS/Windows Player run hoặc profiler benchmarks trong bước soạn tài liệu. Các giá trị contract 1, sum 9 và callback 73 là **kết quả kỳ vọng của bài thực hành**, không phải báo cáo đã đo. Content QA chuyên môn thuộc STEP 6.
