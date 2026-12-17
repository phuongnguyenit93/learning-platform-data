# Thiết lập Plugin Inspector theo hệ điều hành và kiến trúc CPU của Editor và Player

Một plugin C++ chạy tốt khi nhấn Play trên Unity Editor Windows chưa chắc chạy trên Android ARM64. Thư viện `.dll` Windows không thể nạp như `.so` Android; một file macOS dành cho Intel không đồng nghĩa chạy được với **Editor Apple Silicon bản arm64**; và một thư viện iOS liên kết tĩnh cần cách gọi khác plugin động trên desktop. Nếu đánh dấu **Any Platform** mà không hiểu binary thực sự hỗ trợ gì, Unity có thể cố đưa một plugin không phù hợp vào Player hoặc khiến Editor tải thư viện sai kiến trúc.

Bài thuộc chương **Plugin C++ cho Unity** của module **GAME_UNITY** — phát triển và phát hành game bằng Unity, tổ chức scene, GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **Plugin Inspector (Plugin Import Settings)**: khai báo chính xác *ở đâu* một binary native được phép dùng, *Editor process nào* tải được nó, *Player build target/CPU nào* cần đóng gói nó, và làm sao kiểm chứng trên Player thay vì chỉ dựa vào Editor.

Ví dụ xuyên suốt là plugin **ArenaMath**: một thư viện C++ xuất hàm `arena_add(int,int)`, được C# gọi qua `DllImport`. Các đường dẫn, tên file, phiên bản build và số liệu test là **dữ kiện minh họa**, không phải hiện trạng dự án. Giao diện Plugin Inspector và tên CPU/OS options có thể đổi theo phiên bản Unity; nguyên tắc chọn **đúng host OS, architecture và player platform** vẫn áp dụng.

**Sau bài học, bạn có thể:**

- Phân biệt **host Editor OS/CPU**, **target Player platform/CPU ABI**, **scripting backend** và **kiểu liên kết native library**.
- Nhận diện vai trò các file `.dll`, `.so`, `.dylib`/`.bundle`, `.a`, `.framework` và AAR/XCFramework trong các nền tảng Unity hỗ trợ.
- Thiết lập **Any Platform / Editor / Include Platforms / CPU / OS** có chủ đích, không chồng plugin binary khác kiến trúc.
- Xây C++ API có **C linkage, ABI rõ ràng**, và gọi an toàn từ C# bằng `DllImport`.
- Đọc lỗi `DllNotFoundException`, `EntryPointNotFoundException`, `BadImageFormatException` và native linker/load logs để xác định sai file hay sai kiến trúc.
- Kiểm thử trên cả **Editor** và **Player Development/Release-like**, kể cả IL2CPP, Android ABI và macOS Intel/Apple Silicon.
- Quản lý nhiều binary của cùng một plugin trong Git, `.meta`, CI và quy trình nâng phiên bản.
- Hoàn thành một lab xuất **plugin manifest, ma trận import settings và bằng chứng smoke test** cho từng target.

## 1. Bốn câu hỏi phải tách trước khi bấm Plugin Inspector

Hãy phân loại bốn chiều cấu hình độc lập:

| Chiều | Câu hỏi đúng | Ví dụ |
| --- | --- | --- |
| **Editor host OS** | Tiến trình Unity Editor đang chạy trên hệ điều hành nào? | Windows, macOS hoặc Linux. |
| **Editor process architecture** | Editor là tiến trình x86-64 hay arm64? | Editor macOS arm64 chạy native trên Apple Silicon; hoặc Editor x86-64 dưới Rosetta. |
| **Player build target / ABI** | Unity đang build game cho platform và CPU nào? | Windows x86-64, Android arm64-v8a, iOS arm64. |
| **Binary format / linking model** | File native tương ứng có thể nạp/được link theo cách nào? | DLL, ELF `.so`, Mach-O `.dylib`, static `.a`/framework. |

**Không lấy CPU của máy build làm CPU của Player.** Một CI runner Windows x86-64 có thể tạo **Android arm64 Player**: Editor cần binary Windows x86-64 nếu gọi plugin lúc Play/import; Android Player cần binary Android arm64. Android `.so` **không thể** được load như plugin Editor Windows chỉ vì cùng nằm trong `Assets/Plugins`.

### Dòng phụ thuộc thực tế

```mermaid
flowchart TD
    A["C++ source: arena_add"] --> B["Native compiler / target toolchain"]
    B --> W["ArenaMath.dll — Windows x86-64"]
    B --> L["libArenaMath.so — Linux x86-64"]
    B --> M["libArenaMath.dylib — macOS arm64/x86-64"]
    B --> D["libArenaMath.so — Android arm64-v8a"]
    B --> I["libArenaMath.a — iOS arm64"]
    W --> P["Unity Plugin Inspector: chọn Editor/Player tương ứng"]
    L --> P
    M --> P
    D --> P
    I --> P
    P --> Q["C# P/Invoke + build theo platform"]
    Q --> R["Player smoke test + thiết bị thật"]
```

Sơ đồ **không có nghĩa** một compiler có thể xuất mọi format từ bất kỳ máy nào. Android cần Android NDK/toolchain tương thích, iOS cần toolchain Apple/Xcode trong môi trường được hỗ trợ, còn Linux/Windows/macOS có điều kiện biên dịch native riêng. Cùng source C++ chỉ là một đầu vào; **mỗi binary phải được build đúng triple/ABI và dependency chain**.

## 2. Native plugin khác managed assembly như thế nào?

**Managed plugin** thường là assembly C# (ví dụ `MyGameTools.dll` chứa .NET IL). **Native plugin** là mã máy được compiler tạo cho một nền tảng/CPU cụ thể (ví dụ `ArenaMath.dll` có PE machine x64). Hai file cùng đuôi `.dll` trên Windows nhưng **không thể thay thế nhau**.

| Đặc tính | Managed DLL | Native DLL / .so / .dylib |
| --- | --- | --- |
| Nội dung | .NET/Mono IL và metadata quản lý. | Mã máy, symbols, ABI và thư viện phụ thuộc nền tảng. |
| Cách C# dùng | Tham chiếu assembly/type theo .NET. | `DllImport`/P/Invoke hoặc native callback/binding. |
| CPU architecture | Có thể ít bị ràng buộc cho IL thuần; vẫn có ngoại lệ. | Gắn trực tiếp với x86-64, arm64, v.v. |
| Unity Inspector | Có thể có API/platform restrictions riêng. | Import settings điều khiển Editor load/Player inclusion, CPU/OS. |
| Lỗi thường gặp | Type/assembly resolution, API incompatibility. | Missing binary/export, wrong machine format, native dependency/linking. |

Trước khi chỉnh Plugin Inspector, **xác định file thật**. Một gói SDK có thể chứa cả managed wrapper `VendorClient.dll` và native `VendorCore.dll`. Nếu gán sai nhãn architecture hoặc bỏ nhầm wrapper, mọi lỗi có thể trở thành “DLL cannot be loaded”, dù vấn đề bắt đầu từ việc phân loại file sai.

### Đọc kiến trúc từ binary, không từ tên thư mục

Tên thư mục `x86_64` chỉ là quy ước. Hãy kiểm tra output toolchain hoặc metadata thực tế:

- Windows: PE machine type với công cụ như `dumpbin /headers` hay công cụ đọc PE tương ứng.
- Linux/Android: ELF header với `readelf -h` hoặc `file` từ đúng hệ công cụ.
- macOS/iOS: Mach-O architectures với `lipo -info`, `file`, `otool` và công cụ Apple khi thích hợp.
- Android AAR: kiểm tra thư mục native libraries theo ABI và dependency declarations.

**Không đổi tên thư viện x86-64 thành “arm64”** để qua kiểm tra file path. CPU instructions, calling convention, runtime dependencies và dynamic loader quyết định binary có chạy được hay không.

## 3. Plugin Inspector điều khiển chính xác những gì?

Chọn file binary/plugin asset trong cửa sổ **Project**. Trong **Inspector**, Unity thường hiển thị **Plugin Import Settings** với lựa chọn tương thích platform và những ô phụ như **Editor**, **CPU**, **OS**, **Standalone**, **Android**, **iOS**. Tên và vị trí từng ô phụ thuộc phiên bản Unity và loại plugin.

### Quy trình cấu hình an toàn

1. **Xác định binary:** nó dành cho OS nào, CPU nào, debug/release gì, dynamic/static, có phụ thuộc thư viện native nào?
2. **Bỏ Any Platform** nếu đây là một binary đặc thù, rồi bật **chỉ những platform tương thích**. Đừng để cùng một binary Android `.so` được đánh dấu hỗ trợ cả Windows Editor.
3. **Editor compatibility:** chỉ bật nếu có binary cho **OS và CPU của tiến trình Unity Editor**. Nếu plugin chỉ tồn tại trên iOS device thì **không bật Editor** cho chính file iOS.
4. **Player Include Platforms:** bật đúng target mà file thực sự hỗ trợ. Với cùng một platform, gán đúng **CPU/architecture** nếu Inspector cho phép.
5. **Apply** (nếu Unity version có nút Apply), lưu project và commit file `.meta` tương ứng. Một thay đổi Import Settings chỉ tồn tại trên máy bạn nếu `.meta` chưa được commit.
6. Chạy **Editor smoke** khi Editor có binary tương ứng; sau đó **Player build/runtime smoke** cho từng target. Không coi Inspector đã hiển thị đúng là bằng chứng plugin đã load thành công.

