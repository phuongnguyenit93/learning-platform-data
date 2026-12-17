# Chốt kích thước bộ đệm, quyền sở hữu vùng nhớ và bên chịu trách nhiệm giải phóng

Một game Unity dùng plugin C++ để giải mã bản đồ, đọc dữ liệu cảm biến hoặc chuyển đổi texture. C# truyền mảng byte dài 512 vào native; hàm C++ lại nghĩ đó là **512 ký tự** rồi ghi thêm dấu kết thúc chuỗi. Hoặc native trả một con trỏ mới cấp bằng `malloc`, C# gọi `Marshal.FreeHGlobal` thay vì hàm giải phóng của plugin. Những lỗi ấy có thể gây tràn bộ đệm, hỏng heap, crash ngẫu nhiên sau nhiều scene và lỗi chỉ xuất hiện trên thiết bị ARM64/IL2CPP.

Bài thuộc chương **Plugin C++ cho Unity** trong module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, kết hợp scene, GameObject/prefab, C#/`MonoBehaviour`, âm thanh/hình ảnh, dữ liệu và đo hiệu năng trên thiết bị đích. Mục tiêu là viết ra **hợp đồng vùng nhớ tại ranh giới native–managed** trước khi viết P/Invoke: kích thước tính bằng gì, ai cấp phát, ai được ghi, con trỏ có hiệu lực tới khi nào và **bên nào phải giải phóng**.

