# Xuất hàm theo giao diện C và khai báo kiểu dữ liệu tương ứng trong DllImport

## 1. Tại sao Unity cần một ranh giới rõ giữa C# và C++?

Trong một trò chơi Unity, phần lớn hành vi được viết bằng C# và `MonoBehaviour`: cập nhật Transform, điều khiển vật lý, phát âm thanh, tổ chức Scene, quản lý GameObject/Prefab và tài nguyên. Đôi khi nhóm cần sử dụng thư viện C++ có sẵn để xử lý tín hiệu, nén dữ liệu, tính hình học hoặc tích hợp một SDK native. Unity có thể gọi hàm native bằng **P/Invoke**, thông qua thuộc tính `[DllImport]` trên một phương thức `static extern`.

Khó khăn không chỉ là đặt file `.dll` hay `.so` vào thư mục `Plugins`. **C++ và C# phải thống nhất hợp đồng ABI**: tên symbol được export, calling convention, kích thước và thứ tự field, encoding string, quyền sở hữu bộ nhớ, kiến trúc CPU và thư viện thực sự được tải. Một chương trình biên dịch thành công vẫn có thể crash khi truyền nhầm `bool`, `struct`, con trỏ hoặc buffer length.

Bài thuộc chương **Plugin C++ cho Unity** của module `GAME_UNITY` — phát triển/phát hành game bằng Unity, thiết kế Scene/Prefab, hành vi C#, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **xuất hàm qua giao diện C ổn định và khai báo kiểu dữ liệu tương ứng bằng `DllImport`**, không phải viết game engine bằng C++ hay sửa native memory của Unity tùy ý.

### Sau bài học, bạn có thể

1. Giải thích **ABI**, `extern "C"`, name mangling, symbol visibility, `__declspec(dllexport)` và `CallingConvention.Cdecl`.
2. Thiết kế API native đơn giản gồm **hàm scalar, struct, mảng, UTF-8 bytes** và mã lỗi; tránh truyền trực tiếp C++ class, `std::string` hoặc `std::vector`.
3. Viết khai báo `DllImport` dùng đúng `int32_t ↔ int`, `uint32_t ↔ uint`, `float ↔ float`, `double ↔ double`, `uint8_t ↔ byte`, `struct` blittable và `out` parameter.
4. Phân biệt **buffer do C# cấp phát** với **con trỏ do native trả về**; luôn thống nhất bên cấp phát, bên giải phóng và lifetime.
5. Đóng gói plugin cho Windows, macOS, Linux, Android và iOS với library name, ABI/architecture và Plugin Importer phù hợp.
6. Chẩn đoán `DllNotFoundException`, `EntryPointNotFoundException`, `BadImageFormatException` và crash do sai layout/marshalling.
7. Đo overhead P/Invoke, dùng batch API ở nơi cần tối ưu, test đúng Player backend **Mono/IL2CPP** và thiết bị đích.

**Phạm vi phiên bản:** tên thư mục plugin, lựa chọn trong Plugin Inspector, native loading và mô hình bundle thay đổi theo Unity/OS/CPU architecture. Ví dụ dưới đây dựa trên **C++17**, `extern "C"`, `stdint.h` và Unity C# P/Invoke thông thường; **chưa được biên dịch trong dự án Unity cụ thể**. Người học cần xác nhận toolchain, build target và quy tắc ký/đóng gói theo phiên bản Unity đang sử dụng.

## 2. Bức tranh tổng thể: lời gọi đi qua những đâu?

```mermaid
flowchart LR
    Scene[Unity Scene / MonoBehaviour] --> Wrapper[C# NativeBridge wrapper]
    Wrapper --> Pinvoke[DllImport P/Invoke marshaler]
    Pinvoke --> Loader[OS dynamic loader hoặc iOS static link]
    Loader --> ABI[C ABI exported symbol]
    ABI --> CPP[C++ implementation]
    CPP --> ABI
    ABI --> Wrapper
    Wrapper --> Gameplay[Gameplay result / validation]
```

| Tầng | Chịu trách nhiệm gì? | Lỗi thường gặp |
| --- | --- | --- |
| **C# gameplay** | Gọi đúng thời điểm, xử lý kết quả, không block main thread lâu | Gọi plugin mỗi frame cho từng NPC và tạo GC allocations. |
| **C# wrapper** | Kiểm đầu vào, định nghĩa `DllImport`, diễn giải mã lỗi | `int`/`long` sai, string encoding mơ hồ, bỏ qua lỗi native. |
| **P/Invoke marshaller** | Đưa dữ liệu theo quy tắc interop/ABI | Struct không blittable, `bool` khác kích thước, copy buffer không mong đợi. |
| **OS/linker** | Nạp DLL/shared library hoặc liên kết native symbol | Thiếu file, sai ABI/CPU, phụ thuộc native khác không có. |
| **C ABI** | Tên hàm, tham số, convention, con trỏ và lifetime | C++ name mangling, export ẩn, symbol không tồn tại. |
| **C++** | Thực hiện thuật toán và trả status | Truy cập quá buffer, giải phóng sai allocator, exception vượt biên. |

**Hợp đồng ABI là phiên bản của giao diện nhị phân**, không chỉ tên method. Nếu C++ đổi `int32_t` thành `int64_t` nhưng C# vẫn khai báo `int`, code có thể compile mà chạy sai hoặc crash. Những thay đổi như vậy cần đồng bộ hai phía và kiểm version trước khi gọi.

## 3. C API là lớp bao ngoài, không phải bỏ khả năng lập trình C++

C++ cho phép overload, class, template, reference, exception và `std::string`. Nhưng **ABI C++ không ổn định chung giữa compiler, thư viện chuẩn, kiến trúc và build configuration**. Một API dùng từ C# nên có bề mặt đơn giản:

```cpp
// Hợp đồng C phù hợp cho interop.
extern "C" int32_t NB_GetAbiVersion();

// Không nên trực tiếp export cho DllImport:
// std::string GetVersion();
// std::vector<float> Transform(std::vector<float> v);
// class VectorProcessor { ... };
```

Trong phần triển khai native, bạn **vẫn dùng C++ đầy đủ**, kể cả RAII và containers nội bộ. Chỉ biên giới export nhận/trả **C-compatible types** và quản lý lỗi/bộ nhớ rõ.

### `extern "C"` làm gì và không làm gì?

- Yêu cầu **C language linkage** cho tên hàm khi compiler C++ hỗ trợ: tránh kiểu mangled names do overload.
- Giúp `DllImport(EntryPoint="NB_GetAbiVersion")` có thể tìm symbol mang tên ổn định.
- **Không tự export** symbol trong Windows DLL; còn cần visibility như `__declspec(dllexport)` hoặc file `.def`.
- **Không tự đổi** calling convention của hàm, không sửa sự khác nhau trong bố trí struct và không giải quyết 32/64-bit pointer.
- **Không cho phép** C++ exceptions đi qua P/Invoke. Bắt exception ở native boundary và trả mã lỗi.
- Không làm `std::string`/`std::vector` thành kiểu C tương thích chỉ bằng cách thêm `extern "C"`.

### Một tên hàm = một hợp đồng

Nên có prefix theo thư viện, ví dụ `NB_` cho NativeBridge. Nếu API có thay đổi không tương thích, hãy dùng version/feature negotiation hoặc symbol mới như `NB_TransformV2` thay vì sửa chữ ký âm thầm.

## 4. Export macro đa nền tảng

Một header có thể khai báo cùng API cho Windows DLL, Android/Linux shared object, macOS dylib/bundle và iOS static linking.

### `native_bridge.h`

```cpp
#pragma once

#include <stdint.h>

#if defined(_WIN32)
    #define NB_EXPORT extern "C" __declspec(dllexport)
#else
    #define NB_EXPORT extern "C" __attribute__((visibility("default")))
#endif

// Chỉ chứa 3 float liên tiếp, không có pointer/virtual method.
struct NB_Vec3
{
    float x;
    float y;
    float z;
};

// Không bao giờ thay chữ ký cũ mà không quản lý ABI version.
NB_EXPORT int32_t NB_GetAbiVersion();

// 0 = OK; mã âm cho lỗi; outResult phải khác null.
NB_EXPORT int32_t NB_AddChecked(
    int32_t a, int32_t b, int32_t* outResult);

NB_EXPORT int32_t NB_Move(
    NB_Vec3 position,
    NB_Vec3 displacement,
    float multiplier,
    NB_Vec3* outPosition);

// xyz và result chứa pointCount * 3 floats theo thứ tự x,y,z.
// resultCapacityFloats là SỐ FLOAT, không phải số byte.
NB_EXPORT int32_t NB_TranslateXYZ(
    const float* xyz,
    int32_t pointCount,
    float dx, float dy, float dz,
    float* result,
    int32_t resultCapacityFloats);

// Dữ liệu là bytes UTF-8 tường minh, không cần NUL terminator.
NB_EXPORT int32_t NB_HashUtf8(
    const uint8_t* utf8,
    int32_t byteCount,
    uint32_t* outHash);

// Caller cấp buffer; trả số byte payload, KHÔNG tính NUL.
NB_EXPORT int32_t NB_WriteVersionUtf8(
    uint8_t* destination,
    int32_t capacityBytes);
```

**Quan trọng:** `NB_EXPORT` là macro chỉ dùng trong **header được biên dịch bằng C++**. Nếu muốn cùng header dùng cho compiler C thuần, nên tách guard `#ifdef __cplusplus` cho `extern "C"`. Bài tập này xây thư viện C++ nên không cần làm header cho C compiler. Một số toolchain/target dùng static linking và dead-strip rules khác nhau; **export visibility chưa chứng minh linker iOS giữ symbol**, cần kiểm Player build cuối.

### Bảng mã lỗi được chốt ngay trong ABI

| Giá trị | Ý nghĩa | C# phải làm gì? |
| --- | --- | --- |
| `0` | Thành công, dữ liệu nằm ở out parameter | Dùng kết quả. |
| `-1` | Pointer/output invalid hoặc tham số không hợp lệ | Chặn từ wrapper, log context tối thiểu. |
| `-2` | Overflow, buffer quá nhỏ hoặc giá trị không được hỗ trợ | Không đọc output; sửa đầu vào hoặc capacity. |
| `-3` | Lỗi xử lý không dự kiến do exception native đã được chặn | Xử lý như lỗi plugin, không tiếp tục dùng output. |

Đây là **bộ mã ví dụ của NativeBridge**, không phải tiêu chuẩn Unity. Trong hệ thật, nên dùng enum/tên rõ hơn cho từng nhóm lỗi và **không thay ngữ nghĩa code ở bản mới**.

## 5. Native C++: triển khai thuật toán mà không lộ STL qua ABI

### `native_bridge.cpp`