**Cụm “Any Platform” không tự tạo binary cross-platform.** Nó là lựa chọn tương thích/import, không phải compiler hay lớp giả lập CPU. Chỉ dùng khi loại file thực sự có thể được xử lý đa nền tảng theo định dạng và quy tắc Unity version đang dùng; với native machine-code library, mặc định hãy giới hạn chính xác target.

### Editor checkbox không đồng nghĩa Standalone checkbox

Giả sử bạn có `ArenaMath.dll` Windows x86-64:

- **Editor Windows x86-64** cần đánh dấu plugin tương thích **Editor (Windows, x86-64)** nếu code hoặc Editor tooling gọi nó trong Play/Edit Mode.
- **Standalone Windows x86-64 Player** cần đánh dấu plugin tương thích **Standalone/Windows x86-64** để được đóng gói.
- Chỉ bật Editor mà quên Standalone: Play Mode có thể PASS nhưng Player build thiếu file.
- Chỉ bật Standalone mà không bật Editor: Player có thể chạy nhưng **Editor Play Mode** gọi `DllImport` sẽ lỗi (nếu không có stub/fallback).

Đây là **hai đường sử dụng khác nhau**, dù đều chạy trên một máy Windows. Nếu plugin không cần được gọi trong Editor, có thể chủ động loại nó khỏi Editor và chỉ test trong Player, nhưng wrapper C# phải xử lý trường hợp Editor không có native library một cách minh bạch.

## 4. Ma trận hệ điều hành và CPU ABI cần thuộc

| Đích | Dạng binary thường gặp | CPU/ABI phải đúng | Chú ý ở Plugin Inspector |
| --- | --- | --- | --- |
| **Windows Editor** | Native `.dll`. | Thường x86-64 cho Editor hiện đại; xác minh Editor process. | Editor, OS Windows, CPU x86-64 theo options thực tế. |
| **Windows Player** | Native `.dll`. | x86-64 hoặc kiến trúc Player đang build/hỗ trợ. | Standalone Windows, đúng CPU và build target. |
| **Linux Editor/Player** | `libArenaMath.so`. | Linux ELF x86-64/architecture được target hỗ trợ. | Editor Linux hoặc Standalone Linux tương ứng; đúng CPU. |
| **macOS Intel** | `.dylib` hoặc `.bundle` theo cách plugin cung cấp. | Mach-O x86-64. | Editor macOS Intel hoặc macOS Player tương ứng. |
| **macOS Apple Silicon** | `.dylib`/`.bundle`. | Mach-O arm64 hoặc universal binary chứa arm64. | Editor macOS arm64; Mac Player arm64/universal theo build. |
| **Android** | `libArenaMath.so` hoặc AAR chứa native `.so`. | `arm64-v8a`, `armeabi-v7a`, `x86_64`... chỉ khi target thực sự được hỗ trợ. | Android platform, ABI/CPU đúng; **không bật Editor** cho Android SO. |
| **iOS/iPadOS** | Thường static `.a`, framework/XCFramework theo Unity+Xcode version/plugin. | Kiến trúc device/simulator phù hợp, thường arm64 cho device hiện đại. | iOS platform, importer/framework/linker settings; không coi như Editor dylib. |
| **WebGL** | Có native static/linking model và JS interop riêng. | WebAssembly/WebGL pipeline theo Unity hỗ trợ. | Không sao chép desktop DLL/Android SO để chạy trong browser. |

**Tên chính xác “CPU: x86_64/ARM64/AnyCPU” hoặc tùy chọn OS có thể không giống nhau** giữa Unity version và plugin type. Hãy dựa vào kiến trúc **file binary** cùng Player target thực tế, rồi chọn lựa chọn tương ứng. Một file universal macOS có cả x86-64 và arm64 slices có thể phục vụ hai process architectures nếu Unity importer/linker hỗ trợ cấu hình đó; không giả định mọi `.dylib` là universal.

### Đặc biệt: Apple Silicon và Rosetta

Máy Mac có chip Apple Silicon nhưng vẫn có thể chạy **Unity Editor x86-64 dưới Rosetta**, trong khi bản Editor arm64 là process khác. Khi debug lỗi plugin:

1. Kiểm tra **kiến trúc của process Editor đang chạy**, không chỉ loại chip máy.
2. Kiểm tra binary plugin có slice x86-64/arm64 tương ứng.
3. Kiểm tra mọi native dependency mà plugin tải cũng có slice đúng.
4. Kiểm tra **Mac Player architecture** riêng — có thể build target arm64/universal tùy Unity version.
5. Test runtime trên cả Intel Mac và Apple Silicon nếu sản phẩm tuyên bố hỗ trợ cả hai.

**Rosetta không biến dylib Intel thành một slice arm64.** Nếu Editor chạy arm64 native, việc copy thư viện chỉ x86-64 có thể gây lỗi loader. Nếu chạy Editor dưới Rosetta, process x86-64 cần thư viện x86-64 tương ứng. Không trộn arm64 và x86-64 trong cùng một process.

## 5. Sắp xếp binary và file .meta để không chọn nhầm

Một bố cục thư mục minh họa cho plugin ArenaMath:

```text
Assets/
  Plugins/
    ArenaMath/
      Windows/
        x86_64/
          ArenaMath.dll
      Linux/
        x86_64/
          libArenaMath.so
      macOS/
        x86_64/
          libArenaMath.dylib
        arm64/
          libArenaMath.dylib
      Android/
        arm64-v8a/
          libArenaMath.so
        armeabi-v7a/
          libArenaMath.so
      iOS/
        libArenaMath.a
      NativePluginProbe.cs
      ArenaMathBridge.cs
```

**Lưu ý quan trọng:** đây là **cách phân nhóm tài nguyên để dễ review**, không phải bảo đảm Unity sẽ suy ra đúng mọi platform từ các tên thư mục tùy ý. Với thư mục/filename có cấu trúc đặc biệt dưới `Assets/Plugins`, một số Unity versions áp dụng **automatic platform compatibility** theo đường dẫn; với thư mục do nhóm tự đặt, hãy **mở Plugin Inspector của từng binary và kiểm tra Import Settings thực tế**. Không dựa vào tên `Windows/x86_64` mà bỏ qua cấu hình Inspector.

### Một tên library, nhiều binary khác nhau

Khi C# viết `DllImport("ArenaMath")`, tên đó là **logical native library name**; loader/toolchain sẽ tìm file tương ứng theo quy tắc từng platform. Các binary có thể cùng tên trên Linux/macOS/Android nhưng khác bytes và kiến trúc. Unity chọn phần được include theo Plugin Import Settings, không tự thay thế binary chỉ vì tên giống nhau.

**Rủi ro khi có hai file trùng logical name được enable cùng một target:**

- Hai `libArenaMath.so` khác kiến trúc cùng bị chọn cho Android nhưng importer gán ABI sai.
- Một plugin phiên bản cũ trong `Assets/Plugins` và bản mới bên trong AAR cùng cung cấp một tên thư viện.
- Binary desktop x86-64 và arm64 của macOS cùng được bật không đúng CPU/OS khiến Editor/Player nạp file không mong muốn.
- Một SDK package mang bản thư viện riêng khác với binary bạn copy thủ công, dẫn tới symbol hoặc version mismatch.

**Nguyên tắc:** với mỗi tuple **(platform, CPU ABI, plugin logical name, build channel)** chỉ nên có **một nguồn native binary được chọn rõ ràng**, trừ trường hợp platform/toolchain có cơ chế đóng gói multi-architecture được thiết kế và kiểm thử riêng.

### .meta là một phần của bản phát hành

Unity thường lưu Plugin Import Settings trong **file `.meta` tương ứng**. Khi chỉnh Any Platform, Editor compatibility hoặc CPU, hãy kiểm tra `git diff` của `.meta` và commit cùng binary. Nếu binary được quản lý qua Git LFS, runner phải fetch **nội dung nhị phân**, không chỉ con trỏ LFS.

Không commit thư mục `Library/` để “khóa cách plugin được chọn”. Các thông tin cần tái lập nằm trong **project sources/metadata, package versions, native toolchain và build script**, không phải trạng thái import cache của máy cá nhân.

## 6. C++ xuất C ABI ổn định để P/Invoke có thể tìm symbol

Unity C# không tự biết tên C++ class hoặc các symbol bị name mangling. Ranh giới đơn giản và tương đối bền là **C ABI**: xuất các hàm `extern "C"`, định nghĩa kiểu dữ liệu rõ, không để exception C++ đi xuyên qua P/Invoke. Cùng một source phải được **compile riêng** bằng toolchain phù hợp mỗi target.

Tạo file nguồn minh họa **`arena_math.cpp`** bên phía dự án C++:

```cpp
#include <stdint.h>

#if defined(_WIN32)
    #define ARENA_API extern "C" __declspec(dllexport)
    #define ARENA_CALL __cdecl
#else
    #define ARENA_API extern "C" __attribute__((visibility("default")))
    #define ARENA_CALL
#endif

ARENA_API int32_t ARENA_CALL arena_api_version()
{
    return 1;
}

ARENA_API int32_t ARENA_CALL arena_add(int32_t a, int32_t b)
{
    // Chỉ dùng test values không làm signed-int overflow.
    return a + b;
}
```