Bài dùng một plugin giả định tên `UnityBufferLab` với hai API độc lập: `UB_HexEncode` (C# sở hữu bộ đệm đầu vào và đầu ra) và `UB_CreateGreeting`/`UB_ReleaseBuffer` (C++ cấp và giải phóng bộ đệm kết quả). Có mã C++/C# tự chứa, lưu ý về UTF-8, GC pinning, callback bất đồng bộ, Windows/Android/iOS, kiểm thử với Unity Player và bài thực hành có đáp án.

**Giới hạn phiên bản:** ví dụ dùng ABI C phổ biến và `DllImport` của C#. Cách đóng gói thư viện, backend Mono/IL2CPP, namespace hoặc quy trình import có thể khác theo Unity Editor, package và target thực tế. Phải build/test đúng architecture và player, không coi ví dụ là một binary dựng sẵn hay bằng chứng đã chạy trên mọi nền tảng.

## 1. Trước khi gọi native: viết hợp đồng buffer thành bảng

Một lời gọi như `ProcessData(pointer)` không cho biết đủ để lập trình an toàn. Cần ít nhất các thuộc tính sau:

| Thuộc tính | Cần chốt rõ | Ví dụ trong bài |
| --- | --- | --- |
| **Loại dữ liệu** | UTF-8 text, binary, RGBA pixels, floats, struct? | Mảng `uint8_t` nhị phân |
| **Đơn vị kích thước** | Byte, phần tử, ký tự Unicode, row pitch? | `uint32_t` đếm **byte** |
| **Input length** | Bao nhiêu byte **được phép đọc** | `sourceLength = 3` |
| **Output capacity** | Bao nhiêu byte **đã cấp phát và được phép ghi** | `destinationCapacity = 5` |
| **Required/produced length** | Cần/đã ghi bao nhiêu byte, có gồm terminator không? | `requiredBytes = 6`, **không** gồm NUL |
| **Chủ sở hữu** | C# hay C++ cấp phát? | Hai ví dụ đối chiếu |
| **Người giải phóng** | C# GC/`GCHandle.Free` hay plugin `UB_ReleaseBuffer`? | **Cùng bên/allocator phù hợp** |
| **Vòng đời** | Chỉ trong call sync, xuyên frame hay đến Release? | Mảng pinned chỉ trong call |
| **Hợp lệ khi lỗi** | Hàm có ghi một phần trước khi trả lỗi không? | `BUFFER_TOO_SMALL` không ghi output |
| **Threading** | Plugin có giữ pointer/gọi callback sau khi trả về? | Hai API ví dụ đều **đồng bộ** |
| **Alignment/ABI** | C hay C++ linkage, kiểu int, calling convention, packing? | `extern "C"`, `uint32_t`, Cdecl |
| **Đa nền tảng** | .dll/.so/static iOS, ABI x64/ARM64 | Binary theo target |

**Ba câu hỏi phải trả lời trước mọi dòng `Marshal.Copy`:** vùng nhớ được cấp ở đâu, có **ít nhất bao nhiêu byte hợp lệ**, và ai có quyền giải phóng nó. Không chốt được thì chưa nên kết nối Unity gameplay với con trỏ ấy.

### 1.1. Bốn kích thước thường bị nhầm

- `sourceLength`: lượng **dữ liệu đầu vào thực sự có thể đọc**, tính bằng byte, không phải tổng sức chứa của mảng có thể lớn hơn.
- `destinationCapacity`: số byte **vùng đích đã cấp phát**, giới hạn trên tuyệt đối cho mọi lần ghi.
- `requiredBytes`: số byte **cần có** để chứa kết quả theo hợp đồng, hữu ích khi hỏi kích thước trước.
- `writtenBytes`: số byte **thực sự đã viết khi thành công**; có thể bằng hoặc khác `requiredBytes` tùy API. Ví dụ `UB_HexEncode` đặt `requiredBytes` bằng độ dài kết quả và nếu thành công viết đúng bấy nhiêu.

**Không tráo khái niệm:** vùng đích có capacity 1.024 byte không chứng minh kết quả chứa 1.024 byte. Đọc lại quá `writtenBytes` có thể lấy dữ liệu cũ/chưa khởi tạo. Ngược lại, nếu source 12 bytes nhưng báo `sourceLength = 120`, native có thể đọc ngoài vùng hợp lệ dù output rất lớn.

### 1.2. Ai cấp phát thì ai giải phóng?

| Hợp đồng | Ai cấp phát | Bên native được làm gì? | Ai giải phóng? |
| --- | --- | --- | --- |
| **Caller-owned input** | C# tạo `byte[]` và pin trong call | Chỉ đọc đúng `sourceLength`, không giữ pointer sau return | C# bỏ pin khi return; GC quản lý mảng |
| **Caller-owned output** | C# tạo `byte[]` và pin trong call | Ghi tối đa `destinationCapacity`, báo số byte dùng | C# bỏ pin; **C++ không free pointer** |
| **Callee-owned result** | C++ `malloc`/allocator của plugin | Trả `pointer + length` với ownership rõ | C# gọi **hàm Release của chính plugin** |
| **Native persistent object** | C++ cấp state/handle tồn tại nhiều frame | Chỉ thao tác qua API handle | C# gọi `DestroyHandle` khi đã ngừng mọi yêu cầu |
| **Unity NativeArray / NativeSlice** | Allocator của Unity/Collections hoặc cơ chế được tài liệu cho phép | Chỉ mượn pointer theo lifetime, alignment và Job safety | Bên sở hữu NativeArray/allocator Unity thích hợp |
| **Marshal.AllocHGlobal** | C# cấp unmanaged memory bằng API tương ứng | Chỉ mượn hoặc ghi theo capacity | C# gọi `Marshal.FreeHGlobal`, **không** gọi `free` của plugin |

**Nguyên tắc:** *bên nhận con trỏ không tự trở thành chủ sở hữu*. Plugin có thể có quyền **ghi vào vùng nhớ** mà không có quyền **giải phóng vùng nhớ** đó. Một con trỏ không chứa thông tin allocator, capacity hoặc lifetime; chúng phải được quy định **ngoài con trỏ** bằng API/documentation.

## 2. Cố định ABI giữa C++ và C# trước khi truyền vùng nhớ

ABI (*Application Binary Interface*) xác định cách hàm được export, kiểu tham số, kích thước số nguyên, con trỏ và calling convention đi qua biên giới managed/native. Compiler C++ có thể biến đổi tên symbol (*name mangling*), có ngoại lệ C++ và các layout type không tương thích với C# mặc định.

### 2.1. Lựa chọn an toàn cho API trong bài

- Export **C ABI** bằng `extern "C"`, không export trực tiếp `std::vector`, `std::string` hoặc class có destructor/virtual methods cho P/Invoke tiêu chuẩn.
- Dùng `uint8_t` cho byte, `uint32_t` cho số byte trong ví dụ, `int32_t` cho mã kết quả. Ở C# tương ứng là `byte`, `uint`, `int`.
- Dùng `IntPtr` cho con trỏ và `out uint` cho độ dài; không cast native pointer sang `int` vì pointer 64 bit có thể bị cắt.
- Chọn và thống nhất `CallingConvention.Cdecl`. Trên nhiều target x64 calling convention có thể được chuẩn hóa, nhưng **không lấy một máy chạy được làm bằng chứng ABI đúng mọi nền tảng**.
- Trả **mã lỗi rõ** thay vì để exception C++ xuyên qua biên P/Invoke. Hàm native ở ví dụ là `noexcept`.
- Tài liệu hóa **NULL + length 0**, tình huống capacity thiếu, buffer alias, lỗi bộ nhớ và nguyên tắc trả length.
- Không dùng `sizeof(size_t)` để tự suy mẫu số ở C#: `size_t` có thể khác giữa 32-bit và 64-bit; với API file lớn, chọn kiểu cố định hoặc một hợp đồng native-sized có khai báo chính xác.

### 2.2. Các mã trạng thái trong ví dụ

| Giá trị `int32_t` | Tên | Ý nghĩa | Output |
| ---: | --- | --- | --- |
| `0` | `UB_OK` | Thành công | Viết đúng `requiredBytes` nếu lớn hơn 0 |
| `1` | `UB_BUFFER_TOO_SMALL` | Cần thêm capacity | **Không ghi** dữ liệu; trả số byte cần |
| `-1` | `UB_INVALID_ARGUMENT` | Pointer/length sai theo hợp đồng | Không ghi output; có thể chưa biết required |
| `-3` | `UB_SIZE_OVERFLOW` | Độ dài kết quả vượt phạm vi `uint32_t` | Không ghi output |
| `-4` | `UB_OUT_OF_MEMORY` | C++ không cấp phát được | Không trả pointer hợp lệ |

Mã lỗi mang ý nghĩa ổn định giữa hai ngôn ngữ. Không tái sử dụng một mã cho “không đủ buffer” và “plugin không tìm thấy file” nếu C# cần quyết định có **retry bằng capacity lớn hơn** hay báo lỗi cho người chơi.

### 2.3. Binary không phải chuỗi C

Ví dụ đầu vào `[0x00, 0x8F, 0xFF]` có **3 byte**, nhưng byte đầu là zero. Nếu native gọi `strlen((char*)source)`, nó sẽ tưởng chuỗi rỗng, mất toàn bộ dữ liệu. API binary phải nhận **pointer + byte length** tách biệt. Chỉ dùng terminator khi hợp đồng **thực sự là C string**, đã cấp đủ bộ nhớ và đã biết encoding.

## 3. Thiết kế 1: C# sở hữu cả input lẫn output

Ta viết plugin C++ chuyển mỗi byte thành **hai ký tự ASCII hex viết hoa**. Đây là bài lab dễ đếm kích thước, không phụ thuộc Unity graphics API. Đầu vào `[0x00, 0x8F, 0xFF]` cho output `"008FFF"` dài **6 bytes**; output không thêm byte NUL.

### 3.1. Hợp đồng `UB_HexEncode`

```text
Signature (C ABI):
UB_HexEncode(
    const uint8_t* source,
    uint32_t sourceLength,
    uint8_t* destination,
    uint32_t destinationCapacity,
    uint32_t* requiredBytes)

Inputs:
  source + sourceLength:
      vùng đọc, có thể NULL chỉ khi sourceLength = 0
  destination + destinationCapacity:
      vùng ghi của CALLER, có thể NULL/0 để hỏi required
  requiredBytes:
      pointer tới uint32_t hợp lệ, bắt buộc

Output protocol:
  requiredBytes = sourceLength × 2, KHÔNG gồm NUL
  nếu capacity thiếu: UB_BUFFER_TOO_SMALL, KHÔNG ghi destination
  nếu đủ: UB_OK, ghi đúng requiredBytes, không tự thêm terminator
  nếu input invalid/overflow: lỗi, không ghi destination

Ownership:
  tất cả pointer do C# cung cấp chỉ là BORROWED
  native không giữ pointer, không gọi free/delete
  thời hạn: CHỈ trong một lần gọi đồng bộ
  source và destination không được trỏ đến vùng nhớ chồng lấn
```

Chú ý: khi `sourceLength = 0`, output cần 0 bytes, `source = NULL` và `destination = NULL` có thể hợp lệ; hàm trả `UB_OK` nếu `requiredBytes` hợp lệ. Đây là một quyết định cố ý; đừng để mỗi nền tảng tự nghĩ NULL có nghĩa lỗi dù length bằng 0.

### 3.2. Native source `UnityBufferLab.cpp`

Đặt trong dự án C++ native của plugin (không phải một script C# trong Unity). Tùy toolchain, biên dịch file này thành binary x64/ARM64 phù hợp.

```cpp
#include <cstdint>
#include <limits>
#include <cstdlib>
#include <cstring>

#if defined(_WIN32)
    #define UB_EXPORT extern "C" __declspec(dllexport)
#else
    #define UB_EXPORT extern "C" __attribute__((visibility("default")))
#endif

static constexpr int32_t UB_OK = 0;
static constexpr int32_t UB_BUFFER_TOO_SMALL = 1;
static constexpr int32_t UB_INVALID_ARGUMENT = -1;
static constexpr int32_t UB_SIZE_OVERFLOW = -3;
static constexpr int32_t UB_OUT_OF_MEMORY = -4;

UB_EXPORT int32_t UB_HexEncode(
    const uint8_t* source,
    uint32_t sourceLength,
    uint8_t* destination,
    uint32_t destinationCapacity,
    uint32_t* requiredBytes) noexcept
{
    // requiredBytes là output bắt buộc. Chưa được dereference
    // source/destination trước khi kiểm pointer và length.
    if (requiredBytes == nullptr)
        return UB_INVALID_ARGUMENT;

    *requiredBytes = 0;

    if (sourceLength > 0 && source == nullptr)
        return UB_INVALID_ARGUMENT;

    // 2 * sourceLength phải nằm trong uint32_t.
    const uint32_t maxSafeInput =
        std::numeric_limits<uint32_t>::max() / 2u;

    if (sourceLength > maxSafeInput)
        return UB_SIZE_OVERFLOW;

    const uint32_t needed = sourceLength * 2u;
    *requiredBytes = needed;

    // Query call: destination=nullptr, capacity=0 được phép.
    // Không ghi nửa kết quả khi thiếu capacity.
    if (destinationCapacity < needed)
        return UB_BUFFER_TOO_SMALL;

    if (needed > 0 && destination == nullptr)
        return UB_INVALID_ARGUMENT;

    if (needed == 0)
        return UB_OK;

    // Hợp đồng yêu cầu source và destination KHÔNG overlap.
    static const uint8_t hexDigits[] = "0123456789ABCDEF";

    for (uint32_t i = 0; i < sourceLength; ++i)
    {
        const uint8_t value = source[i];

        destination[i * 2u] =
            hexDigits[(value >> 4u) & 0x0Fu];

        destination[i * 2u + 1u] =
            hexDigits[value & 0x0Fu];
    }

    return UB_OK;
}
```

**Điểm cần đọc kỹ:**

- `std::numeric_limits<uint32_t>::max()/2` chặn overflow **trước khi nhân 2**. Một phép tính tràn có thể tạo `needed` nhỏ, sau đó code tin capacity đủ và ghi vượt đích.
- `*requiredBytes` luôn được khởi tạo thành 0 sau khi kiểm pointer; nếu đầu vào hợp lệ và không overflow, trả **số byte cần**, kể cả khi output quá nhỏ.
- `destinationCapacity < needed` được kiểm **trước vòng ghi**: output vẫn nguyên nếu thiếu chỗ. Điều này giúp C# không cần phục hồi trạng thái nửa chừng.
- `sourceLength` và `destinationCapacity` đếm **byte**, không đếm số phần tử của một struct chưa xác định layout hay số ký tự Unicode.
- `hexDigits` là mảng ký tự có một NUL ở cuối do literal C; native chỉ **đọc 16 ký tự hex**, không copy dấu NUL vào destination.
- Nếu hai vùng `source`/`destination` overlap, code sẽ có nguy cơ ghi đè byte chưa đọc; hợp đồng **cấm overlap**. Không tự áp `memmove` vì phép chuyển đổi tăng độ dài và semantics khác copy.
- Compiler không có cách tự biết “source thực sự trỏ tới 3 bytes” chỉ từ một con trỏ. Caller phải truyền đúng length và vùng nhớ tồn tại đủ lâu.
- `noexcept` bảo đảm C++ không chủ ý ném exception xuyên qua ABI; các thao tác trong hàm này chỉ dùng logic stack và vòng lặp, không cấp phát.

### 3.3. Ví dụ dữ liệu và capacity

| Input bytes | Input length | Required output | Capacity | Kết quả |
| --- | ---: | ---: | ---: | --- |
| `00 8F FF` | 3 | 6 | 0, dest NULL | `BUFFER_TOO_SMALL`, required = 6 |
| `00 8F FF` | 3 | 6 | 5 | `BUFFER_TOO_SMALL`, **không ghi** |
| `00 8F FF` | 3 | 6 | 6 | `OK`, bytes ASCII `30 30 38 46 46 46` |
| `00 8F FF` | 3 | 6 | 20 | `OK`, **chỉ** 6 bytes có nghĩa |
| Empty | 0 | 0 | 0, dest NULL | `OK`, required = 0 |
| `source=nullptr` | 3 | Không xác định | Bất kỳ | `INVALID_ARGUMENT` |
| Input length > `UINT32_MAX/2` | Lớn | Không thể biểu diễn | Bất kỳ | `SIZE_OVERFLOW` |

Để chuyển 6 bytes ASCII của output thành hiển thị C# có thể dùng `Encoding.ASCII.GetString(result)`. **Không** dùng `Marshal.PtrToStringAnsi` vì đầu ra của API này **không có terminator** và không cấp phát như chuỗi C.

## 4. C# gọi P/Invoke với pinning có điểm bắt đầu/kết thúc

Để dễ nhìn lifetime, mẫu C# dùng `IntPtr` và `GCHandleType.Pinned` một cách tường minh. Trong một P/Invoke sync cho mảng blittable, marshaler có thể xử lý pin/copy theo signature và runtime; tuy nhiên **không dựa vào cách marshaler triển khai để trao quyền sở hữu pointer**. Ví dụ này cố định semantics cho hai lần gọi và tránh copy ngầm ngoài ý muốn.

### 4.1. `NativeBufferInterop.cs`

```csharp
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class NativeBufferInterop
{
#if UNITY_IOS && !UNITY_EDITOR
    private const string LibraryName = "__Internal";
#else
    private const string LibraryName = "UnityBufferLab";
#endif

    private const int Ok = 0;
    private const int BufferTooSmall = 1;

    // Giới hạn CHÍNH SÁCH của game, không phải Unity mặc định.
    // 8 MiB kết quả: demo tránh cấp phát quá lớn khi native lỗi.
    private const uint MaxResultBytes = 8u * 1024u * 1024u;

    [DllImport(
        LibraryName,
        EntryPoint = "UB_HexEncode",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int HexEncode(
        IntPtr source,
        uint sourceLength,
        IntPtr destination,
        uint destinationCapacity,
        out uint requiredBytes);

    public static byte[] EncodeHex(byte[] input)
    {
        if (input == null)
            throw new ArgumentNullException(nameof(input));

        GCHandle pinnedInput = default(GCHandle);
        GCHandle pinnedOutput = default(GCHandle);

        try
        {
            IntPtr source = IntPtr.Zero;

            if (input.Length > 0)
            {
                pinnedInput = GCHandle.Alloc(
                    input, GCHandleType.Pinned);

                source = pinnedInput.AddrOfPinnedObject();
            }

            uint inputBytes = checked((uint)input.Length);

            // PASS 1: hỏi chính xác capacity.
            int queryResult = HexEncode(
                source, inputBytes,
                IntPtr.Zero, 0u,
                out uint required);

            if (queryResult != Ok &&
                queryResult != BufferTooSmall)
            {
                throw new InvalidOperationException(
                    "Native size query failed: " + queryResult);
            }

            if (required > MaxResultBytes)
                throw new InvalidOperationException(
                    "Native output exceeds game size policy.");

            if (required == 0)
            {
                if (queryResult != Ok)
                    throw new InvalidOperationException(
                        "Invalid zero-length result.");

                return Array.Empty<byte>();
            }

            if (queryResult != BufferTooSmall)
                throw new InvalidOperationException(
                    "Inconsistent native query protocol.");

            // PASS 2: cấp đủ bytes rồi pin chỉ trong call.
            byte[] output = new byte[checked((int)required)];

            pinnedOutput = GCHandle.Alloc(
                output, GCHandleType.Pinned);

            IntPtr destination =
                pinnedOutput.AddrOfPinnedObject();

            int writeResult = HexEncode(
                source, inputBytes,
                destination, required,
                out uint writtenOrRequired);

            if (writeResult != Ok ||
                writtenOrRequired != required)
            {
                throw new InvalidOperationException(
                    "Native write failed or size changed.");
            }

            // C# vẫn sở hữu mảng; native không free.
            return output;
        }
        finally
        {
            if (pinnedOutput.IsAllocated)
                pinnedOutput.Free();

            if (pinnedInput.IsAllocated)
                pinnedInput.Free();
        }
    }

    public static string EncodeHexText(byte[] bytes)
    {
        // Dữ liệu kết quả được ĐỊNH NGHĨA là ASCII hex.
        return Encoding.ASCII.GetString(EncodeHex(bytes));
    }
}
```

**Vì sao `finally` quan trọng?** Lần query có thể trả lỗi, plugin có thể báo output lớn bất thường, hoặc lệnh `Marshal`/managed allocation có thể ném exception. Nếu đã pin một mảng nhưng code không vào `finally`, GC handle bị giữ lại và có thể cản trở GC compacting trong thời gian dài.

**Chốt thời hạn:** `pinnedInput` và `pinnedOutput` chỉ tồn tại trong phương thức `EncodeHex`; native **phải hoàn thành việc đọc/ghi trước khi return**. Sau `Free()`, con trỏ không được dùng nữa, kể cả nếu mảng managed vẫn còn tồn tại. `GCHandle.Free` **chỉ bỏ pin/giải phóng GC handle**, không phải `free` vùng nhớ của mảng; mảng được GC quản lý.

**Nếu kết quả thay đổi kích thước trong hai lần gọi:** với `UB_HexEncode`, input bị pin và không bị thay trong hàm nên length deterministic. Với một API đọc file mạng hoặc queue biến động, lần hỏi và lần copy có thể cho kích thước khác nhau. Phải thiết kế **snapshot handle/version**, hoặc cho phép `BUFFER_TOO_SMALL` và retry có giới hạn; không lặp vô hạn, không bỏ qua actual byte count và tuyệt đối không ghi vượt capacity.

### 4.2. Dùng trong MonoBehaviour Unity

Ví dụ một nút debug không đặt P/Invoke mỗi frame:

```csharp
using System;
using UnityEngine;

public sealed class NativeBufferLabButton : MonoBehaviour
{
    public void OnClickTestHex()
    {
        byte[] data = { 0x00, 0x8F, 0xFF };

        try
        {
            string result =
                NativeBufferInterop.EncodeHexText(data);

            Debug.Log("[BufferLab] Hex=" + result);
            // Kỳ vọng: 008FFF
        }
        catch (DllNotFoundException error)
        {
            Debug.LogError(
                "Missing native plugin for this target: " +
                error.Message);
        }
        catch (EntryPointNotFoundException error)
        {
            Debug.LogError(
                "Native symbol/ABI mismatch: " +
                error.Message);
        }
        catch (Exception error)
        {
            Debug.LogError(
                "Native buffer contract failed: " +
                error.GetType().Name);
        }
    }
}
```

Chỉ nối nút `OnClick` tới method này trong scene thử. Với đường chạy realtime như audio processing hoặc cập nhật ảnh mỗi frame, phải đánh giá chi phí pin/copy/P/Invoke và thiết kế buffer pooling/lifetime riêng; **không lấy demo string output làm pipeline audio/video production**.

## 5. Thiết kế 2: plugin C++ cấp kết quả và cung cấp hàm giải phóng

Một số API native cần sinh dữ liệu mà caller **không biết kích thước trước** hoặc phải tồn tại sau khi native return. Nếu C++ cấp bằng `malloc`, C# có thể nhận pointer + byte length, sao chép vào mảng managed rồi **gọi hàm giải phóng của chính plugin**.

### 5.1. Hợp đồng `UB_CreateGreeting / UB_ReleaseBuffer`

```text
UB_CreateGreeting(uint8_t** data, uint32_t* dataLength)
  - data, dataLength: pointers tới output fields, không được NULL
  - SUCCESS: *data trỏ tới block của plugin, *dataLength là
             số byte nhị phân hợp lệ (không kèm NUL)
  - ERROR:   *data = NULL, *dataLength = 0
  - Caller được ĐỌC data[0..dataLength-1] cho tới Release
  - Caller KHÔNG được ghi hoặc resize; chỉ dùng đúng length
  - Caller PHẢI gọi UB_ReleaseBuffer(*data) đúng một lần
  - Không được giải phóng bằng Marshal.FreeHGlobal

UB_ReleaseBuffer(void* data)
  - Chỉ nhận pointer do API cấp và CHƯA release
  - NULL có thể bỏ qua; không nhận pointer vào giữa allocation
  - Sau release: pointer hết hiệu lực, kể cả biến IntPtr còn số cũ
```

Ở đây copy sang `byte[]` là lựa chọn có chủ đích để **không giữ unmanaged pointer trong UI gameplay**. Nếu cần tránh copy cho khối dữ liệu lớn, phải thiết kế owner handle/lifetime và đồng bộ nhiều thread chặt chẽ hơn.

### 5.2. Bổ sung mã C++ cùng plugin

Dùng cùng macro `UB_EXPORT` và định nghĩa mã trạng thái từ mục 3 trong file biên dịch:

```cpp
UB_EXPORT int32_t UB_CreateGreeting(
    uint8_t** output,
    uint32_t* outputLength) noexcept
{
    if (output == nullptr || outputLength == nullptr)
        return UB_INVALID_ARGUMENT;

    *output = nullptr;
    *outputLength = 0;

    // Bytes ASCII; API không tự trả C string.
    static const uint8_t message[] = {
        'H', 'e', 'l', 'l', 'o',
        ' ', 'U', 'n', 'i', 't', 'y'
    };

    static constexpr uint32_t length =
        static_cast<uint32_t>(sizeof(message));

    void* memory = std::malloc(length);
    if (memory == nullptr)
        return UB_OUT_OF_MEMORY;

    std::memcpy(memory, message, length);

    *output = static_cast<uint8_t*>(memory);
    *outputLength = length;
    return UB_OK;
}

UB_EXPORT void UB_ReleaseBuffer(void* pointer) noexcept
{
    // Phải được gọi với pointer từ UB_CreateGreeting.
    // NULL hợp lệ theo free().
    std::free(pointer);
}
```

**Vì sao export một hàm `UB_ReleaseBuffer` thay vì bảo C# gọi `free` của runtime?** Plugin có thể được biên dịch với runtime CRT, allocator, cấu hình debug/release hoặc module khác. Chỉ phía đã cấp bộ nhớ có đủ hợp đồng để giải phóng đúng, đặc biệt trên Windows khi **runtime/heap khác nhau** có thể làm `free` sai heap. API Release giúp trừu tượng hóa allocator và cho phép đổi cơ chế cấp phát nội bộ mà không phải đổi C#.

### 5.3. Wrapper C# sở hữu nhiệm vụ gọi Release

```csharp
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class NativeOwnedBufferApi
{
#if UNITY_IOS && !UNITY_EDITOR
    private const string LibraryName = "__Internal";
#else
    private const string LibraryName = "UnityBufferLab";
#endif

    private const uint MaxResultBytes = 8u * 1024u * 1024u;

    [DllImport(
        LibraryName,
        EntryPoint = "UB_CreateGreeting",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern int CreateGreeting(
        out IntPtr data,
        out uint dataLength);

    [DllImport(
        LibraryName,
        EntryPoint = "UB_ReleaseBuffer",
        CallingConvention = CallingConvention.Cdecl,
        ExactSpelling = true)]
    private static extern void ReleaseBuffer(
        IntPtr data);

    public static byte[] ReadGreeting()
    {
        IntPtr nativeData = IntPtr.Zero;

        int result = CreateGreeting(
            out nativeData, out uint length);

        try
        {
            if (result != 0)
                throw new InvalidOperationException(
                    "Native allocation failed: " + result);

            if (length > MaxResultBytes)
                throw new InvalidOperationException(
                    "Native result exceeds buffer policy.");

            if (length > 0 && nativeData == IntPtr.Zero)
                throw new InvalidOperationException(
                    "Native returned NULL with nonzero length.");

            byte[] managedCopy =
                new byte[checked((int)length)];

            if (length > 0)
            {
                Marshal.Copy(
                    nativeData, managedCopy, 0,
                    managedCopy.Length);
            }

            return managedCopy;
        }
        finally
        {
            // Release thực hiện bởi đúng module allocator.
            // Gọi dù copy/validation ném exception, miễn pointer
            // đã được UB_CreateGreeting trả theo hợp đồng.
            if (nativeData != IntPtr.Zero)
                ReleaseBuffer(nativeData);
        }
    }

    public static string ReadGreetingText()
    {
        // API định nghĩa message là ASCII, không có terminator.
        return Encoding.ASCII.GetString(ReadGreeting());
    }
}
```

**Lưu ý giao thức lỗi:** `CreateGreeting` trong bài **luôn khởi tạo output pointer = NULL nếu lỗi** (khi output fields hợp lệ), và vì thế wrapper có thể dùng `finally` để giải phóng pointer không rỗng ngay cả nếu validation thất bại. Với một thư viện bên thứ ba không bảo đảm output parameters trên error, phải bám đúng API docs hoặc bọc thêm một lớp C++ an toàn trước khi tin pointer đó.

**Sau Release:** `nativeData` vẫn chứa một địa chỉ số học, nhưng mọi truy cập là *use-after-free*. Không lưu địa chỉ vào `MonoBehaviour` để render lại frame sau. Nếu UI cần text lâu dài, giữ **managed copy hoặc string đã decode**, không giữ pointer đã release.

### 5.4. Nếu native cần buffer tồn tại nhiều frame

Khi C++ trả một **resource handle** chứ không phải mảng bytes:

```text
UB_CreateDecoder(...) -> opaqueHandle
UB_Decode(handle, ...)
UB_DestroyDecoder(handle)

Owner ở C#: một wrapper IDisposable/SafeHandle có đường Release
Ranh giới đồng bộ:
    không Destroy khi native worker đang Decode/Callback
    không dùng handle sau Dispose
    sau Destroy không nhận callbacks cũ
```

Không coi `Destroy(gameObject)` là giải phóng native handle, vì Unity chỉ hủy component/GameObject. Implement `IDisposable`, xử lý `OnDestroy`/scene unload có kiểm soát và đảm bảo không còn công việc native dùng handle. `SafeHandle` có thể hỗ trợ việc release cho API phù hợp nhưng phải kiểm IL2CPP/AOT, chuỗi shutdown và thư viện còn loaded; không dựa duy nhất vào GC finalizer để hoàn thành một hoạt động GPU/audio hay giải phóng tài nguyên cần main thread.

## 6. UTF-8, NUL terminator, ảnh và struct: tất cả là bytes nhưng không giống nhau

### 6.1. UTF-8 byte length khác `string.Length`

Trong C#, `string` là chuỗi UTF-16. Ví dụ:

```csharp
using System;
using System.Text;

string value = "cà phê";

int utf16CodeUnits = value.Length;      // 6
byte[] utf8 = Encoding.UTF8.GetBytes(value);
int utf8Bytes = utf8.Length;            // 8
```

Nếu native nhận `const uint8_t* source, uint32_t sourceLength` và hiểu là UTF-8, phải truyền **8**, không phải **6**. Một chữ Unicode có thể chiếm nhiều byte UTF-8; emoji có thể chiếm nhiều UTF-16 code units. Nếu output là UTF-8 nhị phân có độ dài tường minh, dùng `Encoding.UTF8.GetString(bytes)` trên đúng số byte được trả.

### 6.2. Khi nào phải tính thêm một byte NUL?

Có hai hợp đồng khác nhau:

| Hợp đồng | Input/Output | Capacity cần |
| --- | --- | --- |
| **Length-delimited bytes** | Mảng bytes + `length`, không dựa vào NUL | Chính xác `payloadByteCount` |
| **NUL-terminated UTF-8 C string** | Các bytes UTF-8 và byte `0` kết thúc | Ít nhất `payloadByteCount + 1` |

Với `"cà phê"`, payload UTF-8 dài **8 bytes**. Một C string chuẩn cần **9 bytes** gồm byte NUL. Nếu output native ghi 9 bytes vào buffer capacity 8, đó là **ghi tràn đúng 1 byte**, thường đủ làm lỗi heap khó tái hiện.

**Không dùng `strlen` trên dữ liệu nhị phân** có thể chứa 0; và không gọi `strlen` nếu buffer không đảm bảo NUL nằm **trong phạm vi cấp phát**. Với một API có output text, hợp đồng nên ghi rõ `requiredBytes` **bao gồm hay không bao gồm NUL**, và `writtenBytes` của nội dung có tính terminator không. Không trộn hai cách trong cùng một phương thức.

### 6.3. Dữ liệu hình ảnh có row pitch

Giả sử texture RGBA8 không nén:

- Pixel có **4 bytes**.
- Width = 640, height = 360 → raw pixel bytes = `640 × 360 × 4 = 921.600 bytes` (khoảng **0,879 MiB**).
- Nếu mỗi row có padding theo alignment/graphics API, memory cần đọc có thể là `rowPitch × height` **lớn hơn** `width × height × bytesPerPixel`.
- Nếu nguồn là block-compressed texture, `RGBA8` không còn mô tả layout; cần format, blocks, pitch và cách giải mã đúng.

Một API như `UB_ProcessFrame(uint8_t* rgba, uint32_t width, uint32_t height, uint32_t rowPitch, uint32_t capacityBytes)` cần kiểm:

```text
bytesPerPixel = 4 (chỉ khi RGBA8)
minimumRowBytes = width * 4, kiểm overflow
rowPitch >= minimumRowBytes
requiredStorage = rowPitch * height, kiểm overflow
capacityBytes >= requiredStorage
buffer tồn tại tới khi hàm trả về
```

**Không lưu pointer lấy từ Unity Texture2D/NativeArray rồi sử dụng sau khi texture bị Destroy/reimport hoặc mảng bị Dispose.** Nếu dùng dữ liệu GPU readback bất đồng bộ, chỉ gọi plugin sau khi readback thành công và xác nhận layout; không giả định GPU texture memory là mảng CPU byte liên tục.

### 6.4. Struct layout và bool

Nếu thay `byte*` bằng struct, phải chốt packing/alignment rõ. Ví dụ C++:

```cpp
struct BufferDescription
{
    uint32_t version;
    uint32_t elementSize;
    uint64_t totalBytes;
};
```

Phía C# có thể định nghĩa:

```csharp
using System;
using System.Runtime.InteropServices;

[StructLayout(LayoutKind.Sequential)]
public struct BufferDescription
{
    public uint Version;
    public uint ElementSize;
    public ulong TotalBytes;
}
```

Ở layout này, các field có kích thước cố định và sắp theo thứ tự rõ, nhưng **vẫn cần xác minh** `sizeof(BufferDescription)` native, `Marshal.SizeOf<BufferDescription>()` managed và alignment trên compiler/ABI mục tiêu. Không đặt tùy ý `#pragma pack(1)` ở một phía rồi quên phía kia. Với bool, C++ `bool` thường có layout khác cách P/Invoke mặc định marshals `bool`; dùng `uint8_t` hoặc `int32_t` làm cờ giao thức nếu muốn đơn giản và ổn định.

**Tránh truyền trực tiếp `std::string`/`std::vector`/`UnityEngine.Object` qua C ABI**: các kiểu này có metadata, allocator, object model và vòng đời không đồng nhất. Truyền bytes, struct blittable có ABI rõ hoặc opaque handle qua hàm export tương ứng.

## 7. Lifetime: GC, pinning, native threads và callback

### 7.1. Tại sao pinning chỉ là giải pháp cho một khoảng thời gian?

GC có thể **di chuyển managed objects** trong heap (tùy runtime/cấu hình). Khi C# cần đưa địa chỉ của `byte[]` cho native, pinning giữ địa chỉ ổn định trong một khoảng. Nhưng pinning:

- **Không** tăng capacity hay chứng minh native không ghi vượt length.
- **Không** đổi mảng managed thành một allocation của `malloc`.
- **Không** cho native quyền `free` vùng nhớ managed.
- **Không** hợp lệ sau khi `GCHandle.Free` được gọi.
- Có chi phí GC/fragmentation nếu giữ quá lâu, đặc biệt nếu pin nhiều mảng trong gameplay lâu dài.

Với một call **đồng bộ**, pin trong `try`, gọi native và `Free` trong `finally` như mục 4 là đơn giản. Nếu plugin trả ngay rồi làm việc trên thread nền, giữ pointer managed đến khi callback đến là một **hợp đồng hoàn toàn khác**, không nên copy mẫu sync rồi “cho nó chạy async”.

### 7.2. Một lỗi bất đồng bộ kinh điển

```text
Unity main thread:
  byte[] source = ...
  GCHandle.Pin(source)
  NativeStartWork(pointer, length)  ─────────┐
  GCHandle.Free()                            │
  scene unload / GC có thể dịch chuyển array │
                                              ▼
Native worker thread (sau 50 ms):
  đọc pointer cũ  --> use-after-unpin / dữ liệu sai / crash
```

**Giải pháp kiến trúc:**

1. **Copy vào vùng native do plugin sở hữu trước khi API `StartWork` trả về**; native worker dùng bản copy và giải phóng khi job kết thúc.
2. Hoặc thiết kế **persistent native buffer/opaque handle**, có `CreateBuffer / Submit / ReleaseBuffer` và cơ chế reference counting/job completion rõ.
3. Hoặc nếu cần pin managed kéo dài, phải có đối tượng quản lý `GCHandle` tồn tại và đồng bộ tới đúng completion, thêm cancellation/shutdown; thường phức tạp, dễ kéo theo GC pressure hơn hai lựa chọn đầu.

Bất kể chọn gì, không được giải phóng native handle trong `OnDestroy` trong lúc worker còn ghi, và không được gọi UnityEngine API từ callback thread nền nếu API ấy yêu cầu main thread.

### 7.3. Callback C++ → C# và IL2CPP

Khi plugin nhận callback function pointer:

- Delegate được đăng ký phải **được giữ alive** cho tới khi native chắc chắn không còn callback. Không tạo delegate lambda tạm trong một local method rồi thả cho GC.
- Với **IL2CPP/AOT**, callback thường cần static method và annotation `MonoPInvokeCallback` theo quy trình/bản Unity hỗ trợ; kiểm hướng dẫn của backend và target.
- Cần phân biệt callback gọi trên **native worker thread** với Unity main thread. Không trực tiếp đổi `Transform`, `TMP_Text` hoặc scene từ worker callback; enqueue kết quả về main thread.
- `Unregister` phải **đồng bộ** để không còn callback đang chạy trước khi giải phóng dữ liệu/hủy scene. Chỉ đặt một bool `disposed` rồi free memory ngay có thể race.
- Một callback được truyền `pointer + length` có thể chỉ sống **trong callback**; nếu cần dùng sau, C# phải copy bytes trong thời gian pointer còn hiệu lực hoặc giữ handle theo contract.

**GCHandle/IntPtr không phải mutex.** Dù pointer vẫn hợp lệ, hai thread cùng ghi vào một buffer có thể gây data race. API phải định nghĩa quyền đọc/ghi, khả năng gọi song song, lock/revision và thứ tự giải phóng.

## 8. Đóng gói native plugin cho Unity và lỗi chỉ thấy trên Player

### 8.1. Platform và tên thư viện

| Đích | Dạng binary thường gặp | P/Invoke trong ví dụ | Rủi ro |
| --- | --- | --- | --- |
| Windows Editor/Player | Native DLL theo x64/x86 phù hợp | `DllImport("UnityBufferLab")` | DLL sai kiến trúc, phụ thuộc CRT thiếu, symbol không export |
| macOS Editor/Player | Native bundle/dylib theo architecture được hỗ trợ | `DllImport("UnityBufferLab")` khi import đúng | x64/arm64 mismatch, signing/notarization hoặc load path |
| Linux Player | `libUnityBufferLab.so` | `DllImport("UnityBufferLab")` | Missing shared dependencies, sai glibc/ABI |
| Android | `libUnityBufferLab.so` theo ABI như `arm64-v8a` | `DllImport("UnityBufferLab")` | Chưa gói ABI được chọn, Android linker không load |
| iOS Player | Static native code được link trong Xcode app | `DllImport("__Internal")` | Function không link/export, LTO/stripping, simulator/device architecture |
| WebGL | Cơ chế native/plugin tương ứng WebAssembly hoặc JS interop | **Không mặc định dùng DLL/SO** của ví dụ | Export/link cần cấu hình riêng; browser sandbox không dùng plugin desktop |

**Không copy một DLL Windows vào `Assets/Plugins` rồi kỳ vọng chạy trên Android.** Mỗi target cần binary/native compilation theo target ABI, dependency và import settings. Trong **Plugin Inspector**, xác nhận CPU/platform compatibility, điều kiện Editor/Player, đường đóng gói vào build và plugin có thật trong artifact cuối.

Trên iOS, mapping `__Internal` là cách thường dùng để gọi native code liên kết trực tiếp; có khác biệt khi chạy trong Editor hoặc target platform. **Kiểm cả Editor host**: một Unity Editor trên macOS không gọi được DLL Windows; nếu không có native plugin cho host, phải có đường mock/test logic hoặc cách chạy dành riêng cho platform được hỗ trợ.

### 8.2. Khi API không hoạt động

| Lỗi/triệu chứng | Nghi vấn | Bằng chứng cần tìm |
| --- | --- | --- |
| `DllNotFoundException` | Binary không được import, sai architecture hoặc phụ thuộc hệ thống thiếu | Plugin Inspector, Player log, native loader diagnostics |
| `EntryPointNotFoundException` | Symbol name bị mangle/strip hoặc export signature sai | Danh sách exported symbols, `extern "C"`, build map |
| Crash ngay khi gọi | ABI/calling convention sai, pointer null, capacity sai | Native stack trace + địa chỉ call, canary tests |
| Crash sau vài scene | Use-after-free/unpin, double-free, callback late | Native allocations, handle lifecycle, ASan build |
| Native trả quá nhiều bytes | Sai đơn vị hoặc overflow/length chưa validate | So byte counts, record fields và giới hạn |
| Ký tự Unicode bị cắt | Truyền `string.Length` thay vì UTF-8 bytes | Hex bytes/UTF-8 roundtrip test |
| Chạy Editor, hỏng Android ARM64 | Native ABI, alignment, plugin import, IL2CPP marshal | Player log, symbols, device debugging |
| CPU/frame time tăng | Copy và pin buffer trong Update, quá nhiều crossing | Unity Profiler, native profiler, allocations |
| Lỗi khi app về nền | Native worker chưa dừng, release khi job đang chạy | Pause/resume lifecycle, thread/handle log |
| Kết quả rác ở đuôi buffer | Đọc theo capacity, không theo actual length | Bổ sung writtenBytes và giới hạn Marshal.Copy |

### 8.3. Bằng chứng build và debug an toàn

- Ghi **Unity version**, scripting backend (`Mono` hay `IL2CPP`), target architecture, graphics/OS khi liên quan, native compiler/toolchain version và plugin binary revision.
- Lưu **symbols** và native crash trace trong hệ thống debug có quyền phù hợp; release nên strip những symbol không cần phân phối nhưng có symbol files nội bộ để giải mã crash.
- Nếu có C++ AddressSanitizer/UndefinedBehaviorSanitizer trên build test tương thích, dùng chúng để tìm out-of-bounds, use-after-free và integer overflow; công cụ này có thể **không có mặt hoặc không được hỗ trợ** trong mọi Unity Player/target.
- Với CI, chạy ít nhất native unit tests ở host thích hợp và **Player smoke test đúng ABI**; không coi NUnit Edit Mode trên một Editor x64 là chứng minh plugin Android ARM64 an toàn.
- **Không log raw dữ liệu bí mật** từ input plugin (access token, profile, content bản quyền) chỉ để debug; ưu tiên lengths, hash/checksum hợp lệ và status codes.

## 9. Chọn contract theo nhu cầu gameplay

Không có một ownership pattern tối ưu cho mọi API.

| Tình huống | Pattern phù hợp | Lý do |
| --- | --- | --- |
| Encode/parse dữ liệu ngắn một lần | Caller-owned input/output | Tránh malloc/free ở native, ownership đơn giản |
| Read một native buffer tạo sẵn không biết size | Query required rồi caller cấp, nếu data snapshot ổn định | Dễ thống kê size/copy và để GC quản lý |
| Plugin tạo payload động cần trả về | Callee-owned + paired Release | C++ tự cấp và thông báo length; C# copy rồi release |
| Stream decoder/audio state dùng nhiều frame | Opaque handle + Destroy khi job hoàn tất | Không tạo/destroy state mỗi frame; lifetime rõ |
| Native callback có data sống rất ngắn | Pointer borrowed + copy trong callback | Không dùng pointer sau khi callback kết thúc |
| Job bất đồng bộ xử lý nhiều MB | Native-owned persistent buffer hoặc copy vào queue | Tránh giữ pinned managed array tùy tiện |
| Texture Readback từ GPU | API Unity readback + pitch/format validation, buffer đúng lifetime | GPU không nhất thiết expose mảng CPU trực tiếp |
| Dữ liệu cần ở C# lâu dài, plugin trả malloc pointer | `Marshal.Copy` + native Release | Managed giữ byte[], native không leak |

### 9.1. Tradeoff giữa copy và zero-copy

**Copy** 1 MiB từ native sang managed có chi phí memory bandwidth và allocation; nhưng nó tạo **ranh giới ownership rõ**. **Zero-copy** hấp dẫn cho streaming, nhưng phải trả giá bằng:
- buffer lifetime/owner xuyên nhiều frame;
- synchronization giữa thread và GPU/audio callbacks;
- alignment, native allocator, handle validity;
- shutdown/unload/reconnect/cancellation;
- backpressure nếu producer tạo nhanh hơn consumer.

Đừng chọn zero-copy chỉ vì nghe “tối ưu”: trước hết đo **CPU time, GC allocations, memory peak, p95 frame time** ở đúng thiết bị. Nếu một copy vài KB xảy ra khi người chơi nhấn nút tải save, đơn giản và an toàn có thể đáng hơn phức tạp đồng bộ.

## 10. Bài kiểm thử trước khi tích hợp vào scene thật

### 10.1. Test C# NUnit cho ABI một cách có điều kiện

File `NativeBufferInteropTests.cs` nên đặt trong test assembly có tham chiếu tới runtime assembly; chỉ chạy nơi native library thích hợp **đã có thể load**. Không chạy test này trong Editor không có plugin rồi kết luận native logic sai chỉ vì `DllNotFoundException`.

```csharp
using System;
using System.Text;
using NUnit.Framework;

public sealed class NativeBufferInteropTests
{
    [Test]
    public void BinaryWithZero_ProducesSixHexBytes()
    {
        byte[] input = { 0x00, 0x8F, 0xFF };

        byte[] output = NativeBufferInterop.EncodeHex(input);

        CollectionAssert.AreEqual(
            Encoding.ASCII.GetBytes("008FFF"), output);

        Assert.AreEqual(6, output.Length);
    }

    [Test]
    public void EmptyInput_ReturnsEmptyOutput()
    {
        CollectionAssert.IsEmpty(
            NativeBufferInterop.EncodeHex(Array.Empty<byte>()));
    }

    [Test]
    public void Utf8Input_UsesByteLengthNotStringLength()
    {
        string value = "cà phê";
        byte[] utf8 = Encoding.UTF8.GetBytes(value);

        Assert.AreEqual(6, value.Length);
        Assert.AreEqual(8, utf8.Length);

        Assert.AreEqual(
            16, NativeBufferInterop.EncodeHex(utf8).Length);
    }

    [Test]
    public void NativeAllocatedBuffer_IsCopiedAndReleased()
    {
        byte[] copy = NativeOwnedBufferApi.ReadGreeting();

        Assert.AreEqual("Hello Unity",
            Encoding.ASCII.GetString(copy));
    }
}
```

**Test này kiểm đường gọi native thực**, nhưng chưa test race đa thread, allocation failure hay ABI trên mọi platform. Native unit tests riêng nên gọi trực tiếp `UB_HexEncode` với các capacity cụ thể 0/5/6/20 và canary bytes sau đích để chứng minh không bị ghi quá `destinationCapacity`.

### 10.2. Những ca unit/integration tối thiểu

| ID | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **B1** | Input `[00,8F,FF]`, output capacity 0 | Cần 6 bytes, không ghi, `BUFFER_TOO_SMALL` |
| **B2** | Input 3 bytes, output capacity 5 | Cần 6, giữ nguyên buffer 5 bytes |
| **B3** | Input 3 bytes, output capacity 6 | `OK`, đúng 6 ASCII bytes |
| **B4** | Input 0, NULL và capacity 0 | `OK`, required = 0, không dereference |
| **B5** | Input pointer NULL nhưng length > 0 | `INVALID_ARGUMENT`, không crash |
| **B6** | `sourceLength > UINT32_MAX/2` | `SIZE_OVERFLOW`, không nhân tràn |
| **B7** | C++ cấp greeting; C# copy rồi release một lần | Không leak/double-free, bytes đúng |
| **B8** | Client gọi Release hai lần | **Bị cấm bởi contract**; kiểm owner wrapper chặn, không cố ý double-free vào production |
| **B9** | API trả error và pointer NULL | C# không dereference/free con trỏ rác |
| **B10** | UTF-8 `"cà phê"` | Dài 8 bytes, hex dài 16 bytes, Unicode roundtrip đúng |
| **B11** | Plugin giữ pointer sau call sync (fault injection test) | Phát hiện/lược bỏ đường sai; sửa bằng native copy/owned handle |
| **B12** | Reload scene khi native job còn chạy | Chờ/cancel đúng hợp đồng, không use-after-free |
| **B13** | Native callback từ worker thread | Dispatch về main thread, không dùng Unity API trực tiếp |
| **B14** | Android ARM64, Windows x64, iOS device nếu hỗ trợ | Không lỗi import, đúng symbol/ABI và output |
| **B15** | Batch 10.000 lần gọi trên Player test | Native heap ổn, GC handles không bị giữ, thời gian phù hợp ngân sách |
| **B16** | Nhiều thread gọi song song vào API shared state | Chỉ chạy khi library khai báo thread-safe; không race |

**B8 là negative design rule:** không gọi `UB_ReleaseBuffer` lần hai với cùng pointer để “xem nó có chịu được không”, vì hành vi có thể là undefined behavior và crash. Hãy kiểm wrapper tự đặt `IntPtr.Zero`/state disposed ngay sau Release, hoặc dùng test harness có cách ghi nhận số release mà không thực hiện double-free thật.

### 10.3. Đánh giá memory/CPU đúng cách

Đo riêng:
- tổng bytes nguồn/đích mỗi frame và số lượt P/Invoke;
- allocation managed `byte[]`, pinned handles còn sống, native heap allocations còn sống;
- số copy và bytes copy (không nhầm total output length với total GPU memory);
- p50/p95 frame time và GC pause khi gameplay cần realtime;
- lỗi memory peak sau load/unload scene 100 lần và app pause/resume;
- độ ổn định khi domain reload trong Editor so với Player IL2CPP.

Không lấy chỉ số “Unity managed heap giảm” làm kết luận plugin không leak; một phần vùng nhớ có thể nằm trong **native heap** và không xuất hiện như managed allocation. Nếu native heap tăng sau mỗi lần mở panel, kiểm xem đã gọi `UB_ReleaseBuffer` hoặc `DestroyHandle` hay chưa.

## 11. Các lỗi thiết kế cần tránh trong code review

| Sai lầm | Hậu quả | Sửa bằng hợp đồng |
| --- | --- | --- |
| C# truyền `string.Length` cho UTF-8 | Thiếu byte, cắt ký tự | `Encoding.UTF8.GetBytes`, truyền `Length` của bytes |
| Không chừa terminator cho C string | Tràn 1 byte | Capacity tính `byteCount + 1` nếu API dùng NUL |
| C++ ghi theo `required` khi capacity nhỏ | Out-of-bounds, crash | Kiểm capacity **trước khi ghi** |
| Dùng `uint32_t` nhưng nhân size trước khi check | Integer overflow, allocation quá nhỏ | Check giới hạn trước khi nhân |
| C# dùng `int` giữ pointer | Cắt địa chỉ trên 64-bit | `IntPtr` |
| Native `free` con trỏ từ `byte[]` pinned | Heap corruption | C# quản lý GC handle, native chỉ borrow |
| C# `Marshal.FreeHGlobal` trên pointer `malloc` | Sai allocator/heap | Gọi `UB_ReleaseBuffer` của plugin |
| Trả pointer nhưng không có length | Đọc rác hoặc phải dựa `strlen` | Trả `pointer + byte length` |
| C# đọc toàn bộ capacity thay vì bytes used | Chứa dữ liệu chưa được ghi | Tôn trọng `writtenBytes` |
| Giữ pointer qua callback async không pin/copy | Use-after-unpin | Native-owned copy/handle với release |
| Pin byte[] suốt màn chơi không lý do | GC fragmentation/lifetime phức tạp | Pin theo call hoặc dùng buffer native rõ |
| Native callback đụng `Transform` thread nền | Unity main-thread violation | Queue/dispatch về main thread |
| Hai thread cùng ghi một buffer | Data race | Lock/serial execution/job ownership |
| Export hàm C++ bị name mangling | EntryPoint not found | `extern "C"` và exported symbol |
| Struct chứa `bool`/pointer không pin layout | Sai offset trên ABI khác | Fixed-size fields, `StructLayout`, test size |
| Chỉ test Editor Mono x64 | Android/iOS IL2CPP crash | Player QA từng ABI |
| Plugin chỉ build Windows DLL | Không chạy Android/iOS | Binary riêng/linked native theo target |
| Cấp phát nhiều nhưng free lệch nhánh lỗi | Native heap leak | `try/finally`, RAII, owner handle |
| Tự free pointer hai lần trong Dispose/OnDestroy | Double-free | Single owner + disposed state |
| Không phân biệt binary và C string | Mất dữ liệu sau byte zero | Length-delimited buffer |

## 12. Bài thực hành: ranh giới bộ nhớ giữa Unity và C++

### 12.1. Dữ kiện

Game Unity `SkyHarbor` dùng plugin `UnityBufferLab` cho ba luồng:

1. **Đổi bytes sang hex** để tạo log chẩn đoán ở một nút thử. API là `UB_HexEncode`, C# sở hữu input/output, output **không có NUL**, buffer cần `2 × sourceLength` bytes.
2. **Đọc thông báo native**. `UB_CreateGreeting` tạo 11 bytes ASCII `"Hello Unity"` bằng `malloc` trong plugin; C# sao chép và gọi `UB_ReleaseBuffer`.
3. **Xử lý ảnh RGBA8**. Một ảnh width = **640**, height = **360**, mỗi pixel **4 bytes**, rowPitch đúng bằng `width×4`. Dữ liệu CPU chưa nén, không có padding.

Đội test trên **Windows x64 Editor** rồi muốn ship **Android ARM64/IL2CPP**. Mọi giới hạn theo `uint32_t`, `uint8_t` của bài; hàm hex **đồng bộ**, cấm source/destination overlap. Plugin test có hai request song song từ hai UI; phiên game khác còn có worker bất đồng bộ trong một module khác.

**Các ca độc lập:**

| Ca | Input và điều kiện | Cần trả lời |
| --- | --- | --- |
| **M1** | `[0x00,0x8F,0xFF]`, capacity **5** | Required bytes? Return code? Có được ghi một phần? |
| **M2** | Cùng input, capacity **6** | Output hex là gì? Có thêm NUL không? |
| **M3** | Chuỗi C# `"cà phê"` | `string.Length`, số UTF-8 bytes và số bytes output hex? |
| **M4** | Hex inputLength = **2.147.483.648 bytes** được giả định | Vì sao không nhân 2 trong `uint32_t` rồi dùng kết quả? |
| **M5** | Native trả `malloc` pointer dài **11 bytes** | C# cần copy/release thế nào, không gọi API nào? |
| **M6** | Ảnh **640×360 RGBA8**, rowPitch = 2.560 bytes | Buffer tối thiểu bao nhiêu byte/MiB? |
| **M7** | Native lưu pointer pinned rồi trả về, worker dùng sau **50 ms**; C# đã bỏ pin | Lỗi vòng đời và cách sửa? |
| **M8** | Mỗi lần load scene native tạo buffer 1 MiB; 20 lần load không Release | Số byte không giải phóng và trách nhiệm của ai? |
| **M9** | Cùng source, source/destination trỏ vào cùng vùng và chạy hex | Có được phép theo contract không? |
| **M10** | Chỉ có Windows DLL và Edit Mode tests xanh | Có thể tuyên bố Android ARM64/IL2CPP đạt chưa? |

Tình huống bổ sung: cần một nút `Convert` trong Canvas, kiểm memory/GC khi bấm liên tục và theo dõi các buffer native khi hủy `MonoBehaviour`. Không có yêu cầu thực thi code ngoài Unity trong bài; các số liệu dùng để tự đối chiếu là số minh họa, không phải kết quả đo trên thiết bị thật.

### 12.2. Câu hỏi người học

1. Viết đủ contract cho `UB_HexEncode` gồm source length, output capacity, requiredBytes, status, trường hợp empty/NULL, ownership và lifetime.
2. Trả lời **M1–M4**, đặc biệt vì sao `string.Length` không phải UTF-8 byte count và vì sao cần check overflow trước phép nhân.
3. Trả lời **M5–M6**, nêu allocator chính xác, hàm Release và cách tính `rowPitch × height`.
4. Trả lời **M7–M10**, chỉ ra thứ gì phải thay ở kiến trúc async và platform import.
5. Giải thích khác biệt giữa `GCHandle.Free` và `UB_ReleaseBuffer`; khi nào `Marshal.FreeHGlobal` mới đúng?
6. Vẽ sơ đồ owner từ Unity MonoBehaviour → P/Invoke → native function → buffer → cleanup; đánh dấu thời điểm callback/scene unload.
7. Viết ít nhất tám ca test Unit/Player theo bảng B1–B16; có test kiểm trạng thái buffer **không đổi** khi insufficient capacity.
8. Đề xuất quy trình QA trên Windows x64 và Android ARM64: source ABI, exported symbols, Plugin Inspector, Player logs, IL2CPP, native heap, đo nhiều lần mở scene.
9. Với buffer native 1 MiB mỗi scene, mô tả cách thay `OnDestroy`/`Dispose` để không release khi worker còn chạy.
10. Trình bày rủi ro khi đưa lỗi `malloc`/`free` vào gameplay realtime và cách dùng profiling trước khi tối ưu zero-copy.

### 12.3. Tự đối chiếu và lời giải

**Câu 1 – Hợp đồng:** `sourceLength` và `destinationCapacity` là **số byte**; `requiredBytes` trả số byte kết quả `2×sourceLength`, **không gồm NUL**. `destinationCapacity < required` → mã `UB_BUFFER_TOO_SMALL = 1`, **không ghi output**. Input NULL hợp lệ chỉ khi length=0, required pointer luôn bắt buộc, output NULL/0 hợp lệ cho query. C# cấp và giải phóng pin của hai mảng; C++ chỉ borrow trong call sync, không `free` hoặc giữ pointer.

**M1.** `sourceLength = 3`, `required = 2×3 = 6`; capacity 5 thiếu 1 → **`UB_BUFFER_TOO_SMALL`**, required=6, output **không đổi hoàn toàn**.

**M2.** Capacity 6 đủ; `UB_OK` và ASCII output `"008FFF"`, độ dài **6 bytes**. Không có NUL thứ 7 vì API theo hợp đồng là length-delimited binary result.

**M3.** `"cà phê".Length = 6` UTF-16 code units; UTF-8 payload **8 bytes**; hex encode tạo **16 bytes** ASCII. Nếu API là C string NUL-terminated thì input riêng cần **9 bytes**; nhưng `UB_HexEncode` dùng `pointer + length` nên **không cần** thêm NUL.

**M4.** Giá trị `2.147.483.648 = 2^31` vượt `UINT32_MAX/2 = 2.147.483.647`. Phép nhân `2×sourceLength` sẽ vượt `uint32_t` và có thể wrap về 0; plugin trả **`UB_SIZE_OVERFLOW = -3`** trước khi ghi/cấp phát. Không cấp buffer dựa vào số 0 sai.

**M5.** Native `malloc` tạo pointer length=11; C# nhận `IntPtr`, kiểm status/length, `Marshal.Copy` đúng **11 bytes** và gọi **`UB_ReleaseBuffer` đúng một lần trong `finally`**. Không dùng `Marshal.FreeHGlobal`/`GCHandle.Free` cho pointer của `malloc`; không giữ pointer sau release.

**M6.** `rowPitch = 640×4 = 2.560 bytes`; `rowPitch×height = 2.560×360 = 921.600 bytes`, khoảng `0,879 MiB` (vì `921.600 / 1.048.576 ≈ 0,8789`). Đây là raw pixel data theo giả định, không phải texture nén trên GPU.

**M7.** Worker truy cập pointer **sau khi GCHandle đã bỏ pin** → địa chỉ không còn được bảo đảm; có thể là use-after-unpin và crash. Sửa bằng **copy input sang native-owned buffer trước khi return**, dùng handle có lifetime/cancellation rõ, hoặc pin tới đúng completion với quản lý chặt. Không giải phóng khi job còn chạy.

**M8.** `20×1 MiB = 20 MiB = 20.971.520 bytes` native heap chưa release. Bên quản lý **native ownership handle** phải gọi Release theo API; nếu Unity chỉ hủy GameObject mà không Dispose native resource, đó là rò rỉ. Cần ghi số handle đã tạo/giải phóng và xác nhận chúng về 0 sau scene unload/cancel.

**M9.** **Không hợp lệ**: hợp đồng `UB_HexEncode` cấm overlap vì output dài gấp đôi input và vòng ghi có thể đè dữ liệu source chưa đọc. Phải dùng output buffer độc lập hoặc thiết kế riêng một thuật toán in-place được chứng minh an toàn và nêu contract mới.

**M10.** **Chưa đạt.** Windows DLL/Editor x64 không phải binary Android ARM64; cần build `libUnityBufferLab.so` theo ABI, import đúng target, kiểm exported symbols/calling convention, chạy Android Player IL2CPP và so logs, dữ liệu/GC/native heap. Nếu iOS được hỗ trợ phải build/link native code riêng và thử `__Internal` trên Xcode/device.

**Câu 5.** `GCHandle.Free` giải phóng handle/pin của managed array (GC vẫn quản lý bộ nhớ); `UB_ReleaseBuffer` giải phóng block do plugin cấp; `Marshal.FreeHGlobal` chỉ dùng cho block do `Marshal.AllocHGlobal` hoặc API đã ghi rõ cùng allocator/hợp đồng tương thích, không tự đoán từ con trỏ.

**Câu 6.** Sơ đồ đúng: MonoBehaviour gọi wrapper → GCHandle pin input/output trong `try` → native sync chỉ borrow → native return → `finally` bỏ pin; hoặc native `malloc` → trả pointer/length → C# copy trong `try` → `finally` gọi native release. Đường async: tạo native-owned handle và đồng bộ job completion trước scene unload/Dispose.

**Câu 7.** Các test cần ít nhất: output capacity 0/5/6, empty/null, overflow, UTF-8, malloc/free pairing, app reload, callback thread, platform binary, memory stability. Dùng canary bytes quanh vùng output trong native unit test để xác minh không ghi lố, không dùng double-free thật làm một test thường.

**Câu 8.** Ghi Unity version, Mono/IL2CPP, target architecture và toolchain; build native binary đúng ABI, import trong Unity Plugin Inspector, test actual exported symbol, Player launch/call, Unity/OS crash log và native heap. Lặp load/unload scene và app pause/resume trên thiết bị thật; Edit Mode test không thay thế Player.

**Câu 9.** Một owner kiểm soát handle; khi `OnDestroy`, ngừng nhận job mới, phát cancel, chờ/đồng bộ các job/callback đang chạy theo giao thức, rồi `Destroy/Release` đúng một lần và đánh dấu disposed. Nếu không thể block main thread, dùng lifecycle không đồng bộ/worker manager hoặc defer release tới completion; không free ngay rồi hy vọng callback dừng.

**Câu 10.** Cấp phát mỗi frame làm tăng native heap churn, fragmentation và CPU; giữ pin managed lâu có thể gây GC pressure. Đo trước trên Player, chọn pooling/handle nếu cần, nhưng kiểm quyền ownership, limits và thread-safety; không đổi sang zero-copy nếu chi phí phức tạp cao hơn lợi ích quan sát được.

### 12.4. Tiêu chí hoàn thành

- Viết được contract **pointer + byte length + capacity + required/written bytes** có đơn vị rõ, quy tắc NULL và status.
- Phân biệt **caller-owned** với **callee-owned** buffer, không dùng sai allocator/free routine và biết dùng `try/finally`.
- Chặn overflow trước cấp phát/ghi, không ghi một phần khi báo thiếu capacity, không đọc dữ liệu vượt written length.
- Dùng `GCHandleType.Pinned` đúng phạm vi của call đồng bộ, không giữ pointer qua async callback/scene unload không có lifetime hợp lệ.
- Biết tính UTF-8 bytes, NUL terminator, raw pixel bytes và row pitch thay vì dựa vào số ký tự hoặc kích thước Texture gốc.
- Giữ ABI C export rõ ràng giữa C++ và C#, dùng `IntPtr`, fixed-size integer types, gọi đúng thư viện theo platform và IL2CPP.
- Có native unit tests, C# NUnit integration tests, Player/Android/iOS QA và đo native heap/GC/performance trên thiết bị đích.
- Có quyết định rõ ai sở hữu state khi scene/MonoBehaviour bị hủy, khi plugin có worker hoặc callbacks đến muộn.

**Kết quả cần đạt:** người học thiết kế được giao tiếp Unity C#–C++ có **kích thước bộ đệm chính xác theo byte**, biết kiểm và báo capacity trước khi ghi, chỉ cho phép pointer sống trong đúng thời hạn, phân định **bên cấp phát–bên được dùng–bên có quyền giải phóng**, đồng thời triển khai được hai mẫu P/Invoke an toàn, kiểm thử lỗi tràn/rò bộ nhớ và xác minh trên Player theo architecture trước khi đưa plugin vào gameplay.