```cpp
#include "native_bridge.h"

#include <cmath>
#include <cstring>
#include <limits>
#include <type_traits>

static_assert(sizeof(NB_Vec3) == 3 * sizeof(float),
              "NB_Vec3 must contain exactly three floats");
static_assert(std::is_standard_layout<NB_Vec3>::value,
              "NB_Vec3 must be standard layout");

namespace
{
    constexpr int32_t OK = 0;
    constexpr int32_t INVALID_ARGUMENT = -1;
    constexpr int32_t OUT_OF_RANGE = -2;
    constexpr int32_t INTERNAL_FAILURE = -3;
}

NB_EXPORT int32_t NB_GetAbiVersion()
{
    return 1;
}

NB_EXPORT int32_t NB_AddChecked(
    int32_t a, int32_t b, int32_t* outResult)
{
    if (outResult == nullptr)
        return INVALID_ARGUMENT;

    // Không cộng trực tiếp int32_t để tránh signed overflow UB.
    const int64_t sum =
        static_cast<int64_t>(a) + static_cast<int64_t>(b);

    if (sum > std::numeric_limits<int32_t>::max() ||
        sum < std::numeric_limits<int32_t>::min())
        return OUT_OF_RANGE;

    *outResult = static_cast<int32_t>(sum);
    return OK;
}

NB_EXPORT int32_t NB_Move(
    NB_Vec3 position,
    NB_Vec3 displacement,
    float multiplier,
    NB_Vec3* outPosition)
{
    if (outPosition == nullptr ||
        !std::isfinite(multiplier))
        return INVALID_ARGUMENT;

    NB_Vec3 next
    {
        position.x + displacement.x * multiplier,
        position.y + displacement.y * multiplier,
        position.z + displacement.z * multiplier
    };

    if (!std::isfinite(next.x) ||
        !std::isfinite(next.y) ||
        !std::isfinite(next.z))
        return OUT_OF_RANGE;

    *outPosition = next;
    return OK;
}

NB_EXPORT int32_t NB_TranslateXYZ(
    const float* xyz,
    int32_t pointCount,
    float dx, float dy, float dz,
    float* result,
    int32_t resultCapacityFloats)
{
    if (pointCount < 0 || resultCapacityFloats < 0)
        return INVALID_ARGUMENT;

    if (pointCount == 0)
        return OK;

    if (xyz == nullptr || result == nullptr)
        return INVALID_ARGUMENT;

    // Dùng phép chia để không overflow khi kiểm 3 * count.
    if (pointCount > resultCapacityFloats / 3)
        return OUT_OF_RANGE;

    for (int32_t i = 0; i < pointCount; ++i)
    {
        const int32_t k = i * 3;
        result[k]     = xyz[k]     + dx;
        result[k + 1] = xyz[k + 1] + dy;
        result[k + 2] = xyz[k + 2] + dz;
    }

    return OK;
}

NB_EXPORT int32_t NB_HashUtf8(
    const uint8_t* utf8,
    int32_t byteCount,
    uint32_t* outHash)
{
    if (outHash == nullptr || byteCount < 0 ||
        (byteCount > 0 && utf8 == nullptr))
        return INVALID_ARGUMENT;

    // Ví dụ FNV-1a 32-bit; không phải cryptographic hash.
    uint32_t hash = 2166136261u;
    for (int32_t i = 0; i < byteCount; ++i)
    {
        hash ^= static_cast<uint32_t>(utf8[i]);
        hash *= 16777619u;
    }
    *outHash = hash;
    return OK;
}

NB_EXPORT int32_t NB_WriteVersionUtf8(
    uint8_t* destination, int32_t capacityBytes)
{
    constexpr char version[] = "NativeBridge/1.0";
    const int32_t required =
        static_cast<int32_t>(sizeof(version)); // Bao gồm NUL.

    if (destination == nullptr || capacityBytes <= 0)
        return INVALID_ARGUMENT;
    if (capacityBytes < required)
        return OUT_OF_RANGE;

    std::memcpy(destination, version, sizeof(version));
    return required - 1; // Số bytes hữu ích, không gồm NUL.
}
```

### Đọc code với tư duy hợp đồng

- Tất cả entry points có **tên C**, kiểu fixed-width và mã lỗi xác định. Không return reference tới biến cục bộ.
- `NB_AddChecked` mở rộng lên `int64_t` trước khi cộng: signed overflow của `int32_t` trong C++ là hành vi không được bảo đảm.
- `NB_Move` nhận `NB_Vec3` **by value** và xuất một struct kết quả qua `NB_Vec3*`. C# phải tương ứng `NativeVec3` by value và `out NativeVec3`.
- `NB_TranslateXYZ` dùng **3 floats mỗi điểm** và truyền capacity theo **số phần tử float**, không theo byte. Đầu ra do phía gọi cấp sẵn, native không cấp phát.
- `NB_HashUtf8` nhận **byte array + length**; string C# sẽ được encode UTF-8 ở wrapper. Không dựa `wchar_t` hoặc default ANSI marshalling của platform.
- `NB_WriteVersionUtf8` **ghi vào buffer caller cấp**, gồm NUL cuối, nhưng trả **payload byte count**. C# decode đúng số bytes, không parse pointer có lifetime mơ hồ.
- Trong ví dụ, các phép toán không throw. Với code native thật có thể throw, mỗi exported function nên có `try { ... } catch (...) { return INTERNAL_FAILURE; }` hoặc một error boundary thống nhất; **không để C++ exception đi xuyên P/Invoke**.

**Một giới hạn quan trọng:** `NB_TranslateXYZ` minh họa các buffer hợp lệ và sức chứa đầu ra, nhưng native **không thể tự biết kích thước thực của vùng `xyz`**. Wrapper phải bảo đảm input thật có ít nhất `pointCount * 3` floats. Khi API nhận raw pointer từ bên ngoài, caller và native cần **hợp đồng length** không thể bị bỏ qua.

## 6. Bảng ánh xạ kiểu C/C++ ↔ C# cho DllImport

| C/C++ ABI | Kiểu C# thường tương ứng | Điều kiện/ghi chú |
| --- | --- | --- |
| `int8_t` | `sbyte` | Số nguyên có dấu 8-bit. |
| `uint8_t` | `byte` | Dùng cho dữ liệu binary và giá trị 0/1 khi định nghĩa riêng. |
| `int16_t` / `uint16_t` | `short` / `ushort` | Fixed-width 16-bit. |
| `int32_t` / `uint32_t` | `int` / `uint` | Fixed-width 32-bit, thuận tiện làm status/count. |
| `int64_t` / `uint64_t` | `long` / `ulong` | C# `long` là **64-bit** bất kể platform. |
| `float` / `double` | `float` / `double` | IEEE-754 trên các target thông dụng; vẫn cần chuẩn hóa NaN/Infinity. |
| `size_t` | `UIntPtr` hoặc `nuint` theo C# version | Kích thước theo CPU word; **không dùng C# long** rồi giả định mọi ABI giống nhau. |
| `void*` / opaque handle | `IntPtr` / `UIntPtr` | Không dereference tự do; có explicit create/release contract. |
| `const float*` | `[In] float[]`, hoặc `IntPtr` | Với array, phải truyền count; copy/pin có thể khác theo runtime. |
| `float*` output | `[Out] float[]` hoặc `ref/out float` khi chỉ một scalar | Output capacity do caller đảm bảo. |
| `NB_Vec3` by value | `[StructLayout(LayoutKind.Sequential)] struct NativeVec3` | Field order/kích thước/packing khớp; blittable. |
| `NB_Vec3*` output | `out NativeVec3` | Native phải ghi đủ dữ liệu khi return success. |
| `const uint8_t*` + `int32_t len` | `[In] byte[]` + `int` | UTF-8 bytes/binary; không đo count theo `string.Length`. |
| `uint8_t*` + `int32_t capacity` | `[Out] byte[]` + `int` | Caller cấp buffer, kiểm status/bytes written. |
| `bool` / C++ `bool` | **Không suy thẳng C# bool** | C++ bool thường 1 byte, P/Invoke bool mặc định có thể thành Windows BOOL 4 byte. |
| Win32 `BOOL` | `[MarshalAs(UnmanagedType.Bool)] bool` | Win32 BOOL là int 32-bit; khác native C++ bool. |
| C++ `char*` | Tùy hợp đồng UTF-8/ANSI + lifetime | Nên truyền `byte[]` + length hoặc định nghĩa marshalling rõ. |
| `wchar_t*` | **Không có kiểu C# chung cho mọi OS** | Windows wchar_t thường UTF-16 2 byte; hệ khác thường 4 byte. |
| `std::string` / `std::vector` / C++ class | **Không marshal trực tiếp** qua C ABI | Export hàm C làm wrapper với bytes, size, opaque handles. |

### Vì sao phải cẩn thận với `bool`?

Một native function trả `bool` trong C++ có ABI mà thư viện C# phải khai báo kích thước tương ứng, ví dụ `[return: MarshalAs(UnmanagedType.I1)] bool` **nếu contract native rõ là 1 byte**. Với API cần hỗ trợ nhiều toolchain, thường đơn giản hơn để native export `uint8_t` và C# dùng `byte` (0 hoặc 1). Ngược lại, `BOOL` Win32 là một `int` 4 byte, không phải C++ bool.

**Quy tắc:** chọn kiểu native cố định trước, rồi map sang C#; không xuất một hàm có `bool`/`long`/`size_t` mơ hồ và hy vọng P/Invoke tự đoán.

## 7. Định nghĩa struct blittable và layout nhất quán

### C++ — struct đơn giản

```cpp
struct NB_Vec3
{
    float x; // offset 0
    float y; // offset 4
    float z; // offset 8
};          // size 12 trên ABI bài lab
```

### C# — layout tương ứng

```csharp
using System.Runtime.InteropServices;

[StructLayout(LayoutKind.Sequential)]
public struct NativeVec3
{
    public float x;
    public float y;
    public float z;

    public NativeVec3(float x, float y, float z)
    {
        this.x = x;
        this.y = y;
        this.z = z;
    }
}
```

Với ba `float`, kích thước thường là 12 bytes và thứ tự field tương ứng. Tuy nhiên không nên phát biểu “mọi struct đều chỉ cần Sequential”. Một struct chứa `byte flag` trước `double value` có thể có **padding/alignment** khác; compiler settings và `#pragma pack` nếu có ảnh hưởng layout. Cần đối chiếu **native `sizeof`/`offsetof`** với `Marshal.SizeOf`/`Marshal.OffsetOf` và thực tế target, đặc biệt khi có nested struct/union.

### `UnityEngine.Vector3` có dùng trực tiếp được không?

`Vector3` là struct gồm ba float trong các Unity versions thông dụng, nhưng ở **plugin ABI công khai** nên khai báo `NativeVec3` chuyên biệt để cố định contract, tránh ràng buộc lên implementation details hoặc làm API native phụ thuộc Unity types. Wrapper gameplay có thể chuyển:

```csharp
using UnityEngine;

public static class Vec3Conversions
{
    public static NativeVec3 ToNative(Vector3 v)
        => new NativeVec3(v.x, v.y, v.z);

    public static Vector3 ToUnity(NativeVec3 v)
        => new Vector3(v.x, v.y, v.z);
}
```