**Giải thích các dòng có ý nghĩa đối với Unity:**

- `extern "C"` giúp export tên symbol không bị **C++ name mangling**; lớp C# có thể yêu cầu đúng `arena_add`.
- `__declspec(dllexport)` dùng khi tạo Windows DLL, trong khi `visibility("default")` hữu ích với compiler kiểu Clang/GCC nếu bật hidden visibility cho shared libraries.
- `int32_t` khớp kiểu `int` 32-bit của C# cho ví dụ này; **đừng mặc định C++ `long` có cùng kích thước trên Windows/Linux/macOS**.
- `__cdecl` cần được khai báo thống nhất với C# trên Windows khi ABI yêu cầu; trên các platform có quy ước gọi khác, kiểm tra toolchain/ABI thực tế.
- `arena_api_version()` cho phép smoke test xác minh **ABI contract của wrapper**, không chỉ thư viện có load được.
- Hàm không cấp phát bộ nhớ, không trả pointer, không dùng std::string, không throw exception; nhờ vậy bài tập tập trung vào **platform/CPU Import Settings** thay vì ownership phức tạp.

### Nếu API cần chuỗi, mảng hoặc struct?

Trước khi mở rộng ArenaMath, thống nhất **UTF-8/UTF-16, độ dài, cấp phát/giải phóng, ownership, packing, alignment và thread affinity**. Trả `const char*` trỏ tới bộ nhớ đã bị hủy hoặc truyền `std::string` qua P/Invoke dễ tạo lỗi khó tái hiện. Thiết kế một hàm C để copy vào buffer do C# cấp hoặc cặp `Create/Release` với ownership rõ.

**Không để C++ exception vượt qua ranh giới C ABI/P/Invoke.** Bắt lỗi ở native side rồi trả mã lỗi hoặc trạng thái có cấu trúc. Khi cần callback từ native vào C#, giữ delegate đủ lâu, dùng calling convention đúng và xử lý thread; IL2CPP/AOT có yêu cầu riêng, nên không tự suy từ ví dụ `int32_t` đơn giản sang callback phức tạp.

## 7. C# DllImport: một wrapper, nhiều cách liên kết

Tạo **`ArenaMathBridge.cs`** trong runtime assembly của Unity:

```csharp
using System;
using System.Runtime.InteropServices;

public static class ArenaMathBridge
{
    // Đây là ABI version của ArenaMath, không phải Unity Editor version.
    public const int ExpectedNativeAbi = 1;

#if UNITY_IOS && !UNITY_EDITOR
    // iOS static library được liên kết vào Player/Xcode output.
    private const string LibraryName = "__Internal";
#else
    // Windows: ArenaMath.dll
    // Linux/Android: libArenaMath.so
    // macOS: libArenaMath.dylib, nếu được cung cấp đúng import.
    private const string LibraryName = "ArenaMath";
#endif

#if UNITY_EDITOR_WIN || UNITY_EDITOR_OSX || UNITY_EDITOR_LINUX || UNITY_STANDALONE_WIN || UNITY_STANDALONE_OSX || UNITY_STANDALONE_LINUX || UNITY_ANDROID || UNITY_IOS
    [DllImport(LibraryName, EntryPoint = "arena_api_version",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int NativeApiVersion();

    [DllImport(LibraryName, EntryPoint = "arena_add",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int NativeAdd(int a, int b);
#endif

    public static bool TryAdd(
        int a, int b, out int result, out string error)
    {
        result = 0;
        error = null;

#if UNITY_EDITOR_WIN || UNITY_EDITOR_OSX || UNITY_EDITOR_LINUX || UNITY_STANDALONE_WIN || UNITY_STANDALONE_OSX || UNITY_STANDALONE_LINUX || UNITY_ANDROID || UNITY_IOS
        try
        {
            int apiVersion = NativeApiVersion();
            if (apiVersion != ExpectedNativeAbi)
            {
                error = "Incompatible native ABI version.";
                return false;
            }

            result = NativeAdd(a, b);
            return true;
        }
        catch (DllNotFoundException)
        {
            error = "Native library or one of its dependencies not found.";
            return false;
        }
        catch (EntryPointNotFoundException)
        {
            error = "Expected exported C symbol not found.";
            return false;
        }
        catch (BadImageFormatException)
        {
            error = "Native binary format or CPU architecture mismatch.";
            return false;
        }
#else
        error = "ArenaMath native bridge unsupported on this target.";
        return false;
#endif
    }
}
```

**Điều kiện tiên quyết:** để chạy trong **Editor**, phải có và bật binary phù hợp với **host Editor process**. `UNITY_EDITOR_WIN`/`UNITY_EDITOR_OSX`/`UNITY_EDITOR_LINUX` chỉ cho biết compile target/editor host chứ **không tự cung cấp binary**. Nếu thiếu file, `TryAdd` trả `false` và lý do; không được đánh dấu test PASS.

### Vì sao iOS dùng `"__Internal"`?

Trong một workflow phổ biến, iOS native code được **liên kết tĩnh** vào output của Xcode/IL2CPP, nên P/Invoke khai báo `[DllImport("__Internal")]` với đúng symbol. Điều này **khác** với việc loader trên Windows tìm `ArenaMath.dll` hoặc Android tìm `libArenaMath.so`.

**Không tự áp dụng `"__Internal"` cho mọi plugin Apple**: framework động, static framework, XCFramework và cách Unity/Xcode tích hợp chúng có thể có yêu cầu khác nhau theo phiên bản. Trong lab, `__Internal` dùng cho **static iOS C API** đã được thêm đúng vào Xcode build và xuất symbols tương ứng.

### Không nên bắt tất cả lỗi để giả vờ thành công

Wrapper chỉ bắt một số lỗi **liên quan load/export** và trả lý do. Một native crash do memory corruption, ABI mismatch ở mức gọi hàm hoặc sai pointer lifetime **có thể làm toàn bộ Player crash**, không phải mọi lỗi đều chuyển thành `Exception` trong C#. Nếu `NativeApiVersion()` trả 1, điều đó chỉ xác nhận một phần contract; test vẫn phải gọi `arena_add` và các API thực tế mà game dùng.

**Quan trọng:** một thư viện **có mặt** trong Player chưa chắc được **loader tìm thấy**. Search path, package layout, framework embedding, RPATH, symbol visibility và các thư viện mà plugin phụ thuộc đều cần tương thích. `DllImport` phải dùng **logical name/case/symbol** đúng với file thực trên target.

## 8. Thiết lập Editor và Standalone: chọn đúng host và Player

Giả sử nhóm có ba bản ArenaMath cho desktop:

| File | Binary thực | Editor | Standalone Player |
| --- | --- | --- | --- |
| `Windows/x86_64/ArenaMath.dll` | Windows x86-64. | **Windows Editor x86-64: bật**. | **Windows x86-64: bật**. |
| `Linux/x86_64/libArenaMath.so` | Linux x86-64. | **Linux Editor x86-64: bật**. | **Linux x86-64: bật**. |
| `macOS/arm64/libArenaMath.dylib` | macOS arm64. | **macOS Editor arm64: bật**. | **macOS arm64: bật**. |
| `macOS/x86_64/libArenaMath.dylib` | macOS x86-64. | **macOS Editor x86-64: bật**. | **macOS x86-64: bật**. |

Đây là **ma trận mong muốn**; cách hiển thị riêng OS/CPU trong Inspector có thể khác. Nếu Unity version chỉ cho một lựa chọn kiến trúc chung hoặc đang quản lý binary universal, điều chỉnh file import và test theo cơ chế được Unity hỗ trợ. **Không bật cả hai dylib một kiến trúc cho cùng một CPU target.**

### Bài thao tác với Windows DLL

1. Chọn `ArenaMath.dll` Windows x86-64 trong cửa sổ Project.
2. Trong **Plugin Import Settings**, bỏ **Any Platform** cho binary máy cụ thể.
3. Bật **Editor** khi muốn P/Invoke trong Windows Editor; giới hạn **OS = Windows**, **CPU = x86-64/x86_64** theo lựa chọn có mặt.
4. Bật **Standalone Windows** hoặc lựa chọn Windows build target cụ thể; giới hạn CPU x86-64.
5. Tắt Linux, macOS, Android, iOS và platform khác cho file DLL này.
6. Apply, xem diff `.meta`. Chạy Edit/Play Mode probe trên Windows Editor x86-64 rồi build Windows x86-64 Player và chạy probe lần nữa.

### Bài thao tác với Linux SO

Quy trình tương tự nhưng chọn **Editor Linux x86-64** và **Standalone Linux x86-64**, không đánh dấu Windows. File Linux `libArenaMath.so` có thể có các shared-library dependencies khác, cần có mặt trong môi trường Player theo đúng loader search path. **ELF/Linux khác ELF/Android**, dù cùng hậu tố `.so`: thư viện build cho glibc Linux desktop không mặc nhiên chạy được trên Android Bionic.

### Bài thao tác với macOS dylib