**Không truyền `Transform`, `GameObject`, `MonoBehaviour` hoặc `string` managed object raw pointer sang C++ rồi dereference như đối tượng C.** Đây không phải các object có C ABI tương ứng.

## 8. C# wrapper DllImport: tên library, EntryPoint và convention

Đặt `NativeBridge.cs` trong runtime assembly của Unity. Phần khai báo `extern` là implementation detail; gameplay dùng public wrapper có kiểm tra input, status và version.

### `NativeBridge.cs` — khai báo và wrapper an toàn

```csharp
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class NativeBridge
{
    // Trên iOS Player, plugin native static-linked thường nằm
    // trong binary ứng dụng; không phải file .dll/.so động.
#if UNITY_IOS && !UNITY_EDITOR
    private const string Library = "__Internal";
#else
    // Không ghi libNativeBridge.so hoặc NativeBridge.dll.
    private const string Library = "NativeBridge";
#endif

    [DllImport(Library,
        EntryPoint = "NB_GetAbiVersion",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int NativeGetAbiVersion();

    [DllImport(Library,
        EntryPoint = "NB_AddChecked",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int NativeAddChecked(
        int a, int b, out int result);

    [DllImport(Library,
        EntryPoint = "NB_Move",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int NativeMove(
        NativeVec3 position,
        NativeVec3 displacement,
        float multiplier,
        out NativeVec3 result);

    [DllImport(Library,
        EntryPoint = "NB_TranslateXYZ",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int NativeTranslateXYZ(
        [In] float[] source,
        int pointCount,
        float dx, float dy, float dz,
        [Out] float[] result,
        int resultCapacityFloats);

    [DllImport(Library,
        EntryPoint = "NB_HashUtf8",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int NativeHashUtf8(
        [In] byte[] bytes, int byteCount, out uint hash);

    [DllImport(Library,
        EntryPoint = "NB_WriteVersionUtf8",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int NativeWriteVersionUtf8(
        [Out] byte[] destination, int capacityBytes);

    private static void CheckStatus(int code, string operation)
    {
        if (code != 0)
            throw new InvalidOperationException(
                $"NativeBridge {operation} failed: status {code}.");
    }

    public static void VerifyAbi()
    {
        int abiVersion = NativeGetAbiVersion();
        if (abiVersion != 1)
            throw new InvalidOperationException(
                $"NativeBridge ABI mismatch: expected 1, got {abiVersion}.");
    }

    public static int AddChecked(int a, int b)
    {
        CheckStatus(NativeAddChecked(a, b, out int result),
                    nameof(AddChecked));
        return result;
    }

    public static NativeVec3 Move(
        NativeVec3 position,
        NativeVec3 displacement,
        float multiplier)
    {
        CheckStatus(
            NativeMove(position, displacement,
                       multiplier, out NativeVec3 result),
            nameof(Move));
        return result;
    }

    public static float[] TranslateXYZ(
        float[] sourceXYZ, int pointCount,
        float dx, float dy, float dz)
    {
        if (sourceXYZ == null ||
            pointCount < 0 ||
            pointCount > int.MaxValue / 3 ||
            sourceXYZ.Length != pointCount * 3)
            throw new ArgumentException(
                "Input must contain exactly pointCount * 3 floats.");

        // Game cần tối ưu per-frame nên cấp/reuse buffer riêng.
        float[] result = new float[sourceXYZ.Length];
        CheckStatus(
            NativeTranslateXYZ(
                sourceXYZ, pointCount,
                dx, dy, dz, result, result.Length),
            nameof(TranslateXYZ));
        return result;
    }

    public static uint HashUtf8(string text)
    {
        if (text == null)
            throw new ArgumentNullException(nameof(text));

        byte[] utf8 = Encoding.UTF8.GetBytes(text);
        CheckStatus(
            NativeHashUtf8(utf8, utf8.Length, out uint hash),
            nameof(HashUtf8));
        return hash;
    }

    public static string GetNativeVersion()
    {
        // Buffer caller-owned; Native chỉ ghi nếu đủ sức chứa.
        byte[] utf8 = new byte[64];
        int written = NativeWriteVersionUtf8(utf8, utf8.Length);

        if (written < 0 || written >= utf8.Length)
            throw new InvalidOperationException(
                $"Cannot read native version: status {written}.");

        return Encoding.UTF8.GetString(utf8, 0, written);
    }
}
```

### Tại sao dùng private extern, public wrapper?

| Việc làm | Tại sao hữu ích? |
| --- | --- |
| `EntryPoint` có tên C thật | Không lệ thuộc tên C# method, phát hiện symbol thiếu rõ ràng. |
| `CallingConvention.Cdecl` | Phù hợp hàm C xuất theo mặc định compiler trong lab; đặc biệt quan trọng với Windows x86. |
| `ExactSpelling=true` | Yêu cầu đúng symbol được khai báo, không tìm biến thể hậu tố A/W. |
| Library không có extension | Unity/OS loader quyết định tên file tương ứng theo platform, theo cơ chế plugin import. |
| iOS Player dùng `__Internal` | Hàm native static-linked thường nằm trong Player binary; không có DLL runtime riêng. |
| `VerifyAbi()` | Phát hiện sớm bản DLL/.so sai version trước khi gọi API khác. |
| Wrapper kiểm count/buffer | Không để native đọc vượt phần tử đầu vào từ C# gọi nhầm. |
| Wrapper chuyển UTF-8 tường minh | Không phụ thuộc `CharSet.Auto`/ANSI code page và platform wchar. |
| Mã lỗi native chuyển thành exception managed | Gameplay xử lý ở biên rõ; tránh silent corrupt data. |

**`DllImport` không tự tạo native library** và không chạy compiler C++. Bạn phải xây đúng binary, đặt/import vào Unity, kiểm target/CPU rồi build Player. Với Editor, native DLL có thể phải tồn tại và được enable cho Editor platform; một bản Windows Editor chạy được không chứng minh Android Player có `libNativeBridge.so`.

## 9. Minh họa gọi plugin từ MonoBehaviour

### `NativePluginDemo.cs`

```csharp
using System;
using UnityEngine;

public sealed class NativePluginDemo : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 displacement =
        new Vector3(1f, 0f, 0f);

    private bool available;

    private void Awake()
    {
        try
        {
            NativeBridge.VerifyAbi();
            Debug.Log(
                "[NativeBridge] " + NativeBridge.GetNativeVersion());
            available = true;
        }
        catch (DllNotFoundException ex)
        {
            Debug.LogError(
                "Plugin file/dependency missing: " + ex.Message);
        }
        catch (EntryPointNotFoundException ex)
        {
            Debug.LogError(
                "Exported symbol missing: " + ex.Message);
        }
        catch (BadImageFormatException ex)
        {
            Debug.LogError(
                "Wrong architecture or invalid binary: " + ex.Message);
        }
        catch (Exception ex)
        {
            Debug.LogError(
                "NativeBridge initialization failed: " + ex.Message);
        }
    }

    // Gắn vào nút thử nghiệm; không gọi Debug.Log mỗi Update.
    public void MoveTargetOnce()
    {
        if (!available || target == null)
            return;

        NativeVec3 oldPosition =
            Vec3Conversions.ToNative(target.position);
        NativeVec3 move =
            Vec3Conversions.ToNative(displacement);

        try
        {
            NativeVec3 next = NativeBridge.Move(
                oldPosition, move, 1f);
            target.position = Vec3Conversions.ToUnity(next);
        }
        catch (Exception ex)
        {
            Debug.LogError("Native move failed: " + ex.Message);
        }
    }
}
```

Đây là **nút minh họa**: chuyển vị trí đối tượng có thể làm physics không nhất quán nếu target có Rigidbody động. Trong game thật, nếu cần di chuyển một Rigidbody, hãy áp kết quả theo `FixedUpdate`/`Rigidbody.MovePosition` và quy tắc vật lý tương ứng. Native plugin **không được tự giữ con trỏ tới Transform/MonoBehaviour** rồi sửa nó từ C++ thread.

### Cơ chế fallback khi thiếu plugin

Game có thể có đường C# thuần cho tác vụ **không bắt buộc phụ thuộc native**:

```csharp
Vector3 MoveWithFallback(Vector3 position, Vector3 offset)
{
    if (!nativeAvailable)
        return position + offset;

    // Đã xác minh plugin và ABI trước khi vào code này.
    NativeVec3 result = NativeBridge.Move(
        Vec3Conversions.ToNative(position),
        Vec3Conversions.ToNative(offset), 1f);
    return Vec3Conversions.ToUnity(result);
}
```

`nativeAvailable` trong ví dụ là trạng thái do owner quản lý, **không tự sinh trong đoạn code rời**. Nếu một native SDK xử lý quyền truy cập/giao dịch/bảo mật, **không** bỏ qua validation chỉ vì plugin không load được; phải chặn chức năng hoặc dùng đường thay thế được thiết kế và kiểm duyệt.

## 10. Phân biệt `ref`, `out`, array và raw pointer

| C++ | C# khai báo | Ý nghĩa |
| --- | --- | --- |
| `int32_t* result` và native ghi giá trị thành công | `out int result` | Caller không cần giá trị ban đầu; native phải ghi trước khi dùng. |
| `NB_Vec3* value` native đọc rồi sửa | `ref NativeVec3 value` | Input/output cùng vùng dữ liệu logic. |
| `const float* input` + count | `[In] float[] input, int count` | Native đọc; marshaler có thể pin hoặc copy tùy runtime. |
| `float* output` + capacity | `[Out] float[] output, int capacity` | Caller cấp đúng sức chứa, native ghi trong giới hạn. |
| `void* nativeHandle` | `IntPtr handle` | Pointer opaque, cần create/destroy contract, không tự là object C#. |

**Với mảng, `[In]`/`[Out]` là hướng marshaling, không phải cơ chế xác thực capacity**. Native chỉ nhận pointer. Wrapper C# phải kiểm length; C++ cũng nên kiểm count/capacity hợp lệ, nhưng không thể biết chiều dài mảng nguồn nếu caller đã truyền sai.

### Tính dung lượng theo đúng đơn vị

```text
5 điểm xyz, mỗi điểm 3 float:
  pointCount = 5
  số float = 5 * 3 = 15
  số byte payload = 15 * sizeof(float) = 60 bytes

NB_TranslateXYZ(..., resultCapacityFloats = 15) => đủ chỗ
NB_TranslateXYZ(..., resultCapacityFloats = 5)  => lỗi -2
```

Nếu wrapper truyền `60` vào tham số `resultCapacityFloats` vì nghĩ là bytes, native có thể tưởng output chứa 60 floats và **không thể tự phát hiện** buffer thực chỉ có 15. Vì vậy **đơn vị của length/capacity** phải xuất hiện ngay trong tên biến và documentation.

### Tránh sửa buffer khi native trả lỗi

Mẫu `NB_TranslateXYZ` có thể ghi một phần kết quả nếu sau này logic xử lý phức tạp. Không dùng output khi status khác 0. Nếu operation cần tính toàn vẹn dữ liệu cao, có thể tính vào buffer tạm native rồi chỉ copy ra output khi thành công, với đánh đổi memory/copy.

## 11. UTF-8: đếm byte chứ không đếm ký tự C#

Một chuỗi tiếng Việt như `"pha lê"` có thể có `string.Length` nhỏ hơn số bytes UTF-8 vì các ký tự có dấu thường chiếm nhiều byte. Trong C#:

```csharp
using System.Text;

string label = "pha lê";
byte[] bytes = Encoding.UTF8.GetBytes(label);

// Truyền đúng số bytes sang NB_HashUtf8:
// byteCount = bytes.Length, không phải label.Length.
uint code = NativeBridge.HashUtf8(label);
```

**UTF-8 là encoding của bytes, không phải kiểu `char` của .NET.** C++ `char*` chỉ là địa chỉ bytes, bản thân C++ không tự hiểu Unicode. Nếu dùng `[DllImport(CharSet = CharSet.Auto)]` và `string`, cách marshal phụ thuộc môi trường/framework/OS và dễ khác mong đợi, nhất là code cũ.

### Ba chính sách string thường gặp

| Chính sách | Hợp đồng API | Khi nên dùng |
| --- | --- | --- |
| **Caller encode UTF-8 bytes + length** | `const uint8_t*` + `int32_t byteCount` | Rõ ràng trên mọi target; phù hợp input label, JSON, binary data. |
| **Caller cấp output UTF-8 bytes + capacity** | `uint8_t*` + `int32_t capacity`, return count | Không có câu hỏi “native malloc thì ai free?”. |
| **Native cấp con trỏ string** | `const char*` hoặc `char*` + ownership/lifetime function | Chỉ khi cần, có rule copy và Free tương ứng; không trả pointer local. |

Với `NB_WriteVersionUtf8`, buffer C# 64 bytes là đủ theo hợp đồng phiên bản 1.0. Nếu output dài hơn capacity, native trả mã lỗi -2; ứng dụng có thể thử lại với buffer lớn hơn hoặc dùng API hai lượt hỏi size trước, **không bỏ qua lỗi rồi decode bytes chưa hợp lệ**.

### Null terminator và ký tự zero

C string kiểu `char*` thường dừng ở byte `0`, trong khi `byte[] + length` có thể chứa zero ở giữa. Cần quyết định API xem null byte là dữ liệu hợp lệ hay terminator. Ví dụ hash đọc **đúng `byteCount` bytes**, không gọi `strlen`, nên không bị cắt tại zero.

## 12. Quyền sở hữu bộ nhớ: ai tạo, người đó phải biết cách giải phóng

Với ví dụ `NB_TranslateXYZ`, **C# cấp phát cả input lẫn output**. Native nhận pointer tạm cho thời gian thực thi lời gọi và **không lưu** chúng lại sau khi trả. Đây là mô hình dễ kiểm nhất khi dữ liệu đi từ Unity sang C++ để xử lý một lần.

Ngược lại, nhiều SDK native trả một opaque handle hoặc buffer do C++ tạo bằng `new`/`malloc`. Khi đó phải có hàm **native destroy/free của cùng thư viện**, không được dùng `Marshal.FreeHGlobal`/`FreeCoTaskMem` để giải phóng vùng được tạo bởi một allocator tùy ý.

| Nguồn bộ nhớ | Ai sở hữu? | Cách kết thúc lifetime |
| --- | --- | --- |
| `float[]` tạo bởi C# | Managed code | Giữ tham chiếu trong lúc P/Invoke, không để native giữ pointer sau khi call. |
| `byte[]` output do C# cấp | Managed code | Sau lời gọi thành công, dùng số byte được ghi, bỏ array theo GC bình thường. |
| `void*` do `NB_CreateCounter` trả | Native library | Gọi `NB_DestroyCounter` đúng một lần qua wrapper. |
| `const char*` trỏ static string native | Native, lifetime có thể bằng module | Copy ngay sang managed string nếu dùng; không tự free. |
| `char*` do native cấp phát heap | Theo native API contract | Cần `NB_FreeText` hoặc hàm tương ứng cùng allocator. |
| Unity `GameObject` hoặc `NativeArray` | Unity/managed owner theo API riêng | Không giả định native `delete`/`free` được các object đó. |

**Không giữ `GCHandle`, pinned array, native pointer hoặc callback delegate vô thời hạn** nếu không có owner/lifecycle được thiết kế; pool của C# và pool của native là các hệ sở hữu khác nhau.

### Opaque handle: ví dụ native có state riêng

Đây là **mẫu mở rộng** độc lập với các API tính toán ở trên. Thêm vào header C++:

```cpp
// Thêm vào native_bridge.h.
NB_EXPORT void* NB_CreateCounter(int64_t initialValue);
NB_EXPORT int32_t NB_ReadCounter(
    void* handle, int64_t* outValue);
NB_EXPORT void NB_DestroyCounter(void* handle);
```

Triển khai trong C++ (các hàm này có thể dùng nội bộ `struct`, nhưng **không export layout của nó**):

```cpp
#include <new>

struct NB_Counter
{
    int64_t value;
};

NB_EXPORT void* NB_CreateCounter(int64_t initialValue)
{
    NB_Counter* instance =
        new (std::nothrow) NB_Counter{initialValue};
    return instance; // nullptr nếu cấp phát thất bại.
}

NB_EXPORT int32_t NB_ReadCounter(
    void* handle, int64_t* outValue)
{
    if (handle == nullptr || outValue == nullptr)
        return -1;

    const auto* counter =
        static_cast<const NB_Counter*>(handle);
    *outValue = counter->value;
    return 0;
}

NB_EXPORT void NB_DestroyCounter(void* handle)
{
    delete static_cast<NB_Counter*>(handle);
}
```

**Hợp đồng:** chỉ truyền về `NB_DestroyCounter` những handle do **chính `NB_CreateCounter`** tạo ra và còn sống. Không có cách portable để native xác thực một pointer giả bất kỳ bằng cách dereference an toàn; wrapper phải không để handle bị dùng sau Dispose hoặc bị free hai lần.

### C# — lớp giữ quyền sở hữu con trỏ

```csharp
using System;
using System.Runtime.InteropServices;

public sealed class NativeCounterHandle : IDisposable
{
#if UNITY_IOS && !UNITY_EDITOR
    private const string Library = "__Internal";
#else
    private const string Library = "NativeBridge";
#endif

    [DllImport(Library,
        EntryPoint = "NB_CreateCounter",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern IntPtr CreateNative(long initialValue);

    [DllImport(Library,
        EntryPoint = "NB_ReadCounter",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int ReadNative(
        IntPtr handle, out long value);

    [DllImport(Library,
        EntryPoint = "NB_DestroyCounter",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern void DestroyNative(IntPtr handle);

    private IntPtr handle;

    public NativeCounterHandle(long initialValue)
    {
        handle = CreateNative(initialValue);
        if (handle == IntPtr.Zero)
            throw new OutOfMemoryException(
                "Native counter allocation failed.");
    }

    public long Read()
    {
        if (handle == IntPtr.Zero)
            throw new ObjectDisposedException(
                nameof(NativeCounterHandle));

        int status = ReadNative(handle, out long value);
        if (status != 0)
            throw new InvalidOperationException(
                $"Native counter read failed: {status}");
        return value;
    }

    public void Dispose()
    {
        if (handle == IntPtr.Zero)
            return;

        IntPtr toFree = handle;
        handle = IntPtr.Zero;
        DestroyNative(toFree);
        GC.SuppressFinalize(this);
    }
}
```

Sử dụng trong mã gameplay:

```csharp
using (var counter = new NativeCounterHandle(42L))
{
    long value = counter.Read();
    // value == 42.
}
// Dispose gọi NB_DestroyCounter, không dùng FreeHGlobal.
```

**Giới hạn của ví dụ:** class này giả định quyền sở hữu **một luồng** và các phương thức gọi đồng bộ. Nó không bảo vệ khi một thread gọi `Read()` trong lúc thread khác `Dispose()` hoặc khi native giữ callback dùng handle sau Dispose. Nếu cần truyền qua luồng/phức tạp, dùng thiết kế thread ownership và `SafeHandle` hoặc reference counting phù hợp, đồng thời kiểm **lifetime của native library** (đặc biệt khi Editor domain reload/thoát Play Mode). `GC.SuppressFinalize` ở đây không thay thế `Dispose` và class không định nghĩa finalizer; không dựa vào GC để chắc chắn giải phóng kịp lúc.

## 13. Truyền callback C# sang C++: rủi ro về GC, AOT và luồng

Một số SDK muốn gọi ngược vào C# khi có kết quả. Callback qua function pointer thường dùng:

```text
C# static callback / delegate
  -> marshaler tạo function pointer
  -> C++ lưu callback + user context theo contract
  -> C++ gọi callback đúng lifetime
  -> C# nhận, chuyển dữ liệu sang hàng đợi main thread
  -> Unity Update lấy dữ liệu, gọi Unity API
```

### Những điều bắt buộc phải quyết định

1. **Calling convention của callback** phải trùng ở hai phía; có thể khai báo `[UnmanagedFunctionPointer(CallingConvention.Cdecl)]` cho delegate phù hợp.
2. **Lifetime:** delegate do C# tạo phải được **rooted** (ví dụ static field/`GCHandle`) trong suốt thời gian C++ giữ pointer. Nếu GC thu delegate, native callback có thể gọi vào địa chỉ không còn hợp lệ.
3. **IL2CPP/AOT:** callback thường cần một **static method** và annotation/cơ chế thích hợp như `[AOT.MonoPInvokeCallback(...)]` theo Unity version/target để generated code giữ callback đúng. Không giả định một closure capture có thể dùng ở mọi nền tảng AOT.
4. **Luồng:** native SDK có thể phát callback từ worker thread. Không gọi `GameObject.SetActive`, `Transform.position`, `SceneManager.LoadScene` hoặc phần lớn Unity APIs từ thread đó. Đưa dữ liệu qua queue, xử lý trong Unity main thread.
5. **Unregister:** trước khi Scene/service owner bị Destroy hoặc plugin unload, gọi hàm native ngừng callback; chờ các callback đang chạy kết thúc theo protocol, rồi mới bỏ `GCHandle`/delegate.
6. **Exception:** không để exception managed bay qua unmanaged callback; bắt lỗi trong callback, ghi mã và báo cho main thread, tránh phá stack native.
7. **Re-entrancy:** nếu native gọi callback ngay trong lời gọi `DllImport` của C#, code có thể bị tái nhập; tránh lock/order gây deadlock.

**Bài lab chính không cần callback**, vì C# gọi C++ **đồng bộ** rồi nhận kết quả. Khi mới học, hãy làm các API scalar, struct, buffer và resource owner hoạt động ổn định trước khi thêm callback/threading.

## 14. Ngoại lệ và mã lỗi: đừng ném C++ exception xuyên P/Invoke