Với hai `.dylib` riêng, gán **Editor macOS + CPU slice tương ứng** và **Standalone macOS CPU tương ứng**. Nếu dự án dùng **universal dylib**, xác minh bằng công cụ Mach-O rằng file có cả x86-64 và arm64, sau đó kiểm tra importer không loại nhầm một target. Trên macOS còn có **code signing/hardened runtime/library validation**, đường dẫn dependent dylib (`@rpath`/`@loader_path`) và ứng dụng notarization khi phát hành; một file load được trong Editor có thể bị chặn khi chạy Player đã ký.

**Một ca rất hay gặp:** build macOS Player universal nhưng chỉ đóng gói một dylib arm64. Trên Apple Silicon Player chạy, còn Intel Mac báo lỗi plugin. Cần test **hai CPU slices** hoặc đóng gói binary universal theo workflow tương thích. Không dùng máy Apple Silicon chạy thành công để xác nhận toàn bộ macOS support.

## 9. Android: ARM64, ARMv7, x86_64 và AAR

Android có **ABI** được đóng gói cho thư viện native. Tên phổ biến là:

- `arm64-v8a`: ARM 64-bit, thường là ABI quan trọng cho Android mobile hiện đại.
- `armeabi-v7a`: ARM 32-bit, chỉ cung cấp nếu build target/app thực sự còn hỗ trợ.
- `x86_64`: x86-64, hữu ích cho một số Android emulator/device tương ứng; **không** phải bản Linux desktop.

**Tính tương thích là phép giao:** nếu Player có native code cho arm64-v8a, mọi `.so` được gọi trên Android ARM64 cũng phải có bản phù hợp; một plugin chỉ chứa `armeabi-v7a` không tự được nạp vào process arm64. Tùy cách build Android, Unity/Gradle có thể đóng gói ABI riêng qua App Bundle hoặc APK; kiểm tra đầu ra thay vì suy từ tên file.

### Hai cách nhận native binary

| Cách | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **SO trực tiếp** | `Assets/Plugins/Android/arm64-v8a/libArenaMath.so`. | Plugin Inspector Android, CPU ABI, file nằm đúng vị trí package. |
| **AAR** | Android SDK/plugin bundle chứa `jni/arm64-v8a/libArenaMath.so`. | Android manifest/Gradle merge, JNI deps, duplicate libraries, minSdk/ABI. |

Một AAR còn có thể chứa **Java/Kotlin bridge, resources, Android manifest, transitive Gradle deps**. Đừng copy `.so` từ AAR ra ngoài và giữ cả hai bản đang được package; duplicate name có thể gây xung đột hoặc khiến app dùng phiên bản native khác kỳ vọng.

### Thiết lập Inspector cho Android SO

1. Build bằng **Android NDK đúng với Unity/Gradle setup**; tạo từng bản `libArenaMath.so` theo ABI hỗ trợ.
2. Import mỗi file `.so` vào project theo bố cục đã chọn, mở từng Plugin Inspector.
3. **Không bật Editor**, không bật Standalone Windows/macOS/Linux cho binary Android.
4. Chọn **Android**, xác nhận CPU/ABI đúng. Nếu importer đọc ABI từ folder convention, vẫn kiểm tra giá trị thực.
5. Trong **Player Settings → Target Architectures**, chỉ chọn các kiến trúc app thật hỗ trợ và đã có native dependencies phù hợp. Không tự cho rằng ARM64 player có thể dùng một thư viện chỉ ARMv7.
6. Build **APK/AAB** theo đúng kênh phân phối; xem native libraries trong artifact theo `lib/<abi>/` hoặc layout tương ứng của bundle.
7. Cài lên **thiết bị ARM64 thật**; gọi `arena_api_version` và `arena_add(7,5)`, mong đợi **1** và **12**.
8. Nếu có emulator x86_64, test riêng ABI đó; không đánh PASS x86_64 nếu project chỉ cung cấp arm64-v8a.

### Native dependencies Android cần lưu ý

`libArenaMath.so` có thể phụ thuộc `libc++_shared.so` hoặc một thư viện thứ ba khác. Nạp `libArenaMath.so` thất bại đôi khi vì **dependency thiếu**, không phải ArenaMath chính thiếu. Kiểm tra dynamic section của ELF (`readelf -d` khi có toolchain) và log `dlopen failed` từ Android Logcat. Đừng cho rằng mọi dependency native đều được Unity tự thêm; cách đóng gói phụ thuộc NDK/toolchain/plugin packaging.

**Kiểm tra thêm:** min Android OS/SDK, Gradle/AAR version conflicts, target ABI, stripping native symbols, và đường đi JNI nếu native library cần Java API. Một `.so` build cho Android ARM64 **không chạy trong Windows Unity Editor**, kể cả khi cài Android Build Support.

## 10. iOS: static library, framework và liên kết Xcode

iOS thường dùng native plugin theo mô hình **liên kết vào Xcode Player project**. Một thư viện static `libArenaMath.a` cho iOS device cần:

- Được build bằng **iOS target SDK/toolchain đúng kiến trúc** (ví dụ arm64 device), không phải macOS arm64 hoặc Android arm64.
- Được đánh dấu **iOS-only** trong Plugin Inspector; **không dùng như Editor macOS dylib**.
- Có symbol C `arena_api_version`, `arena_add` được đưa vào binary cuối, phù hợp `[DllImport("__Internal")]` trong lab.
- Được thêm/link đúng vào Xcode project do Unity tạo, với library search paths, frameworks và build phases phù hợp.
- Có signing/entitlements, minimum deployment target và dependencies tương thích với bản app.

**Cùng CPU arm64 không có nghĩa cùng platform ABI.** Một binary macOS arm64 Mach-O không thể chỉ đổi extension thành `.a` rồi mang vào iOS Player. Phải build cho **target Apple platform đúng**, có SDK/platform metadata tương ứng.

### Framework và XCFramework

Một SDK iOS có thể cung cấp `.framework` hoặc `.xcframework` chứa các biến thể device/simulator. Cách Unity nhận/import, thêm vào Xcode, embed/sign static/dynamic frameworks **tùy Unity version và cấu trúc plugin**. Hãy kiểm tra tài liệu Unity và nhà cung cấp SDK đang sử dụng. Với **simulator**, CPU và platform slice có thể khác **iPhone device** dù cùng tên arm64; chọn đúng slice từ XCFramework, không chỉ xem `lipo -info` rồi khẳng định tương thích.

**Trong lab:** chỉ dùng `libArenaMath.a` cho iOS device, `DllImport("__Internal")` khi build iOS Player, và một binary `libArenaMath.dylib` riêng cho macOS Editor (nếu cần test trong Editor trên Mac). Không tải một static iOS `.a` như thư viện động trong macOS Editor.

### Build iOS từ Unity không có nghĩa đã hoàn tất validation

Unity xuất Xcode project hay build Player tùy version/workflow; **Xcode compile/link, ký số, cài lên thiết bị và gọi API thực** mới xác nhận plugin chạy. Một plugin có thể có đúng Import Settings nhưng thiếu framework dependency hoặc export symbol khiến Xcode báo `Undefined symbols`; đây là vấn đề **linking**, không phải `DllNotFoundException` đơn giản ở runtime.

## 11. Những cờ Import Settings dễ bị hiểu nhầm

| Cờ/thiết lập | Ý nghĩa cần nhớ | Sai lầm phổ biến |
| --- | --- | --- |
| **Any Platform** | Cho phép asset/plugin phù hợp nhiều platform theo importer; có thể có excludes. | Tin rằng file mã máy sẽ tự biên dịch sang mọi CPU. |
| **Editor** | Plugin có thể được dùng bởi Editor host được chọn. | Tưởng Editor Windows có thể nạp Android SO khi đang chọn Android build target. |
| **Standalone/Windows/macOS/Linux** | Plugin được xét đóng gói cho desktop Player phù hợp. | Bật Standalone nhưng không hạn CPU, package nhầm binary. |
| **Android / CPU** | Chọn Android binary/ABI phù hợp. | Gắn ARMv7 SO vào ARM64 Player và mong loader tự đổi kiến trúc. |
| **iOS** | Native plugin được thêm vào iOS build/link pipeline phù hợp. | Dùng Windows DLL hoặc macOS dylib cho iOS chỉ vì tên giống. |
| **Load on startup / preload** nếu được hỗ trợ | Điều khiển thời điểm loader được yêu cầu tải plugin. | Nghĩ preload có thể sửa thiếu dependency/sai ABI; đôi khi chỉ khiến crash sớm hơn. |
| **Reference validation / Editor compatibility** với managed plugin | Có thể liên quan đến managed assemblies khác native plugin. | Áp tùy chọn managed assembly như cách chữa native library load failure. |

**Một số tùy chọn ở trên không xuất hiện trên mọi định dạng plugin** và có thể được Unity tự điền theo đường dẫn/metadata. Không cố ép file `.a` có đúng UI như `.dll`. Luôn chọn **asset thực trong Project, xem Import Settings và diff .meta**.

### Một checklist trong pull request

Khi thêm hoặc nâng một binary, tác giả PR nên mô tả:

1. **Nguồn C++/SDK version và build commit** tạo binary; checksum/release manifest.
2. **Platform + CPU/ABI** của mỗi file; công cụ xác minh binary header.
3. Các Plugin Inspector flags đã bật/tắt cho **Editor** và **Player**.
4. Danh sách **native dependencies**, runtime libraries, frameworks và điều kiện load.
5. C# `DllImport` logical name, symbol export, calling convention và ABI version.
6. Kết quả **Editor host smoke** và **Player/device smoke**, nêu rõ **Not Tested** nếu chưa có thiết bị.
7. Kế hoạch thay thế/rollback binary cũ, tránh giữ **hai bản plugin trùng tên cùng target**.

Không đưa API keys, signing certificates, private source code không được phép hoặc credentials build của vendor vào log/binary manifest. Tên plugin/version/architecture và mã lỗi là đủ để hỗ trợ điều tra hầu hết ca import.

## 12. Smoke test: gọi native API trong Editor và trong Player

Gắn `ArenaNativeSmoke.cs` lên một GameObject trong scene `NativePluginLab`. **Đưa scene vào Scenes In Build/Build Profiles** để Player luôn gọi plugin khi khởi động:

```csharp
using UnityEngine;

public sealed class ArenaNativeSmoke : MonoBehaviour
{
    [SerializeField] private int left = 7;
    [SerializeField] private int right = 5;
    [SerializeField] private int expected = 12;

    private void Start()
    {
        Debug.Log(
            "[NATIVE_SMOKE_START] unity=" + Application.unityVersion +
            ", platform=" + Application.platform +
            ", processBits=" + (System.IntPtr.Size * 8) +
            ", processor=" + SystemInfo.processorType);

        if (!ArenaMathBridge.TryAdd(
            left, right, out int actual, out string error))
        {
            Debug.LogError(
                "[NATIVE_SMOKE_FAIL] load/invoke: " + error);
            return;
        }

        if (actual != expected)
        {
            Debug.LogError(
                "[NATIVE_SMOKE_FAIL] expected=" + expected +
                ", actual=" + actual);
            return;
        }

        Debug.Log("[NATIVE_SMOKE_PASS] ArenaMath result=" + actual);
    }
}
```

**Điểm mạnh:** ca test gọi cả `arena_api_version()` (qua `TryAdd`) và `arena_add(7,5)`, rồi kiểm tra **ABI = 1** và **result = 12**. Nếu thư viện load được nhưng export sai hoặc phiên bản API không khớp, smoke test thất bại rõ ràng. Dấu `[NATIVE_SMOKE_PASS]` trong **Player log** là bằng chứng tốt hơn việc chỉ thấy tên file trong thư mục build.

**Giới hạn:** `IntPtr.Size * 8` chỉ cho biết **bitness của process**, không phân biệt x86-64 với ARM64. `SystemInfo.processorType` là thông tin mô tả thiết bị/hardware do Unity báo, không thay thế xác minh CPU slice trong binary và target ABI. Khi cần bằng chứng kiến trúc, dùng metadata PE/ELF/Mach-O cùng build manifest.

### Bốn test nên chạy

1. **Editor Windows x86-64**: plugin Windows Editor bật, Play Mode thấy `PASS`.
2. **Windows x86-64 Player**: plugin Standalone bật, chạy executable thấy `PASS`.
3. **Android ARM64 Player**: plugin Android arm64-v8a bật, kiểm tra Logcat thấy `PASS`; không tính Editor Android-targeted Play Mode như một test thiết bị.
4. **macOS hoặc iOS**: chạy riêng trên platform/architecture có binary phù hợp. Nếu thiếu máy Mac/iPhone hoặc signing, ghi **Not Tested**; tuyệt đối không suy PASS từ Windows Editor.

**Không đánh dấu PASS nếu chỉ không có exception.** Đọc marker thực sự, assert kết quả và thống nhất runtime ABI version. Cần một test **release-like Player** nữa vì Development Build, scripting defines, code stripping và native packaging có thể khác bản phát hành.

### Kiểm tra Import Settings bằng Editor script chỉ đọc