Một native function thực có thể cấp phát `std::vector` nội bộ, đọc file hoặc gọi SDK third-party. Nếu C++ throw mà ngoại lệ vượt qua hàm xuất C, hành vi rất nguy hiểm: Unity/IL2CPP không hiểu C++ exception đó như một exception C# thông thường.

### C++ — mẫu chặn exception ở ranh giới

```cpp
NB_EXPORT int32_t NB_ProcessWithStatus(
    const uint8_t* input, int32_t length,
    uint32_t* outHash)
{
    try
    {
        // Thực thi C++ tùy ý ở bên trong.
        // Ví dụ minh họa gọi lại hàm đã kiểm đầu vào.
        return NB_HashUtf8(input, length, outHash);
    }
    catch (const std::bad_alloc&)
    {
        return -3; // Mẫu đơn giản: lỗi nội bộ.
    }
    catch (...)
    {
        return -3;
    }
}
```

Đoạn này giả sử thêm declaration `NB_ProcessWithStatus` vào header cùng chữ ký, và `#include <new>` hoặc header thích hợp cho `std::bad_alloc`. **Không catch rồi tiếp tục dùng output cũ** như dữ liệu hợp lệ. Trong hệ production, nên ghi mã lỗi có phạm vi và hàm lấy error details **do native sở hữu, không lộ thông tin nhạy cảm**.

### C# xử lý lỗi nào?

- **Native status -1/-2/-3:** lời gọi đã vào plugin và plugin chủ động báo không thành công. Wrapper có thể ném `InvalidOperationException` hoặc dùng `Try...` để không tạo exceptions ở đường hot.
- **`DllNotFoundException`:** runtime không tìm/không nạp được thư viện; cũng có thể **thiếu một dependency native bậc hai**.
- **`EntryPointNotFoundException`:** đã nạp thư viện nhưng không thấy symbol mong muốn (export/mangling/version).
- **`BadImageFormatException`:** binary không hợp lệ hoặc sai kiến trúc/format trong một số môi trường; lỗi loader cụ thể tùy platform.
- **Native access violation, stack corruption:** có thể làm **Player crash** mà không có exception C# an toàn để bắt.

**Đừng dựa vào một `try/catch(Exception)` trong C# để bảo vệ trước mọi lỗi C++**. Validation trước release, test ABI, fuzz/negative tests và crash symbols đúng build mới là biện pháp bền vững.

## 15. Calling convention: hiểu trước khi chạy Windows x86

`CallingConvention.Cdecl` trong P/Invoke mô tả cách gọi hàm native mà hai phía đã thống nhất. Trên Windows x86 lịch sử có nhiều convention như `__cdecl`, `__stdcall`; chúng có thể khác về stack cleanup/name decoration. Trên Windows x64 và ARM64, nền tảng thường dùng ABI thống nhất cho lời gọi C và khác biệt `cdecl/stdcall` nhiều khi không còn tương tự x86, **nhưng không được vì vậy bỏ qua hợp đồng**.

| C++ khai báo | C# tương ứng | Lưu ý |
| --- | --- | --- |
| `extern "C" int32_t Fn(...)` với C convention mặc định của compiler lab | `CallingConvention.Cdecl` | Quy ước của ví dụ chính. |
| `extern "C" __stdcall Fn(...)` trên Windows x86 | `CallingConvention.StdCall` | Chỉ nếu native thực sự export theo StdCall; tên symbol có thể được decorate. |
| `extern "C"` nhưng không có visibility trong DLL | Chưa đủ để `DllImport` tìm | Cần export symbol trong binary. |
| Hàm C++ overloaded/template/method | Không có một EntryPoint C chung ổn định | Tạo wrapper C không overload. |

**Nếu project không hỗ trợ Windows x86, vẫn phải test Windows x64/Android ARM64/iOS ARM64** vì struct passing, return values, pointer size và native dependencies còn có thể khác. Không dùng thành công ở một target để suy ra đúng trên mọi target.

## 16. Đóng gói native plugin cho từng nền tảng Unity

| Nền tảng | Artifact thường gặp | Chuỗi `DllImport` thường dùng | Điểm cần kiểm |
| --- | --- | --- | --- |
| **Windows Editor/Player** | `NativeBridge.dll`, đúng x86_64 hoặc CPU khác được hỗ trợ | `"NativeBridge"` | Windows plugin load path, phụ thuộc DLL, compiler runtime, target architecture. |
| **Linux** | `libNativeBridge.so` | `"NativeBridge"` | ELF architecture, `-fPIC`, symbol visibility, các `.so` dependencies. |
| **macOS** | `NativeBridge.bundle` hoặc `libNativeBridge.dylib` theo workflow plugin | `"NativeBridge"` khi Unity loader phù hợp | arm64/x86_64/universal binary, signing/notarization nếu cần, dylib dependency paths. |
| **Android** | `libNativeBridge.so` cho từng ABI như `arm64-v8a` | `"NativeBridge"` | NDK ABI, plugin importer/Gradle packaging, min API, native symbols và dependency `.so`. |
| **iOS Player** | `libNativeBridge.a` hoặc mã C++/Objective-C++ được link vào Xcode build | `"__Internal"` khi static-linked | iOS device/simulator architecture, archive linkage, symbol retention, signing, IL2CPP. |
| **WebGL** | C/C++ được biên dịch vào WebAssembly/plugin workflow đặc thù | **Không dùng DLL Windows/Android** | WebGL/Emscripten workflow khác, JavaScript plugin `.jslib` nếu dùng JS; phải làm riêng. |

**Bảng là mô hình tổng quan, không phải tên file/đường Importer bất biến của mọi Unity version.** Đặc biệt iOS có cách tích hợp native source/static libraries qua Unity → Xcode; kết quả phụ thuộc link settings và plugin API. Việc `DllImport("__Internal")` chỉ hợp lệ khi symbol đã thực sự được link vào Player.

### Plugin Importer trong Unity

Một file native được đặt vào `Assets/Plugins` (hoặc package được Unity import) có thể có **Plugin Import Settings**:

- **Select platforms:** bật Editor, Standalone, Android, iOS... đúng mục đích.
- **CPU/Architecture:** chọn x86_64, ARM64 hoặc ABI phù hợp; không gắn file x86_64 vào Android ARM64.
- **Editor compatibility:** nếu Editor chạy trên Windows x64 thì cần Windows x64 DLL; một `.so` Android không thể nạp trên Windows Editor.
- **Standalone target:** bảo đảm plugin đi kèm Player và đúng kiến trúc của build.
- **Android packaging:** xác nhận `libNativeBridge.so` xuất hiện trong APK/AAB đúng ABI; có thể qua Unity importer, Gradle `jniLibs` hoặc AAR theo version/workflow được hỗ trợ.
- **iOS:** import nguồn/static library, kiểm Xcode target/link và loại trừ các binary kiến trúc không hỗ trợ.

Đường thư mục minh họa:

```text
Assets/
  Plugins/
    x86_64/
      NativeBridge.dll
    Android/
      libs/
        arm64-v8a/
          libNativeBridge.so
        armeabi-v7a/
          libNativeBridge.so   (chỉ nếu project hỗ trợ ABI này)
    iOS/
      libNativeBridge.a

Hãy kiểm lại đúng cách Unity version của dự án
nhận diện thư mục CPU và plugin importer;
không coi layout này là quy định chung cho mọi bản.
```

**Đường dẫn build và runtime có thể khác:** plugin binary có thể được copy sang Build Output, nhúng trong APK hoặc static-link vào iOS executable. `DllImport` dùng **library name logic**, không nhập đường dẫn tuyệt đối `C:/dev/plugins/NativeBridge.dll` hay đường trên máy build. Một plugin chỉ chạy được vì nằm trong thư mục làm việc của Editor **chưa chắc được đóng gói vào Player**.

## 17. Windows: kiểm DLL và exported functions

Sau khi biên dịch Windows native library từ header/implementation C++ của bài, đầu ra cho Windows 64-bit thường là `NativeBridge.dll`. Hai nhóm lỗi chính:

1. **Loader không nạp được DLL**: sai đường dẫn, sai bitness hoặc phụ thuộc một DLL khác không tồn tại.
2. **Nạp được nhưng symbol thiếu/sai**: quên `extern "C"`/`__declspec(dllexport)`, file build cũ hoặc `EntryPoint` đánh sai.

Trên môi trường Windows có Visual Studio Build Tools, có thể **kiểm** export table bằng:

```powershell
# Lệnh tham khảo trên máy có công cụ Microsoft.
dumpbin /EXPORTS NativeBridge.dll

# Tìm chính xác những C entry points đã hứa:
# NB_GetAbiVersion
# NB_AddChecked
# NB_Move
# NB_TranslateXYZ
# NB_HashUtf8
# NB_WriteVersionUtf8
```

Đây là lệnh minh họa **không được chạy trong bước viết bài**. Nếu thấy symbol bị name-mangled kiểu C++ hoặc tên không khớp `NB_Move`, sửa export ở **native source/toolchain**, không đổi DllImport thành chuỗi mangled phụ thuộc compiler để “đi đường tắt”.

### Runtime dependencies

Một DLL do MSVC tạo có thể cần Visual C++ runtime hoặc các DLL của SDK. Nếu runtime đó không có trong Player environment, `DllNotFoundException` có thể xảy ra **dù file NativeBridge.dll tồn tại**. Dùng công cụ kiểm dependency thực tế của binary/OS; nếu đóng gói runtime, tuân thủ quyền phân phối và chính sách của platform.

## 18. Android: `libName.so`, ABI và lỗi ở Gradle APK/AAB

Android thường nạp native shared libraries dạng `libNativeBridge.so`; `[DllImport("NativeBridge")]` dùng **tên logic không có tiền tố `lib` và phần mở rộng `.so`** trong workflow Unity phổ biến.

### Những kiểm tra cần làm

1. Build C++ với **Android NDK/ABI thật** của sản phẩm, ví dụ ARM64 (`arm64-v8a`). Đừng copy Windows DLL rồi đổi đuôi thành `.so`.
2. Chọn đúng ABI trong Unity Player Settings/Plugin Importer hoặc Gradle project được Unity xuất.
3. Kiểm APK/AAB cuối có native library trong đường packaging của ABI đó; nếu dùng AAB, kiểm module/split delivery phù hợp thiết bị.
4. Kiểm thư viện **phụ thuộc** có được đóng cùng hoặc nằm trong hệ điều hành như yêu cầu.
5. Chạy trên **máy ARM64 thật**; ghi Android OS/ABI, Unity/IL2CPP, build variant và logcat.
6. Khi nạp lỗi, xem `UnsatisfiedLinkError`/dynamic linker diagnostics cùng logs Unity. Không chỉ nhìn thông báo managed.
7. Khi crash native, cần native symbols của **đúng binary/architecture/build ID** để symbolicate.

### Hai ABI, hai binary

`arm64-v8a` và `armeabi-v7a` là hai ABI khác nhau, không phải hai tên gọi của một file. Nếu project hỗ trợ 32-bit ARM, phải cung cấp binary tương ứng và kiểm package/platform policy. Nếu chỉ hỗ trợ ARM64, hãy chốt scope đúng trong Player Settings và QA; đừng giả vờ đã kiểm trên máy 32-bit.

### Gradle và plugin

Một plugin AAR có thể chứa native `.so` hoặc native libraries được đưa vào `jniLibs` theo workflow. Nếu trùng `libNativeBridge.so` ở hai dependency, Gradle có thể báo duplicate native libs hoặc chọn packaging behavior theo AGP version. Hãy điều tra **nguồn trùng và quyền sở hữu**, không tự `pickFirst` hai binary khác versions chỉ để build thành công. Build pass chưa đủ: sau build, test `NB_GetAbiVersion` trong Player.

## 19. iOS: static linking, `__Internal` và AOT

iOS không dùng `NativeBridge.dll` như Windows. Trong workflow Unity iOS phổ biến, mã C/C++/Objective-C++ hoặc static library được **liên kết vào Xcode target**, để `[DllImport("__Internal")]` gọi các exported C functions đã có trong executable.

### Lưu ý bắt buộc

- Symbol native phải có **C linkage** và được link giữ lại. Một static archive có file nhưng linker không kéo symbol vào executable vẫn có thể gây missing symbol.
- Plugin **phải được build cho kiến trúc iOS device** (thường ARM64) và phù hợp toolchain. Binary của iOS Simulator không nhất thiết dùng cho thiết bị, dù cùng tên architecture.
- Với API C++ cần gọi Objective-C framework, có thể cần **Objective-C++ (.mm)** ở phần implementation; C ABI export vẫn giữ như cũ.
- C# `#if UNITY_IOS && !UNITY_EDITOR` chọn `__Internal` **chỉ ở iOS Player**. Chạy trong Editor phải có thư viện tương ứng host OS hoặc một fallback/mock.
- IL2CPP/AOT làm lộ các vấn đề callback, generic stripping và marshalling; test **đúng backend phát hành** thay vì suy từ Mono Editor.
- Xcode signing, entitlements và plugin dependencies cần được QA; **không** ghi khóa ký hoặc private certificates trong log/artifact public.

**Đừng đọc `DllImport("__Internal")` như tên tệp**. Đây là cơ chế tham chiếu symbol được liên kết vào Player, không phải file cần chép vào thư mục StreamingAssets.

## 20. IL2CPP, stripping và CPU architecture: vì sao cùng C# có thể khác kết quả?

Unity dùng các scripting backends khác nhau theo platform và cấu hình. P/Invoke có thể tồn tại ở cả Mono và IL2CPP, nhưng quá trình sinh code/native link, AOT, callback và build artifacts có khác biệt.

| Chủ đề | Trong Mono Editor | Khi sang IL2CPP/Player |
| --- | --- | --- |
| **Mã `DllImport`** | Runtime có thể resolve thư viện động khi gọi | IL2CPP generated code và native linking phải có entry point/backend phù hợp. |
| **Function pointer callback** | Managed runtime có JIT/GC behavior riêng | AOT restrictions/`MonoPInvokeCallback` và static callback contract cần kiểm. |
| **Struct marshalling** | Có thể tình cờ chạy trong một architecture | ARM64/x64 ABI/padding có thể khác, cần test layout và kết quả. |
| **Managed stripping** | Editor có thể không strip | Callback/delegates/reflective code phải có preservation policy nếu cần. |
| **Native binary** | DLL/.dylib host CPU | Android ELF, iOS static, macOS universal... khác file và loader. |
| **Performance** | Editor overhead + profiler khác Player | Native call overhead, batch throughput, threading có thể thay. |

**Không sửa bằng cách tắt mọi stripping/hạ backend cho production** khi có lỗi. Đọc crash/build/loader report, xác định type/method/native dependency nào bị thiếu, rồi khai báo preservation hoặc sửa ABI đúng phạm vi. Với callback, tham khảo API hiện hành của package/Unity AOT trước khi phát hành.

## 21. Hiệu năng P/Invoke: batch tốt hơn hàng nghìn lời gọi nhỏ?

Với logic di chuyển 120 GameObjects, giả sử mỗi frame gọi tám phép toán native độc lập cho từng object: tổng `120 × 8 = 960` lời gọi P/Invoke. Nếu mỗi lời gọi chỉ làm vài phép cộng/multiplication, chi phí chuyển từ C# sang native/marshalling có thể **lớn hơn phần thuật toán**. Một mảng tính chung có thể giảm số lần qua biên.

### Hai mẫu

```csharp
// Mẫu A: gọi native nhiều lần cho scalar; dễ viết
// nhưng chi phí boundary có thể chiếm phần lớn.
for (int i = 0; i < positions.Length; i++)
{
    for (int k = 0; k < 8; k++)
    {
        positions[i] = NativeBridge.Move(
            positions[i], displacement, 1f);
    }
}

// Mẫu B: gom một buffer xyz và xử lý theo batch.
// Đây là minh họa gọi wrapper: muốn giảm GC, tái dùng
// cả input/output arrays thay vì cấp phát mỗi frame.
float[] transformed = NativeBridge.TranslateXYZ(
    packedXYZ, positions.Length,
    dx, dy, dz);
```

**Hai mẫu không phải benchmark trực tiếp tương đương nếu số phép toán khác nhau**: Mẫu A thực hiện tám lần move, còn B dịch một lần. Muốn A/B công bằng, cần tính phép dịch tổng hợp phù hợp, hoặc đưa cả tám bước vào một batch native và giữ cùng kết quả. Trong game thật, chọn native batch khi đủ dữ liệu và công việc để bù marshalling overhead; nếu C# thuần đã nhanh, việc thêm plugin có thể **chậm hơn**.

### Số giả lập để luyện tính

Giả sử một workload có `960` thao tác nhỏ/frame, overhead trung bình `0,004 ms` mỗi P/Invoke call và **giả định** có thể gom toàn bộ thao tác vào một lời gọi batch mất `0,06 ms` overhead + `0,0008 ms` cho mỗi phần tử:

```text
Gọi riêng:
  960 * 0,004 ms = 3,840 ms/frame (overhead minh họa)

Gọi batch:
  0,06 + 960 * 0,0008
  = 0,828 ms/frame (overhead + native work minh họa)

Chênh lệch số học:
  3,840 - 0,828 = 3,012 ms/frame
```

**Đây là số được đặt cho bài toán**, không phải tốc độ P/Invoke thực của Unity. Hai biểu thức chưa cộng cùng phần work ở đường scalar, nên chỉ chứng minh **một mô hình chi phí giả định**; không được công bố tối ưu 3,012 ms khi chưa đo trên cùng algorithm/output. Khi thực nghiệm, đo tổng CPU work, marshalling allocations, GC, GPU/frame pacing và cả correctness.

### Không pin/unsafe mù quáng

Với dữ liệu lớn, copy mảng trong P/Invoke có thể đáng kể. Có thể cân nhắc buffer unmanaged, `unsafe` pointers hoặc cơ chế tương tác `NativeArray<T>` khi có hợp đồng API phù hợp. Nhưng pointer tới managed array chỉ hợp lệ khi pinned trong phạm vi được phép; một pointer còn sống sau khi GC di chuyển/hủy array là lỗi nghiêm trọng. **Không truyền `NativeArray` hay Unity native container như một con trỏ C bình thường** khi chưa xác định allocator/lifetime/job safety và platform support.

## 22. Quy trình tích hợp từ source C++ tới Player chạy được

Một pipeline thực tế có thể tách thành **sáu cổng kiểm chứng**, tránh nhìn “Unity Editor Play thành công” rồi cho rằng mọi thiết bị đều dùng được plugin:

```mermaid
flowchart TD
    Source[C++ header + source + ABI contract] --> Build[Native toolchain theo platform và CPU]
    Build --> Export[Kiểm exported symbols + native dependencies]
    Export --> Import[Unity Plugin Importer + C# DllImport]
    Import --> Player[Build Player Mono/IL2CPP theo target]
    Player --> Smoke[Runtime smoke: ABI version, scalar, struct, buffer, UTF-8]
    Smoke --> Gate{Kết quả}
    Gate -->|PASS| Measure[Profiling + packaging + release QA]
    Gate -->|FAIL| Investigate[Fix ABI/packaging/version và build lại]
    Investigate --> Source
```

1. **Khóa hợp đồng header:** version, symbol names, calling convention, số byte từng kiểu/struct, units của count/capacity và mã lỗi.
2. **Build native binary theo toolchain được hỗ trợ:** Windows/MSVC hoặc Clang tương thích, Android NDK đúng ABI, Xcode/iOS đúng architecture, macOS/Linux toolchain theo target. Không dùng một binary cho mọi hệ điều hành.
3. **Kiểm exports/dependencies:** không có C++ name mangling, đúng tên `NB_...`, không thiếu native library bậc hai.
4. **Import vào Unity:** set Plugin Importer platforms/CPU, giữ C# library name thống nhất, không duplicate DLL/AAR/.so không kiểm soát.
5. **Build Player và smoke test:** chạy `VerifyAbi` trước, lần lượt thử scalar, struct, array, UTF-8, mã lỗi; kiểm output và crash logs trên thiết bị thật.
6. **Đo và phát hành:** benchmark P/Invoke ở tải thật, memory, GC, frame pacing; lưu hash/version native binary, Unity/IL2CPP, symbols và biên bản QA.

### Manifest build plugin nên có gì?

```text
gameBuildId       : Game-0.7.4-RC2
sourceRevision    : <revision id>
unityVersion      : <exact editor version>
scriptingBackend  : Mono / IL2CPP
platform          : Windows / Android / iOS ...
targetArchitecture: x86_64 / arm64-v8a / arm64 ...
nativeLibraryName : NativeBridge
nativeAbiVersion  : 1
nativeSourceHash  : <source/build artifact id>
nativeBinaryHash  : <SHA-256 of library, if applicable>
exportsChecked    : NB_GetAbiVersion, NB_Move, ...
nativeDependencies: <names and compatible versions>
pluginImporter    : <platform + CPU setting>
buildVariant      : Development / Release-like / Release
artifactHash      : <final Player hash>
testDeviceAndOS   : <device code + OS version>
```

**Không đưa signing keys, passwords, token dịch vụ hoặc private credentials** vào manifest. Với iOS static linking, file `.a` và Player binary cuối có hashes khác; phải lưu mapping rõ ràng giữa source library và final app artifact.

## 23. Chẩn đoán khi Unity báo thiếu thư viện hoặc trả kết quả sai