Ngoài Inspector thủ công, có thể tạo một **Editor-only menu** để xem nhanh plugin được chọn. Code minh họa dưới đây **không sửa import settings**:

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public static class ArenaPluginImportAudit
{
    [MenuItem("Tools/ArenaMath/Inspect Selected Plugin")]
    public static void InspectSelected()
    {
        Object selection = Selection.activeObject;
        if (selection == null)
        {
            Debug.LogWarning("Select a plugin asset first.");
            return;
        }

        string path = AssetDatabase.GetAssetPath(selection);
        PluginImporter importer =
            AssetImporter.GetAtPath(path) as PluginImporter;

        if (importer == null)
        {
            Debug.LogWarning("Not a PluginImporter: " + path);
            return;
        }

        Debug.Log(
            "[NATIVE_IMPORT] path=" + path +
            ", any=" + importer.GetCompatibleWithAnyPlatform() +
            ", editor=" + importer.GetCompatibleWithEditor() +
            ", win64=" + importer.GetCompatibleWithPlatform(
                BuildTarget.StandaloneWindows64) +
            ", android=" + importer.GetCompatibleWithPlatform(
                BuildTarget.Android) +
            ", ios=" + importer.GetCompatibleWithPlatform(
                BuildTarget.iOS));
    }
}
#endif
```

**Lưu ý:** API `PluginImporter`/`BuildTarget` và khả năng đọc dữ liệu CPU/OS có thể khác theo Unity version. Script trên chỉ đọc **cờ tương thích tổng quát**, **không xác nhận CPU ABI** hoặc editor-specific OS/CPU details. Muốn audit hoàn chỉnh, cần đọc cả dữ liệu platform-specific của importer theo API phiên bản Unity đang dùng và đối chiếu với **binary header**, không chỉ nhìn ba boolean. Khi áp dụng vào project, chạy thử compile menu này trong Editor version đã khóa.

## 13. Chẩn đoán theo tầng: load, symbol, ABI hay logic?

Một thông báo “DllNotFound” có thể che nhiều nguyên nhân. Lần lượt xác định **lỗi xảy ra ở import time, native dynamic load, symbol resolution hay sau khi đã gọi hàm**:

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| `DllNotFoundException: ArenaMath` trong Editor | Chưa có binary host, Editor unchecked, đường import sai hoặc dependency thiếu. | Plugin Inspector **Editor OS/CPU**, file thực, loader diagnostics. |
| `DllNotFoundException` chỉ trên Player | Standalone/Android unchecked, binary không được package, search path sai. | Nội dung artifact + player/import settings + device logs. |
| `BadImageFormatException` trên Windows | DLL managed/native bị nhầm loại, sai bitness/PE machine, file hỏng. | Binary header, process architecture, plugin type và dependencies. |
| `EntryPointNotFoundException: arena_add` | Export C symbol sai tên, C++ name mangling, version contract khác. | `dumpbin /exports`, `nm`/`objdump` hoặc symbol tools theo platform. |
| Android Logcat báo `dlopen failed` | Missing `.so`, ABI sai, phụ thuộc native thiếu hoặc min SDK không phù hợp. | `lib/<abi>/` trong APK/AAB, `readelf`, Logcat dynamic loader message. |
| iOS Xcode báo `Undefined symbols` | Static library/framework không link, symbol thiếu, target/slice sai. | Xcode link phase, `nm`, architecture, `__Internal` contract. |
| macOS báo `mach-o, but wrong architecture` | Dylib không có slice của Editor/Player process. | `lipo -info`, `file` và process architecture. |
| macOS báo `code signature invalid` | Plugin/linking/codesign/hardened runtime không phù hợp. | Signing/entitlements, `@rpath` và Player notarization pipeline. |
| Editor PASS nhưng IL2CPP Player crash | ABI, pointers/packing, AOT callback hoặc native bug. | Native stack trace/symbolication, release-like Player, API contract. |
| API version trả 2 nhưng wrapper đợi 1 | C++ và C# build không cùng ABI contract. | Binary revision/build manifest; dừng gọi API không tương thích. |
| Kết quả cộng sai nhưng không exception | Calling convention/signature/layout/các phép tính khác nhau. | Minimal C/C# test với giá trị đơn giản, type widths. |

### Ví dụ xử lý một lỗi không theo giả định

**Hiện tượng:** Windows Editor gọi `ArenaMathBridge.TryAdd(7,5)` thành công, nhưng Android ARM64 Player trả `DllNotFoundException`.

1. Xác nhận **Player build target = Android**, target ABI có arm64-v8a và thiết bị thực đúng kiến trúc.
2. Kiểm tra `libArenaMath.so` là **ELF Android ARM64** bằng toolchain, không phải Linux x86-64 .so chỉ được đổi tên.
3. Mở Plugin Inspector file SO: **Android enabled, Editor disabled, CPU = ARM64/arm64-v8a** theo importer.
4. Mở artifact APK/AAB và xác nhận native library có trong `lib/arm64-v8a/` hoặc phần gói ABI tương ứng.
5. Đọc Logcat **toàn bộ dòng dynamic loader**; nếu nó nói thiếu thư viện phụ thuộc, phải package dependency đúng, không copy thêm bản ArenaMath trùng tên.
6. Gọi smoke lại trên thiết bị, xác nhận `NATIVE_SMOKE_PASS`. Nếu lỗi chỉ xuất hiện trong Release, so Development/Release, stripping, Android symbols và toolchain.

**Không giải quyết bằng việc bật Any Platform cho tất cả binary.** Cách đó có thể làm Unity chọn nhiều file sai, khiến lỗi từ Android lan sang Windows/macOS hoặc gây duplicate native library.

### Cách đọc symbol và dependency

| Platform | Kiểu kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Windows | `dumpbin /exports ArenaMath.dll`, `dumpbin /dependents`, công cụ phân tích PE. | `arena_add`/`arena_api_version` có export đúng, phụ thuộc DLL nào. |
| Linux | `readelf -h`, `readelf -d`, `nm -D`. | Architecture, needed shared objects, symbols public. |
| Android | NDK `readelf` và Logcat trên đúng thiết bị/ABI. | ELF target và lỗi `dlopen` có thật. |
| macOS | `file`, `lipo -info`, `otool -L`, `nm`. | Mach-O slices, dynamic dependencies và symbols. |
| iOS | Xcode build/link logs, `nm` của static library, toolchain platform metadata. | Export C symbol, static linkage, đúng device/simulator slice. |

**Không chạy lệnh phân tích binary trong bài này**; đây là hướng dẫn cho người học. Khi làm dự án thật, công cụ có thể nằm trong Visual Studio, Xcode hoặc Android NDK và cú pháp thay đổi theo môi trường. Tránh tin một file mang tên `libArenaMath.so` “chắc chắn đúng” khi chưa xem header và ABI.

## 14. CI, build matrix và quan sát hiệu năng native plugin

Một pipeline CI tốt không chỉ copy file DLL/SO vào `Assets/Plugins`. Nó phải biết **binary nào được tạo từ source/SDK nào, được đánh dấu platform nào, và đã được kiểm chứng trên runtime nào**.

### Ma trận release tối thiểu

| Job/test | OS build host | Player target | Binary native cần có | Bằng chứng PASS |
| --- | --- | --- | --- | --- |
| **Editor smoke Windows** | Windows x86-64. | Windows Editor x86-64. | `ArenaMath.dll` x86-64; Editor enabled. | `NATIVE_SMOKE_PASS` khi Play. |
| **Windows Player smoke** | Windows toolchain phù hợp. | Standalone Windows x86-64. | `ArenaMath.dll` x86-64; Standalone enabled. | Player log PASS; output đủ file. |
| **Linux Editor/Player** | Linux toolchain tương thích. | Linux x86-64. | ELF `libArenaMath.so` Linux; target đúng. | Editor/Player load đúng symbol. |
| **macOS Intel/Apple Silicon** | macOS/Xcode toolchain phù hợp. | macOS x86-64 và arm64 nếu hỗ trợ cả hai. | Dylib x86-64/arm64 hoặc universal có slices. | Chạy trên cả process/device architecture yêu cầu. |
| **Android ARM64** | Host + Unity Android modules/NDK phù hợp. | Android arm64-v8a, IL2CPP khi chọn. | Android ELF `libArenaMath.so` arm64-v8a. | APK/AAB chứa SO; Logcat PASS trên device. |
| **Android ARMv7** nếu còn hỗ trợ | Host + Android toolchain. | Android armeabi-v7a. | SO đúng ARMv7 và dependencies. | Thiết bị tương ứng có PASS; nếu không hỗ trợ thì N/A. |
| **iOS device** | macOS/Xcode. | iOS arm64 device. | iOS static library/framework đúng slice. | Xcode link + device log PASS. |
| **Release-like smoke** | Host theo target. | Cùng backend/stripping/ABI như release. | Binary đúng phiên bản được duyệt. | Không crash, đúng kết quả, log/telemetry đầy đủ. |

**Không điền PASS thay cho chưa kiểm thử.** Nếu đội không có iPhone hay Intel Mac, đánh **Not Tested** và ghi rủi ro/phương án test qua thiết bị hoặc đối tác phù hợp. Một lần build iOS thành công chưa chứng minh runtime trên device.

### Tạo plugin manifest đi kèm artifact

Mỗi version ArenaMath nên có manifest do pipeline tạo/lưu cạnh artifact, chẳng hạn:

```json
{
  "plugin": "ArenaMath",
  "abiVersion": 1,
  "sourceCommit": "example-commit-sha",
  "binaries": [
    {
      "file": "ArenaMath.dll",
      "platform": "Windows",
      "cpu": "x86_64",
      "sha256": "computed-by-ci"
    },
    {
      "file": "libArenaMath.so",
      "platform": "Android",
      "cpu": "arm64-v8a",
      "sha256": "computed-by-ci"
    },
    {
      "file": "libArenaMath.a",
      "platform": "iOS",
      "cpu": "arm64-device",
      "sha256": "computed-by-ci"
    }
  ]
}
```

**Đây là schema minh họa**, `example-commit-sha` và `computed-by-ci` là **chỗ trống có giải thích**, không phải giá trị hash thật hoặc file cần nhập nguyên vào Unity. Khi triển khai, pipeline phải điền source commit và hash SHA-256 thực của **từng binary**, không sao chép placeholder vào báo cáo release.

### Kiểm tra đầu vào rồi mới build Player

1. **Git clean checkout:** lấy đúng binary, `.meta`, assembly/script và Git LFS objects nếu có.
2. **Binary header check:** đúng PE/ELF/Mach-O và CPU ABI theo metadata version control.
3. **Import-settings audit:** dùng Inspector/API Editor được hỗ trợ để bảo đảm mỗi file chỉ được bật trên đúng platform và CPU; không có duplicate logical library name cho cùng target.
4. **C++/C# ABI check:** symbol name, calling convention, int/struct widths và API version đều đúng.
5. **Unity compile + Player build:** chạy đúng Editor/build target, IL2CPP/Mono options, native dependencies.
6. **Artifact inspection:** kiểm tra plugin nằm ở package/Xcode/Android ABI thực, không chỉ có trong `Assets`.
7. **Runtime smoke:** chạy Player trên device/host phù hợp; parse `NATIVE_SMOKE_PASS` và coi `NATIVE_SMOKE_FAIL` là thất bại job.
8. **Quản lý phiên bản:** lưu package/Unity/NDK/Xcode/compiler versions, logs, build report và artifact hash.

### Caching native binaries

Nếu CI cache output C++ cho nhanh, cache key nên phụ thuộc **source commit, compiler/toolchain, OS target, architecture, build flags, SDK version và ABI version**. Một cache khóa theo tên file `ArenaMath.dll` là chưa đủ; có thể trả bản x86-64 cũ trong job mới hoặc bản ARM64 build bằng NDK khác. **Trước release**, ít nhất có một tuyến clean build không phụ thuộc cache để phát hiện missing source/dependency.

### Đo hiệu năng ở ranh giới P/Invoke

Một hàm cộng hai số không phải benchmark đại diện cho plugin xử lý âm thanh, ảnh hay AI. Mỗi lần P/Invoke có **marshalling/call overhead**, vì vậy gọi hàng nghìn lần mỗi frame cho các phần tử riêng lẻ có thể kém hiệu quả hơn **batching dữ liệu**. Ngược lại một native operation lớn có thể giảm chi phí C# nhưng tốn CPU/GPU, allocations hoặc khóa thread.

| Cần đo | Công cụ/hướng tiếp cận | Vì sao? |
| --- | --- | --- |
| **Tổng thời gian tính toán** | `Stopwatch` phù hợp và Unity Profiler markers quanh call đồng bộ. | Xác minh lợi ích của native processing; ghi warm-up. |
| **Main Thread stalls** | Unity Profiler CPU Timeline trên Player. | Native call đồng bộ có thể chặn frame dù mã C# rất ít. |
| **Managed allocations** | GC Alloc và profiler sampling. | Marshalling chuỗi/mảng/delegate có thể phát sinh cấp phát. |
| **Native memory** | Memory Profiler + OS/process memory, công cụ native. | Memory cấp phát ở C++ có thể không xuất hiện như managed GC. |
| **Throughput** | Số operation/giây, batch size và độ trễ p95/p99. | Một lần gọi đơn giản không phản ánh thực tế gameplay. |
| **Crash/hang** | Symbolicated native stack và Player logs. | Native use-after-free/data race thường không thành C# exception. |

Đo cùng **plugin version, CPU architecture, device, backend, build config và workload**. Không suy rằng binary ARM64 luôn nhanh hơn x86-64 trên hai thiết bị khác nhau; CPU, nhiệt độ, cache và hệ điều hành thay đổi. Với game Unity, chuẩn thành công cuối cùng là **chức năng ổn định + frame pacing/memory đáp ứng ngân sách** trên Player đích.

## 15. Bài thực hành: ArenaMath Multi-Platform Import Lab

**Bối cảnh:** nhóm đang làm game Unity có một thư viện C++ xử lý tính toán nhanh. Người A phát triển trên Windows Editor x86-64; nhóm phát hành Windows x86-64 và Android ARM64 trước, sau đó mở rộng macOS Apple Silicon/Intel và iOS. Nhiệm vụ của bạn là bảo đảm Unity **không cố tải sai binary trên Editor** và **không bỏ sót binary trong Player**.

### Bộ dữ kiện và yêu cầu cố định

| Thành phần | Dữ kiện của bài |
| --- | --- |
| C++ API | `arena_api_version() = 1`, `arena_add(7,5) = 12`. |
| C# bridge | `ArenaMathBridge.TryAdd(7,5,...)`, `ExpectedNativeAbi = 1`. |
| Smoke scene | `NativePluginLab`, có `ArenaNativeSmoke` chạy trong `Start()`. |
| Windows Editor | Windows x86-64, cần `ArenaMath.dll` build cho host. |
| Windows Player | Standalone Windows x86-64, cần đúng DLL và dependencies. |
| Android Player | ARM64 (`arm64-v8a`), cần Android SO, không dùng bản Linux SO. |
| macOS | Intel x86-64 và Apple Silicon arm64 **nếu phạm vi sản phẩm yêu cầu**. |
| iOS | arm64 device, static `libArenaMath.a` và `DllImport("__Internal")` trong lab. |
| Kiểm chứng | Binary header, Plugin Inspector/.meta, Player artifact, `NATIVE_SMOKE_PASS`. |
| Báo cáo | PASS/FAIL/Not Tested cho từng OS/CPU và lý do lỗi nếu có. |

### Phần A — tạo binary tương thích

1. Dùng source C++ ở mục 6, tạo hai exports `arena_api_version` và `arena_add`. Kiểm tra symbol có đúng tên C, không bị C++ name mangling.
2. Biên dịch Windows x86-64 DLL và Android arm64-v8a SO bằng **toolchain của từng platform**. Nếu không có compiler/NDK phù hợp, **không giả tạo binary**; ghi rõ **Build Not Performed** và tiếp tục với phần cấu hình có thể kiểm tra trên metadata.
3. Với các target mở rộng, tạo Linux x86-64 SO, macOS x86-64/arm64 dylib hoặc universal dylib, iOS arm64 static library bằng toolchain tương ứng.
4. Thu architecture evidence từ PE/ELF/Mach-O header và export symbols, ghi kết quả vào bảng. Không đổi tên file để ngụy tạo CPU support.

### Phần B — thiết lập Plugin Inspector

5. Import binary theo bố cục mục 5. Với từng file, bỏ **Any Platform** khi cần và bật platform/CPU đúng; riêng Android SO và iOS static library **tắt Editor compatibility**.
6. Với DLL Windows, bật **Editor Windows x86-64** và **Standalone Windows x86-64**. Mở Inspector lần hai để xác minh thay đổi đã được Apply.
7. Với macOS dylib, gắn Editor/Player support cho đúng slice; nếu có universal binary, xác minh cả hai architecture ở binary header rồi chọn config mà Unity version hỗ trợ.
8. Commit binary + `.meta`, kiểm tra diff không vô tình bật platform khác hoặc đồng thời include hai bản trùng tên cho một target.

### Phần C — gọi plugin trong Editor và Windows Player

9. Gắn `ArenaMathBridge`/`ArenaNativeSmoke`, tạo scene `NativePluginLab` và đưa vào Scenes In Build.
10. Nhấn Play trên **Windows Editor x86-64**, kiểm tra `NATIVE_SMOKE_PASS` với kết quả 12, ABI version 1.
11. Build Windows Standalone x86-64 Player. Kiểm tra DLL/native dependencies thực có trong output, chạy Player và đọc log. **Editor PASS không thay thế bước này**.
12. **Thử sai có kiểm soát ở branch lab:** tạm tắt Standalone support cho Windows DLL, build lại và ghi runtime lỗi. Sau đó khôi phục đúng settings, không merge bản lỗi.

### Phần D — kiểm tra Android và iOS

13. Đặt `libArenaMath.so` Android ARM64 vào đúng plugin setup, chọn Android và CPU arm64-v8a. Đảm bảo **Android target architectures** chứa ARM64 và plugin dependencies tương thích.
14. Build APK/AAB, xác minh SO nằm trong artifact theo ABI; cài trên Android ARM64 và kiểm tra Logcat `NATIVE_SMOKE_PASS`. Nếu loader báo thiếu `libc++_shared.so`, kiểm tra dependencies thay vì bật Any Platform.
15. Nếu có macOS/iOS toolchain và thiết bị, build theo target thực tế: macOS dylib đúng Editor/Player process; iOS static library qua Xcode và `__Internal`. Nếu không, ghi **Not Tested** kèm nguồn lực còn thiếu.
16. Test release-like build với same API, so build output và runtime khi nâng ABI version từ 1 sang 2 trên bản C++ thử: wrapper phải **từ chối phiên bản không tương thích**, không ghi PASS.

### Phần E — lưu chứng cứ và kiểm thử hồi quy

17. Tạo manifest plugin có **ABI version, source commit, OS/CPU, compiler/SDK và checksum thật** khi có binary.
18. Lặp lại kiểm thử khi nâng Unity Editor, Android NDK, Xcode hoặc SDK vendor. Kiểm tra `.meta` có bị reset importer settings do reimport hay không.
19. Đo startup/plugin load, một workload native có ý nghĩa và frame p95/p99 trên Player nếu plugin được dùng trong game thật.

### Phiếu báo cáo

| Test ID | Target | Import config đúng? | Runtime expected | Bằng chứng |
| --- | --- | --- | --- | --- |
| **N01** | Windows Editor x86-64 | Editor Windows + CPU đúng. | ABI 1, sum 12. | Console log. |
| **N02** | Windows Player x86-64 | Standalone Windows + CPU đúng. | `NATIVE_SMOKE_PASS`. | Build output + Player log. |
| **N03** | Android Player ARM64 | Android + arm64-v8a. | `NATIVE_SMOKE_PASS`. | APK/AAB ABI + Logcat. |
| **N04** | Linux Player x86-64 (mở rộng) | Linux SO được chọn. | ABI 1, sum 12. | Runtime log/header. |
| **N05** | macOS Player Intel (mở rộng) | Dylib x86-64/universal đúng slice. | PASS nếu test thực. | Binary header + log. |
| **N06** | macOS Player Apple Silicon (mở rộng) | Dylib arm64/universal đúng slice. | PASS nếu test thực. | Binary header + log. |
| **N07** | iOS arm64 device (mở rộng) | iOS static lib/link đúng. | ABI 1, sum 12. | Xcode/device log. |
| **N08** | Android plugin bị tắt có chủ đích | Android unchecked (branch test). | Build/runtime bị phát hiện FAIL, tùy cách link. | CI/import/load diagnostics. |
| **N09** | ABI version C++ đổi thành 2 | Import đúng nhưng ABI khác. | Wrapper báo không tương thích. | `TryAdd` status/log. |
| **N10** | Source/ABI/release manifest | OS/CPU/hash được ghi thật. | Không trùng logical name cùng target. | PR diff + manifest. |

**Tiêu chí đạt:** với mỗi target **thực sự được kiểm thử**, binary có kiến trúc phù hợp, Editor và Player platform settings được tách đúng, smoke thực hiện được hai native symbols và trả đúng kết quả. Những target chưa có công cụ/thiết bị phải ghi **Not Tested**, không giả định việc chọn CPU trong Plugin Inspector đã chứng minh binary chạy được.

## 16. Quy tắc thiết kế và các bẫy khi vận hành plugin nhiều nền tảng

### Thay đổi nào bắt buộc phải phát Player mới?

Native plugin thường là **mã máy được đóng gói cùng ứng dụng**, không phải asset thông thường. Nếu thay `ArenaMath.dll` hoặc `libArenaMath.so` để sửa logic, bạn đang thay **mã thực thi**. Với đa số kênh game mobile/desktop thông thường, cần **build, ký và phát Player hoặc bản vá ứng dụng** theo quy định platform; không coi việc upload một SO lên CDN như cập nhật Addressables an toàn. Một prefab mới cũng không thể tự làm Editor/Player có hàm native `arena_add` nếu binary chưa được cài.

Một game đã phát hành có thể dùng nhiều cách cập nhật tùy kênh, nhưng **kiểu file, chính sách phân phối mã thực thi và cách loader làm việc** đều phải được xác minh. Nếu dự án chỉ cần đổi texture/audio/prefab, hãy dùng luồng content update phù hợp thay vì trộn executable plugin mới vào AssetBundle. Nếu thay logic native, **quản lý version/rollback như code release**.

### Đừng để số version thay thế kiểm thử ABI

`arena_api_version = 1` giúp phát hiện wrapper lệch thế hệ API, nhưng cùng số ABI vẫn có thể chứa bug hoặc khác biệt:

- Hàm đổi kiểu tham số mà quên tăng ABI version.
- Struct packing/alignment khác giữa MSVC và Clang.
- `sizeof(long)` khác giữa nền tảng, hoặc thư viện dùng `bool`/`char` không thống nhất marshalling.
- Callback gọi trên thread không an toàn cho Unity API.
- Native memory được giải phóng trước khi C# dùng.
- Một bản plugin cần native dependency khác không được package.

Do đó **ABI version + exported-symbol test + hành vi smoke + Player tests** là những phép kiểm bổ sung cho nhau, không cái nào thay thế tất cả.

### Ownership và vòng đời cần có tài liệu

Một API native thực tế có thể giữ state lâu hơn một lời gọi:

| Ranh giới | Quy tắc |
| --- | --- |
| **Khởi tạo** | Một owner ở Bootstrap/service adapter; tránh mỗi prefab tự gọi `NativeInit` nhiều lần. |
| **Thread** | Gọi từ thread mà plugin cho phép; không chạm UnityEngine API từ native worker tùy tiện. |
| **Bộ nhớ** | Ai cấp phát thì API tương ứng giải phóng rõ; đừng free pointer native bằng `Marshal.FreeHGlobal` nếu cấp phát bằng cơ chế khác. |
| **Callback** | Giữ delegate sống, kiểm tra IL2CPP/AOT callback attributes/CallingConvention theo target. |
| **Scene unload** | Không callback vào MonoBehaviour đã Destroy; có chính sách unsubscribe/cancel và generation token. |
| **App pause/resume** | Plugin có camera/mic/GPU handles phải tái kiểm tra resources và permissions. |
| **Shutdown** | Hủy native handles/threads đúng thứ tự trước khi unload hoặc process exit. |
| **Version drift** | Không để C# wrapper mới chạy với native binary cũ chỉ vì file còn cùng tên. |

Với plugin xử lý tài nguyên thật, nên có **adapter C# do game sở hữu**: gameplay gọi interface ổn định, adapter quản lý P/Invoke và platform availability. **Không rải `DllImport` trong mọi MonoBehaviour**; khó kiểm thử, khó kiểm soát lỗi load và khó thay thế plugin cho platform khác.

### Khi nào có thể chọn fallback thuần C#?

Nếu native library chỉ tăng tốc một thuật toán **không có side effects**, game có thể có implementation C# tương đương cho Editor hoặc platform chưa hỗ trợ. Nhưng hãy phân biệt:

1. **Fallback được thiết kế/test:** ví dụ phép cộng hoặc xử lý dữ liệu có contract chung, Unity Player vẫn hoạt động đúng khi không có plugin.
2. **Fallback che lỗi packaging:** Editor dùng C# fallback mà CI báo PASS, còn Player thật kỳ vọng native GPU/codec plugin — lỗi chưa được kiểm tra.

Vì vậy smoke test ArenaMath trong bài **không tự chuyển sang cộng bằng C# rồi in PASS** khi thiếu DLL/SO. Nó trả `NATIVE_SMOKE_FAIL` để người học thấy sai import. Nếu production thật cần fallback, log **mode Native/Fallback** rõ ràng và kiểm thử cả hai đường.

### Checklist trước khi merge

- Đã xác minh **binary format, CPU ABI, OS target và export symbols** bằng công cụ phù hợp?
- Đã cấu hình **Editor OS/CPU** và **Player include platforms/CPU** riêng, không bật Any Platform bừa?
- Đã kiểm tra **toàn bộ native dependencies** và tránh duplicate logical library names cùng target?
- Đã commit **binary cùng .meta**, manifest/changelog/CI toolchain version?
- Đã chạy smoke **Editor host** và **Player** cho target quan trọng, ghi rõ Not Tested cho target khác?
- Đã có **ABI compatibility policy**, symbol version và test logic đi qua C# bridge?
- Đã kiểm tra signing/permissions/IL2CPP/stripping và release-like settings cho platform?
- Đã đo sự cố load, crash và chi phí CPU/memory khi plugin được dùng trong gameplay?

## 17. Tự kiểm tra kiến thức

1. Vì sao Windows Unity Editor x86-64 **không** thể nạp trực tiếp một Android `libArenaMath.so` arm64-v8a?
2. **Editor compatibility** và **Standalone compatibility** trong Plugin Inspector phục vụ hai tình huống nào?
3. Bật `Any Platform` có biến một `ArenaMath.dll` Windows thành plugin dùng được trên macOS/Linux không?
4. Vì sao phải xác minh PE/ELF/Mach-O header thay vì tin tên thư mục `arm64`?
5. Một máy Apple Silicon chạy Unity Editor dưới Rosetta cần slice plugin nào, và khi chạy Editor native arm64 cần slice nào?
6. Khi build Android ARM64 trên CI Windows x86-64, binary nào phục vụ **Editor**, binary nào được đóng vào **Player**?
7. `armeabi-v7a` và `arm64-v8a` có thể thay thế nhau chỉ bằng đổi tên thư mục không?
8. Một `.so` Linux x86-64 có chạy trên Android emulator x86_64 mà không build riêng không? Vì sao?
9. Vì sao `extern "C"` và `EntryPoint = "arena_add"` có ý nghĩa khi P/Invoke gọi hàm C++?
10. Tại sao C# khai báo `CallingConvention.Cdecl` cần phù hợp với ABI native?
11. Với iOS static library của lab, tại sao dùng `DllImport("__Internal")` thay vì tên DLL Windows?
12. Một iOS `.a` arm64 có thể load trong macOS Editor arm64 không? Vì sao?
13. Nếu `NATIVE_SMOKE_PASS` xuất hiện trong Editor, có thể kết luận Android Player PASS không?
14. `IntPtr.Size * 8 == 64` có đủ phân biệt x86-64 và ARM64 không?
15. `DllNotFoundException` có thể xuất hiện khi file plugin chính tồn tại hay không?
16. Phải làm gì khi `EntryPointNotFoundException` chỉ xuất hiện trên plugin version mới?
17. Nếu Android APK có `libArenaMath.so` nhưng Logcat báo thiếu `libc++_shared.so`, nên tìm ở tầng nào?
18. Vì sao hai native `.so` cùng tên logical library ở một Android target có thể gây lỗi?
19. Vì sao `.meta` của native plugin phải được commit cùng binary?
20. Trong bài lab, hai phép kiểm của `ArenaNativeSmoke` là gì và kết quả nào được chấp nhận?
21. Nếu muốn thay thuật toán bên trong ArenaMath sau release, đó là code update, content update hay config update?
22. Tại sao rollback plugin native không đơn giản là thay file binary khi wrapper C#/backend đã đổi ABI?

**Gợi ý tự đối chiếu:**

1. Android SO là binary ELF cho OS/ABI khác; Editor Windows cần DLL PE x86-64 phù hợp loader/process.
2. Editor load khi chạy trong host Unity Editor; Standalone/Player include để đóng gói và chạy binary trên target đích.
3. **Không.** Import compatibility không dịch mã máy sang OS/CPU khác.
4. Tên folder chỉ là metadata do người đặt; binary header và toolchain output cho biết định dạng/architecture thực.
5. Editor chạy x86-64 dưới Rosetta cần x86-64 slice; Editor arm64 native cần arm64 hoặc universal slice phù hợp.
6. Windows DLL cho Editor host; Android `libArenaMath.so` arm64-v8a cho Player Android. Nếu chỉ build không gọi native trong Editor, Editor plugin có thể không cần.
7. **Không.** Hai ABI có instruction sets, bitness/calling convention khác và quá trình Android packaging riêng.
8. **Không mặc định.** Linux desktop và Android có OS ABI/runtime/loader và libc khác, dù cùng CPU x86-64.
9. `extern "C"` tạo export C symbol ổn định, wrapper tìm đúng tên `arena_add`.
10. Nếu signature/calling convention sai, stack/arguments có thể bị diễn giải khác, gây sai kết quả/crash.
11. iOS static library được link vào Player/Xcode binary nên biểu tượng C được tìm qua `__Internal` trong workflow minh họa.
12. **Không.** Cùng arm64 nhưng khác platform SDK/format/liên kết; iOS static archive không là macOS dynamic library.
13. **Không.** Android cần binary ABI, packaging, device, dependencies và runtime riêng.
14. **Không.** Cả x86-64 và arm64 đều là process 64-bit; cần binary/CPU metadata riêng.
15. **Có.** Thư viện phụ thuộc thiếu, search path không đúng hoặc binary sai format có thể làm loader không nạp được.
16. So symbol exports và SDK ABI version, C# EntryPoint/signature, tránh giữ wrapper cũ với binary mới.
17. Kiểm tra Android NDK/runtime dependencies và `lib/<abi>/` packaging, không sửa bằng bật Any Platform cho mọi SO.
18. Importer/Gradle có thể chọn nhầm phiên bản, duplicate libraries hoặc gây xung đột đóng gói.
19. `.meta` lưu Import Settings/GUID; thiếu file có thể khiến platform flags reset hoặc project không tái lập.
20. ABI version phải là **1**, `arena_add(7,5)` phải bằng **12**, không có FAIL marker trên Player đích.
21. **Code/Player update** theo kênh/phân phối hỗ trợ; upload AssetBundle không phải cách thay native executable tùy ý.
22. Binary mới/cũ có thể khác C ABI, exports, lưu trạng thái hoặc dependencies; rollback phải kiểm thử cả wrapper/Player và dữ liệu tương thích.

**Kết luận:** thiết lập Plugin Inspector cho C++ trong Unity không chỉ là tích chọn một platform. Mỗi native binary mang **OS, CPU ABI, định dạng và phụ thuộc riêng**; **Editor host** và **Player build target** là hai môi trường cần cấu hình và kiểm thử độc lập. Hãy gán đúng Import Settings, giữ `.meta` trong version control, công bố C ABI đơn giản với `extern "C"`, kiểm tra symbol và dependencies, rồi xác nhận **Editor smoke + Player/device smoke** cho từng kiến trúc được hỗ trợ. Khi một plugin chạy trong Editor nhưng lỗi trên Player, hãy điều tra **binary format → OS/CPU → import flags → package/link → symbol/ABI → runtime behavior** theo bằng chứng, không dùng Any Platform hay đổi tên file như một cách sửa lỗi.