| Triệu chứng | Lỗi ưu tiên kiểm tra | Phương pháp xác nhận |
| --- | --- | --- |
| `DllNotFoundException` trong Windows Editor | Không có DLL đúng CPU trong plugin path, hoặc thiếu phụ thuộc DLL | Plugin Importer Editor/CPU, Player/Editor logs, dependency inspection. |
| `DllNotFoundException` trên Android | `libNativeBridge.so` thiếu trong packaged ABI, thiếu dependency, loader/search path | Xem APK/AAB và logcat/native loader message trên thiết bị. |
| `EntryPointNotFoundException` | Quên `extern "C"`, không export, sai tên `EntryPoint` hoặc native version | Export table `dumpbin`/`nm`, gọi `NB_GetAbiVersion`, so header. |
| `BadImageFormatException` | Sai bitness/định dạng hoặc binary hỏng trong môi trường báo lỗi kiểu này | Xem file format/architecture, plugin target/CPU, binary hash. |
| Build iOS báo undefined symbol | Static archive không link symbol, sai tên C hoặc architecture | Xcode linker logs, archive symbols, plugin setting, `__Internal`. |
| Model data đúng ở Windows nhưng sai ở Android | C# signature, alignment, pointer size hoặc numeric assumptions | Kiểm `sizeof`, `Marshal.SizeOf`, test bytes/field offsets per target. |
| Giá trị `bool` bất thường | Native C++ bool (thường 1 byte) không khớp managed bool marshalling mặc định | Dùng `uint8_t ↔ byte` hoặc attribute marshalling rõ. |
| Chuỗi tiếng Việt bị lỗi dấu | C++ xử lý UTF-8 nhưng C# gửi ANSI/UTF-16 hoặc count theo ký tự | Dùng `Encoding.UTF8.GetBytes` + `byte[].Length`; test ký tự đa byte. |
| Crash khi mảng có 5 points | Capacity truyền theo bytes thay vì floats, out buffer nhỏ | So `pointCount*3`, capacity units, wrapper validation và sanitizer native. |
| Crash sau unload Scene | Callback native đang gọi tới delegate/handle đã giải phóng | Unregister, dừng worker, chờ callbacks, dọn đúng owner. |
| Memory tăng sau nhiều Scene | Native handle không Dispose hoặc library giữ buffers | Test create/read/destroy loop, native leak tooling, Unity/OS memory. |
| P95 tăng dù thuật toán native rất nhỏ | Gọi P/Invoke quá nhiều lần, copy arrays/encode string mỗi frame | Profiler, microbenchmark đúng algorithm, batch/reuse buffers. |
| Release IL2CPP lỗi dù Editor Mono chạy | AOT callback, native linkage, stripping/backend/CPU khác | Test Player đúng backend, inspect native symbols và preservation policy. |

### Cây quyết định ngắn

```text
1. Có lỗi load DLL/.so ngay lần gọi đầu?
   -> Có: kiểm artifact, architecture, importer, native dependencies.
   -> Không: sang 2.

2. Có EntryPointNotFound?
   -> Có: kiểm extern "C", export table, EntryPoint, ABI version.
   -> Không: sang 3.

3. API trả status lỗi?
   -> Có: kiểm count/capacity, null pointer, overflow, input contract.
   -> Không: sang 4.

4. Giá trị sai hoặc crash ngẫu nhiên?
   -> Kiểm struct layout, bool/long/size_t, array lifetime,
      native exception boundary, callback threading và ownership.

5. Đúng chức năng nhưng chậm?
   -> Đo boundary calls, marshalling copies, batch equivalence,
      frame P95/GC và memory trên Release-like Player.
```

**Không sửa bằng cách đổi `DllImport` sang mọi tên library và convention ngẫu nhiên.** Mỗi giả thuyết phải gắn với bằng chứng loader/export/ABI cụ thể, rồi build lại **đúng target**.

## 24. Đặt ranh giới an toàn cho native code

Native C++ chạy trong cùng tiến trình Player, có thể đọc/ghi pointer và gây crash toàn game. So với C# managed, **sai quyền truy cập bộ nhớ** khó được runtime bảo vệ hoặc thu hồi thành exception an toàn.

### Bốn lớp phòng ngừa

- **Design-time:** chỉ export API nhỏ, không lộ C++ class/allocator, không nhận pointer lifetime dài nếu không cần, version hóa ABI.
- **Build-time:** compiler warnings, native sanitizers ở môi trường/devices được hỗ trợ, symbol checks và ABI tests. Sanitizer/dev build **không phải** phép đo FPS phát hành.
- **Run-time:** kiểm null/count/overflow, giới hạn input do network/save truyền vào, status codes, không throw C++ qua boundary, main-thread rules.
- **Release-time:** test đúng native binary hash/CPU, crash symbols riêng, kiểm signing/packaging, monitor crashes, quy trình rollback.

### Không nhầm hiệu năng native với an toàn

Một hàm C++ chạy nhanh hơn nhưng bỏ qua buffer validation để giảm vài nanosecond có thể gây memory corruption. Với payload từ mạng hoặc dữ liệu lưu không đáng tin, phải có contract xác thực **số byte và cấu trúc** trước khi đưa vào native. Một checksum FNV-1a như `NB_HashUtf8` chỉ là demo hash **không có bảo đảm an toàn mật mã** và không thay chữ ký, integrity hash bảo mật hay server authorization.

**Không nên gọi Unity API trực tiếp từ một native background thread** bằng cách đoán layout của managed objects. Nếu thực sự dùng Unity Native Rendering Plugin hoặc các giao diện native do Unity cung cấp, phải theo đúng API/luồng được công bố; `DllImport` thuần không tự cấp quyền truy cập Unity engine objects.

## 25. Ma trận QA: từ scalar tới nhiều bản Player

| Mã | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| N01 | DLL Windows x64 được Unity Editor nạp | `NB_GetAbiVersion() == 1` và không thiếu dependency DLL. |
| N02 | Windows Player Release-like x64 | Cùng ABI exports, scalar/array/struct test đúng, không phụ thuộc thư mục Editor. |
| N03 | Android ARM64 Player IL2CPP | `libNativeBridge.so` đúng ABI trong package, các calls hoạt động trên thiết bị. |
| N04 | Android 32-bit nếu product hỗ trợ | Có binary tương ứng riêng và test đúng máy; không dùng ARM64 thay thế. |
| N05 | iOS Player IL2CPP trên thiết bị | Static linking `__Internal` có symbol, app load/call được. |
| N06 | macOS/Linux target nếu scope hỗ trợ | Đúng architecture, plugin importer, loader dependencies và QA. |
| N07 | `NB_GetAbiVersion` native khác C# expected | Wrapper chặn, không gọi API có ABI sai. |
| N08 | `NB_AddChecked(4, 7)` | Result = 11, status 0. |
| N09 | `NB_AddChecked(int.MaxValue, 1)` | Trả -2, không signed-overflow undefined behavior. |
| N10 | `NB_AddChecked` với null out pointer từ native harness | Trả -1, không dereference null. |
| N11 | `NB_Move` với vector (1,2,3) và (4,0,-2), multiplier 0,5 | Trả (3,2,2), struct 12 bytes/layout đúng. |
| N12 | Struct/native field offsets trên x64 và ARM64 | Kích thước và offset được xác nhận theo ABI, không chỉ suy từ Editor. |
| N13 | `NB_TranslateXYZ` với 5 points, 15 floats output | Status 0, mỗi x/y/z được dịch đúng. |
| N14 | `NB_TranslateXYZ` với capacity 5 thay vì 15 | Trả -2; wrapper không dùng output khi lỗi. |
| N15 | Input count zero | Không đọc pointer, trả thành công hoặc hành vi rỗng theo contract. |
| N16 | Input count âm hoặc vượt kích thước | Bị wrapper/native từ chối, không đọc memory ngoài buffer. |
| N17 | String UTF-8 `"pha lê"` | Hash giống C++ với cùng bytes/length; dấu tiếng Việt không biến dạng. |
| N18 | Chuỗi UTF-8 có byte zero | Native xử lý đủ byteCount, không cắt theo `strlen`. |
| N19 | `NB_WriteVersionUtf8` buffer đủ | Có NUL, return payload byte count, decode chính xác. |
| N20 | `NB_WriteVersionUtf8` buffer thiếu | Trả -2, không ghi vượt capacity. |
| N21 | C++ bool so C# bool (negative test) | Phát hiện ABI mismatch và đổi contract sang `uint8_t` hoặc attribute đúng. |
| N22 | Opaque handle Create→Read→Dispose 100 lần | Không leak đáng kể, không double-free, không use-after-free. |
| N23 | Đọc sau Dispose | Wrapper ném `ObjectDisposedException`; không gọi native với handle cũ. |
| N24 | Callback từ worker thread nếu feature có | Chuyển dữ liệu về main thread, không gọi Unity API trực tiếp. |
| N25 | Scene unload trong lúc native callback pending | Unregister/ownership an toàn, không callback vào object đã bị Destroy. |
| N26 | Release IL2CPP/AOT với callback nếu feature có | Static callback, keep/preserve rules và native lifetime đúng. |
| N27 | Native binary thiếu/sai CPU (negative test) | Build/QA chặn; loader log được phân loại đúng, không phát hành. |
| N28 | Missing native dependency (negative test) | Nhận diện dependency bậc hai, không chỉ báo “file DLL chính có mặt”. |
| N29 | So per-object P/Invoke và batch với **cùng phép tính** | Kết quả số tương đương trong tolerance, CPU/GC được đo hợp lệ. |
| N30 | Sustained 20 phút trên thiết bị đích | P95/frame budget, OS peak memory, crash logs được thu riêng Dev/Release-like. |
| N31 | Source/ABI header và DLL không khớp phiên bản | CI/plugin test chặn ngay ở `VerifyAbi` hoặc export validation. |
| N32 | Final signed/distributed Player | Artifact hash, native binary version, architecture và kết quả smoke đúng bản đã QA. |

**Bằng chứng đề nghị:** Unity version, scripting backend, native compiler/toolchain, `NB_GetAbiVersion`, package/target CPU, mã build/hash, Plugin Importer settings, dump exports, runtime logs, OS/device, test inputs/expected/actual, P50/P95 frame intervals, GC/memory, crash symbols theo binary. Test chỉ trong Editor phải được gắn nhãn **Editor**, không ghi PASS Android/iOS nếu chưa chạy Player.

## 26. Bài tập thực hành: phát hành NativeBridge trên hai hệ điều hành

### Đề bài

Một nhóm Unity có 120 đối tượng trong Scene, mỗi đối tượng cần thực hiện 8 phép dịch vị trí trong một frame. Nhóm đã có native library với C ABI:

```cpp
extern "C" int32_t NB_AddChecked(
    int32_t a, int32_t b, int32_t* outResult);

extern "C" int32_t NB_Move(
    NB_Vec3 position, NB_Vec3 displacement,
    float multiplier, NB_Vec3* outPosition);

extern "C" int32_t NB_TranslateXYZ(
    const float* xyz, int32_t pointCount,
    float dx, float dy, float dz,
    float* result, int32_t resultCapacityFloats);

extern "C" int32_t NB_HashUtf8(
    const uint8_t* utf8, int32_t byteCount,
    uint32_t* outHash);
```

**Ghi nhớ:** trong thư viện thật, declaration vẫn phải có **visibility macro `NB_EXPORT`** phù hợp target; những prototype rút gọn trên chỉ cho biết tên/kiểu để làm bài. Android đích dùng **ARM64 + IL2CPP**, Windows đích dùng **x64**. iOS là câu mở rộng, không thuộc hai target tối thiểu của bài.

Các số benchmark dưới đây **hoàn toàn giả định**, không phải số đo Unity:

| Chỉ số | Giá trị |
| --- | ---: |
| Đối tượng | **120** |
| Phép toán trên mỗi đối tượng trong một frame | **8** |
| P/Invoke overhead giả định của lời gọi scalar | **0,004 ms/call** |
| Một batch call overhead giả định | **0,06 ms** |
| Native batch work giả định | **0,0008 ms/element** |
| Mục tiêu Player | **60 FPS** (khoảng 16,67 ms/frame) |
| Mẫu buffer | **5 điểm xyz** |

### Yêu cầu

1. Giải thích vì sao `extern "C"` cần thiết nhưng chưa đủ để export một function từ Windows DLL. Nêu vai trò `__declspec(dllexport)`, tên symbol và `DllImport(EntryPoint=...)`.
2. Viết mapping `NB_Move` từ C++ sang C# gồm hai `NativeVec3` input, `float multiplier` và `out NativeVec3`. Vì sao cần `StructLayout(LayoutKind.Sequential)`?
3. Viết `DllImport` cho `NB_AddChecked` và xác định kết quả/status khi gọi `(int.MaxValue, 1)`.
4. Với 5 điểm, tính số phần tử float và số bytes của input/output. Truyền `resultCapacityFloats = 5` có đúng không? Có được coi 60 bytes là capacity 60 floats không?
5. Nêu lý do cần `Encoding.UTF8.GetBytes("pha lê")` và `byte[].Length`, thay vì truyền `string.Length` như số byte.
6. Đặt tên artifact + chuỗi `DllImport` cho **Windows x64** và **Android ARM64**, giải thích vì sao không thể đổi đuôi DLL thành SO rồi dùng.
7. Nếu có iOS, vì sao `#if UNITY_IOS && !UNITY_EDITOR` dùng `"__Internal"`? Cần kiểm gì trong Xcode?
8. Tính **số P/Invoke calls/frame** của cách gọi scalar, overhead tổng theo số giả định, chi phí batch theo công thức và mức chênh số học. Vì sao không thể kết luận đó là FPS gain thực?
9. Một SDK cấp phát `void*` bằng C++ `new`, C# đã có `IntPtr`. Hãy giải thích nơi gọi Destroy và tại sao `Marshal.FreeHGlobal` không thay thế native Destroy.
10. Lập sáu ca QA bắt buộc gồm ABI version, struct, buffer capacity, UTF-8, architecture và một lỗi native loader. Đưa ra ít nhất hai thông tin metadata cần lưu theo Player binary.

### Đáp án tự đối chiếu

- **Export:** `extern "C"` tránh C++ name mangling, còn Windows DLL cần `__declspec(dllexport)`/`.def` hoặc cơ chế export tương ứng. `DllImport` tìm đúng `NB_Move`, không phải tên mangled tùy compiler.
- **Struct:** `NB_Vec3` gồm ba `float`, C# `NativeVec3` Sequential với ba field `float x/y/z` theo thứ tự; dùng `out NativeVec3` cho `NB_Vec3*` output. Kích thước thông thường 12 bytes trong lab, vẫn phải test target.
- **Cdecl:** `[DllImport("NativeBridge", EntryPoint="NB_AddChecked", CallingConvention=CallingConvention.Cdecl)] private static extern int Add(int a, int b, out int result);`. `int.MaxValue+1` bị chặn và status **-2**, không dùng `result` sau lỗi.
- **Buffer:** 5 điểm × 3 floats = **15 floats**; mỗi float 4 bytes nên **60 bytes**. `resultCapacityFloats=15` là capacity đúng, `5` thiếu và trả -2; `60` trong unit floats là khai báo sai.
- **UTF-8:** chuỗi tiếng Việt có ký tự nhiều byte; byteCount phải là số bytes thực của `Encoding.UTF8.GetBytes`. Hash FNV-1a minh họa không phải cryptographic integrity.
- **Windows x64:** `NativeBridge.dll` và `[DllImport("NativeBridge")]`, có export C và đúng DLL dependencies.
- **Android ARM64:** `libNativeBridge.so` build bằng Android NDK cho `arm64-v8a`, nhưng `DllImport("NativeBridge")` vẫn dùng tên logic; kiểm file trong APK/AAB và gọi thật từ Player.
- **iOS:** static-linked archive/source được link vào binary Player; `"__Internal"` tra symbol trong binary, phải kiểm ARM64 device, Xcode linker/export/signing.
- **Calls:** `120×8=960 calls/frame`. Overhead scalar `960×0,004=3,840 ms`. Chi phí batch mẫu `0,06+960×0,0008=0,828 ms`; chênh số học `3,012 ms/frame`. **Chưa phải performance gain thực** vì phải thêm cùng native work vào hai phương án và xác minh số phép toán/outputs tương đương, marshalling/GC/frame pacing.
- **Memory owner:** `void*` được cấp bằng `new` phải trả cho `NB_Destroy...` của cùng native library. C# wrapper dùng `IDisposable`/lifetime guard; không dùng `Marshal.FreeHGlobal` sai allocator.
- **Release:** Build gate lưu version/hash native binary, Unity/IL2CPP version, platform/architecture và exact Player artifact; Editor PASS không thay Player/device PASS.

## 27. Những hiểu nhầm khiến plugin C++ dễ lỗi

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`extern "C"` tự xuất hàm vào DLL.” | C linkage khác symbol visibility; Windows cần export. |
| “Tên C# method tự phải giống tên C++.” | Có thể dùng `DllImport(EntryPoint=...)` và wrapper tên khác. |
| “`DllImport("NativeBridge.dll")` chạy được trên mọi máy.” | Dùng tên logic, phân phối binary đúng target và importer. |
| “C++ `long` tương đương C# `long`.” | C++ long có kích thước ABI-dependent; C# long cố định 64-bit. |
| “`bool` tự luôn là 1 byte ở P/Invoke.” | Default marshalling và native bool/BOOL khác nhau; fix contract. |
| “`string.Length` là số byte UTF-8.” | Phải encode và truyền đúng `byte[].Length`. |
| “`size_t` luôn là 64-bit.” | Theo pointer width/ABI; có target 32-bit. |
| “Native có thể nhớ pointer C# array mãi mãi.” | GC/lifetime/pinning không được bảo đảm sau scope P/Invoke. |
| “`[Out] float[]` tự giới hạn mọi write native.” | Marshaler không thay kiểm capacity/length trong C++. |
| “C# nhận pointer của C++ thì dùng `FreeHGlobal`.” | Free theo đúng allocator/API đã tạo pointer. |
| “`DllNotFoundException` chứng minh file DLL chính không có.” | Có thể thiếu native dependency bậc hai hoặc loader không nhận binary. |
| “Một lỗi access violation chắc bắt được bằng `catch(Exception)`.” | Native memory corruption thường có thể crash Player. |
| “Editor Windows PASS thì Android IL2CPP PASS.” | Khác OS/CPU loader/backend/ABI/packaging. |
| “iOS có một file `NativeBridge.dll` cần chép vào app.” | iOS Player thường static-link và dùng `__Internal`. |
| “Cứ gọi native cho từng float là nhanh hơn C#.” | P/Invoke overhead/marshalling có thể lớn hơn tính toán. |
| “Đổi tên `std::vector` cho giống C# List là marshal được.” | C++ object layout không có C ABI dùng chung. |
| “Lỗi được giải quyết khi build thành công.” | Phải kiểm export, installed binary và Player runtime/negative tests. |

## 28. Checklist bàn giao một C ABI plugin cho Unity

| Câu hỏi | Dấu hiệu hoàn thành |
| --- | --- |
| Có một header hợp đồng duy nhất không? | C symbols, types, counts/units, error codes và ABI version rõ. |
| Hàm có `extern "C"` và export visibility đúng chưa? | Export table kiểm đúng `NB_...`, không C++ mangling. |
| Calling convention có khớp không? | Native C convention và `CallingConvention.Cdecl` của bài tương ứng. |
| Kiểu scalar đã chốt fixed-width chưa? | `int32_t`/`uint32_t`/`float`/`double` tương ứng C#. |
| Struct layout/packing được kiểm không? | `sizeof`/`offsetof` native và `Marshal.SizeOf`/`OffsetOf` tương ứng theo target. |
| Mọi con trỏ đều có ownership và length không? | Không giữ pointer C# quá lifetime; native handles có Destroy. |
| Chuỗi có encoding tường minh không? | UTF-8 bytes + count/capacity, không dựa ANSI/wchar mặc định. |
| Có kiểm null/capacity/overflow và mã lỗi không? | Native trả status, C# không dùng output khi fail. |
| Exception có dừng ở biên C++ không? | Không throw C++ xuyên `DllImport`/callback. |
| Có dùng Unity API đúng thread không? | Main thread dispatch cho callbacks; không dereference Unity objects từ native. |
| Native binary có đúng CPU/OS không? | Windows x64, Android ARM64, iOS ARM64... được test theo phạm vi hỗ trợ. |
| Plugin Importer và Player packaging đúng không? | Binary/archives/dependencies đúng variant, không chỉ có ở Editor. |
| iOS static-link được kiểm khi áp dụng chưa? | `__Internal`, Xcode symbols/signing/architectures chính xác. |
| Mono và IL2CPP/AOT có kiểm riêng chưa? | Có Player smoke/ABI tests, không dựa mỗi Editor. |
| Có số liệu overhead/GC và phép batch tương đương chưa? | So cùng thuật toán/output/trên thiết bị, phân biệt Dev Profiling và Release-like. |
| Có native crash symbols và metadata phát hành chưa? | Binary/build hash và symbols đúng version, không lộ secrets. |
| QA đã có cả positive lẫn negative cases chưa? | Thiếu DLL/entry point, sai buffer, overflow, UTF-8, Dispose và Scene unload. |

**Ghi nhớ:** đưa một thuật toán C++ vào Unity không phải chỉ thêm file `.dll` và viết `[DllImport]`. Hãy bắt đầu bằng **giao diện C nhỏ, có version**, xuất đúng symbol với `extern "C"` và visibility phù hợp, khai báo **chính xác kiểu, calling convention, struct layout và count/capacity** ở C#. Giữ **UTF-8 tường minh** và quy tắc **ai cấp phát, người đó định nghĩa hàm giải phóng**; không cho exceptions/pointers/callbacks vượt ranh giới thiếu kiểm soát. Cuối cùng, đóng gói và thử **đúng Windows/Android/iOS Player, architecture và Mono/IL2CPP**, rồi đo hiệu năng khi tác vụ lặp thực sự đủ lớn để lợi ích native vượt chi phí P/Invoke.
