# Chọn phép tính hình học theo lô để so chi phí gọi C++ với bản C# thuần trong Unity

## 1. Đặt vấn đề: vì sao một hàm C++ rất nhanh vẫn có thể khiến game chậm?

Trong game **MiniRunner Arena**, nhiều GameObject đại diện cho kẻ địch, điểm sinh quái và vùng tương tác. Mỗi frame, hệ gameplay cần tính khoảng cách từ hàng nghìn **điểm ứng viên** tới một tâm cảnh báo để chọn hiệu ứng hoặc quyết định kích hoạt. Một lập trình viên đề xuất chuyển phép tính sang C++ vì “mã native luôn nhanh hơn C#”. Người khác lưu ý rằng gọi qua `[DllImport]` cũng tốn thời gian.

Giả sử có **8.192 điểm trong một frame**. Ba cách triển khai cần phân biệt:

1. **C# thuần:** một vòng `for` trên mảng, không gọi mã native.
2. **C++ từng điểm:** C# gọi một hàm C++ **8.192 lần**.
3. **C++ theo lô:** C# gọi một hàm C++ **một lần**, native duyệt toàn bộ 8.192 điểm.

Ba cách có thể tính cùng một đáp án nhưng **chi phí không bằng nhau**. Ranh giới C# ↔ C++ phát sinh P/Invoke, kiểm kiểu dữ liệu, marshalling/pinning/copying tùy runtime, và có thể ngăn compiler tối ưu qua hai phía. Với tác vụ nhỏ, chi phí chuyển ranh giới có thể lớn hơn phép nhân/cộng bên trong hàm.

Bài thuộc chương **Plugin C++ cho Unity** của module **GAME_UNITY**, trong ngữ cảnh phát triển và phát hành trò chơi với scene, GameObject, prefab, lập trình C#/MonoBehaviour, vật lý, đồ họa, âm thanh, tài nguyên và đo trên thiết bị đích. Ta **chọn một kernel hình học có thể kiểm chứng**, viết hai bản tương đương và thiết kế phép so sánh đủ trung thực để quyết định có nên sử dụng plugin C++ hay không.

### Kết quả học tập

Sau bài, bạn có thể:

- Nhận diện phép tính **độc lập từng điểm**, có thể nhóm thành một lô và không đòi Unity API bên trong native.
- Tạo C++ shared library xuất **C ABI**, gọi từ C# với `DllImport` đúng tên/calling convention.
- Thiết kế hợp đồng dữ liệu `float[]` liên tục, quy ước đếm phần tử, vùng nhớ đầu ra và mã lỗi.
- Tạo đường so sánh C# thuần, C++ từng điểm và C++ một lần cho cả lô.
- Kiểm đáp án với **sai số số học dấu phẩy động** và các ca đầu vào bất hợp lệ trước khi đo thời gian.
- Đo median/P95 của **thời gian gọi toàn lô**, không nhầm frame time với kernel time hoặc công bố số giả định như benchmark thực.
- Đánh giá việc gom GameObject/Transform vào buffer, lựa chọn **C# Jobs + Burst** và khả năng bảo trì đa nền tảng trước khi tối ưu.

**Phạm vi bản mẫu:** Unity 6, **Windows x64** làm mục tiêu chạy thử C++ DLL và benchmark thực; các nguyên tắc port Android/macOS/Linux/iOS được giới thiệu ở mục 10. Để không lẫn nội dung, bài **không tích hợp native rendering**, không gọi trực tiếp `Physics.Raycast` từ C++ và không cần xuất thư viện cho WebGL. Các lệnh biên dịch và số đo minh họa **chưa được chạy trong project của người học**.

## 2. Chọn kernel hình học: bình phương khoảng cách trên mặt phẳng XZ

### 2.1. Đầu vào và kết quả

Cho tâm `C=(c_x,c_z)` và dãy `N` điểm `P_i=(x_i,z_i)`, tính:

\[
d_i^2=(x_i-c_x)^2+(z_i-c_z)^2,\qquad i=0,\ldots,N-1.
\]

Ta tính **khoảng cách bình phương** chứ không lấy căn bậc hai. Nếu cần hỏi một điểm có nằm trong bán kính `r` hay không, chỉ cần kiểm `d_i^2\le r^2`, thường không cần `Mathf.Sqrt`. Nếu thực sự cần **khoảng cách Euclid**, phải lấy `sqrt(d_i^2)` ở **cả hai phía**; không đem C++ tính squared distance so với C# tính sqrt rồi tuyên bố C++ nhanh hơn.

**Lý do chọn phép tính này**: mỗi điểm tính độc lập, dữ liệu đầu vào/đầu ra là số đơn giản, không cấp phát trong kernel, không truy cập UnityEngine trên phía C++, độ phức tạp `O(N)` như nhau và dễ viết test với đáp án chính xác.

### 2.2. Hợp đồng bộ nhớ để so công bằng

Thay vì truyền `Vector3[]` hoặc `Transform[]` trực tiếp qua native, tạo mảng **interleaved XZ**:

```text
pointsXZ: float[] có độ dài 2*N
  index:   0    1     2    3       2*i    2*i+1
           x0   z0    x1   z1      xi     zi

output: float[] có độ dài ít nhất N
           d0²  d1²  ...           di²

center: centerX, centerZ kiểu float
count : số ĐIỂM (N), không phải số float (2*N)
```

| Yếu tố | Quy ước |
| --- | --- |
| Kiểu dữ liệu | C# `float` ↔ C/C++ `float`, 32-bit trên target lab |
| Thứ tự | `x0,z0,x1,z1,...`, **không** phải `x0,x1,...,z0,z1,...` |
| `count` | Số điểm, không phải số tọa độ |
| Kết quả | Ghi đè `output[0..count-1]`, không cấp phát native |
| Quyền sở hữu | Mảng do C# tạo, native **không giữ pointer sau khi hàm trả về** |
| Đơn vị | Unity units trên local/world XZ **đã chuẩn hóa giống nhau** |
| Số học | Dùng một trình tự trừ–nhân–cộng ở cả hai ngôn ngữ, cho phép tolerance |
| Trạng thái lỗi | Native batch trả `0` nếu thành công, `-1` nếu tham số không hợp lệ |

Một số kiểu dữ liệu tuy tiện trong Unity nhưng **không nên mặc định marshalling được**: `Transform` là Unity object có đời sống thuộc engine; `Vector3` là struct ba float nhưng còn phải xác minh layout/alignment; `string`, class reference, bool và callback có quy tắc marshalling riêng. Dùng `float[]` làm đường baseline rồi mới xem `NativeArray`/pointer khi thật sự có bằng chứng về overhead.

## 3. Mô hình chi phí và giả thuyết cần kiểm chứng

Đặt `N` là số điểm mỗi lô.

\[
\begin{aligned}
T_{\mathrm{C\#}}(N)
  &\approx T_{\mathrm{managed\ loop}}(N),\\
T_{\mathrm{C++\,scalar}}(N)
  &\approx N\big(T_{\mathrm{call}}+T_{\mathrm{native\,point}}\big),\\
T_{\mathrm{C++\,batch}}(N)
  &\approx T_{\mathrm{call}}+T_{\mathrm{marshal}}(N)
      +T_{\mathrm{native\,loop}}(N).
\end{aligned}
\]

Ở đây `T_call` bao gồm chi phí chuyển managed/native; `T_marshal` có thể gồm chuẩn bị, pin hoặc copy mảng tùy cách gọi, scripting backend và runtime. Công thức chỉ là **mô hình tư duy**, không tuyên bố các hạng là hằng số trên mọi thiết bị hoặc chính xác tuyến tính khi cache/CPU vectorization thay đổi.

| Cách | Số lần qua ranh giới với `N=8192` | Khả năng thắng |
| --- | ---: | --- |
| C# một vòng | **0** | Rất mạnh khi kernel nhỏ, dữ liệu đã nằm trong managed memory |
| C++ từng điểm | **8192** | Thường chịu overhead lớn; chủ yếu để minh họa sai lầm |
| C++ một lô | **1** | Có thể thắng khi `N` đủ lớn hoặc kernel native có lợi thế thực |

**Giả thuyết H1:** với `N` rất nhỏ, C# có thể nhanh hơn C++ batch vì P/Invoke cố định. **H2:** khi `N` tăng, native batch có cơ hội amortize overhead, còn native per-point tốn chi phí gọi lặp lại. **H3:** nếu tính cả bước thu thập vị trí từ `Transform` và ghi kết quả về gameplay, lợi thế của kernel đơn lẻ có thể biến mất.

**Không lấy tên ngôn ngữ làm kết luận.** Một vòng C# IL2CPP hoặc Burst cũng có thể được compiler tối ưu rất tốt; một thư viện C++ build Debug, sai CPU architecture hay không vectorize có thể kém hơn C#. Kết quả phải đo trên bản Player/thiết bị đích và cùng thuật toán.

## 4. C++ native plugin: hai export có C ABI ổn định

Tạo **một file ví dụ** `geometry_native.cpp` ngoài project kiến thức, dùng công cụ C++ của hệ điều hành để biên dịch thành plugin. Code C++ **không gọi Unity API**, không throw exception qua P/Invoke và không lưu pointer đầu vào.

```cpp
// geometry_native.cpp
#include <climits>
#include <cstddef>

#if defined(_WIN32)
    #define GEO_EXPORT extern "C" __declspec(dllexport)
    #define GEO_CALL __cdecl
#else
    #define GEO_EXPORT extern "C" __attribute__((visibility("default")))
    #define GEO_CALL
#endif

// Một điểm: dùng để đo overhead N lần P/Invoke.
GEO_EXPORT float GEO_CALL GeoSquaredOne(
    float x, float z, float centerX, float centerZ)
{
    const float dx = x - centerX;
    const float dz = z - centerZ;
    return dx * dx + dz * dz;
}

// N điểm: một lần chuyển qua ABI.
// pointsXZ: [x0,z0,x1,z1,...], count là số điểm;
// outputSquared phải có dung lượng >= count float.
// Caller chịu trách nhiệm cấp phát mảng đúng độ dài.
GEO_EXPORT int GEO_CALL GeoSquaredBatch(
    const float* pointsXZ, int count,
    float centerX, float centerZ,
    float* outputSquared)
{
    if (count < 0 || count > INT_MAX / 2)
        return -1;
    if (count > 0 && (pointsXZ == nullptr ||
                      outputSquared == nullptr))
        return -1;

    for (int i = 0; i < count; ++i)
    {
        const std::size_t j = static_cast<std::size_t>(i) * 2;
        const float dx = pointsXZ[j] - centerX;
        const float dz = pointsXZ[j + 1] - centerZ;
        outputSquared[i] = dx * dx + dz * dz;
    }
    return 0;
}
```

**Vì sao có `extern "C"`?** C++ thường thay đổi tên symbol theo kiểu tham số (*name mangling*); `extern "C"` giữ export name như `GeoSquaredBatch` để `DllImport(EntryPoint="GeoSquaredBatch")` tìm được. Trên Windows, `__declspec(dllexport)` làm symbol xuất hiện trong DLL; `__cdecl` tương ứng `CallingConvention.Cdecl` trên C#.

**Vì sao trả `int` và không throw?** Native exception xuyên C ABI thường không được .NET P/Invoke quản lý an toàn; ở đây lỗi input trả mã `-1` để C# xử lý. Lỗi pointer trỏ vùng nhớ ngắn hơn `count` **không thể phát hiện chỉ bằng kiểm null**: phía C# phải validate độ dài trước khi gọi. Code production có thể đưa thêm tham số dung lượng mảng vào ABI, dùng ASan/native tests và version ABI. Không bao giờ đưa untrusted pointer/count vào hàm rồi dựa vào `try/catch` C# để tránh access violation.

### 4.1. Biên dịch Windows x64

Trong **x64 Native Tools Command Prompt for Visual Studio** (sau khi cài MSVC C++ build tools), đứng tại thư mục chứa `geometry_native.cpp`:

```bat
cl /nologo /O2 /LD /EHsc /Fe:geometry_native.dll geometry_native.cpp
```

`/O2` bật tối ưu, `/LD` tạo DLL, và `/Fe:` đặt tên thư viện. Các cờ là ví dụ cho MSVC Windows x64, **không chạy lệnh `cl` này trong PowerShell chưa nạp môi trường MSVC** rồi coi lỗi “không tìm thấy cl” là lỗi Unity. File nguồn C++ này **không phải Unity-managed DLL**; khác với `.dll` C# chứa IL/assemblies.

```text
MiniRunnerUnityProject/
├── Assets/
│   ├── Plugins/
│   │   └── x86_64/
│   │       └── geometry_native.dll    (binary Windows x64)
│   ├── Scripts/
│   │   └── Geometry/
│   │       ├── NativeGeometry.cs
│   │       ├── GeometryKernels.cs
│   │       └── GeometryBatchBenchmark.cs
│   └── Scenes/
│       └── GeometryBenchmark.unity
└── ProjectSettings/
```

Chọn `geometry_native.dll` trong Unity Project → **Plugin Inspector**: bật **Editor** trên Windows x64 và **Standalone Windows x64**, bỏ các platform không có binary tương ứng. Import settings/path pattern của Unity có thể tự chọn mặc định nhưng phải **xác minh** thay vì giả định đúng. Nếu DLL đã được Unity Editor load rồi mới build lại, phải **thoát và khởi động lại Editor** để dùng bản native mới: Unity không unload plugin native đã load trong Editor session.

### 4.2. Kiểm export trước khi chẩn đoán lỗi C#

Trên môi trường developer MSVC, có thể kiểm symbol:

```bat
dumpbin /exports geometry_native.dll
```

Trong danh sách export, tìm `GeoSquaredBatch` và `GeoSquaredOne`. Nếu thiếu, kiểm `extern "C"`, `__declspec(dllexport)` và bản DLL vừa biên dịch. Khi Player nói `EntryPointNotFoundException`, vấn đề **khác** với `DllNotFoundException`; đừng sửa C# thành tên symbol C++ bị mangle để “chạy tạm”.

## 5. C# thuần: một vòng duyệt tương đương 100% về thuật toán

Tạo `Assets/Scripts/Geometry/GeometryKernels.cs`. Đoạn này không cần Unity API, dùng cùng thứ tự phép trừ/nhân/cộng như C++ và ghi vào **buffer đã được cấp phát**.

```csharp
using System;

namespace MiniRunner.Geometry
{
    public static class GeometryKernels
    {
        // positionsXZ = x0,z0,x1,z1,..., count là số điểm.
        public static void SquaredBatchManaged(
            float[] positionsXZ, int count,
            float centerX, float centerZ, float[] outputSquared)
        {
            ValidateBuffers(positionsXZ, count, outputSquared);

            for (int i = 0, j = 0; i < count; ++i, j += 2)
            {
                float dx = positionsXZ[j] - centerX;
                float dz = positionsXZ[j + 1] - centerZ;
                outputSquared[i] = dx * dx + dz * dz;
            }
        }

        public static void ValidateBuffers(
            float[] positionsXZ, int count, float[] outputSquared)
        {
            if (positionsXZ == null)
                throw new ArgumentNullException(nameof(positionsXZ));
            if (outputSquared == null)
                throw new ArgumentNullException(nameof(outputSquared));
            if (count < 0 || count > int.MaxValue / 2)
                throw new ArgumentOutOfRangeException(nameof(count));
            if (positionsXZ.Length < count * 2)
                throw new ArgumentException(
                    "positionsXZ phải có ít nhất 2*count float.");
            if (outputSquared.Length < count)
                throw new ArgumentException(
                    "outputSquared phải có ít nhất count float.");
        }
    }
}
```

**Không tạo `new float[N]` bên trong vòng được benchmark.** Nếu mỗi frame cấp phát mảng mới, GC và allocator có thể là nút thắt khác hoàn toàn phép tính. Ở cả ba phương án, input/output được tạo hoặc thuê từ pool **trước** phép đo rồi được tái sử dụng. Dù trên một vòng C# đơn giản compiler có thể inline/optimize kiểm tra, đây vẫn là **baseline end-to-end của method**; không cần chỉnh C# cố ý chậm để giúp C++ thắng.

## 6. C# P/Invoke: wrapper giữ native boundary ở một chỗ

Tạo `Assets/Scripts/Geometry/NativeGeometry.cs`. Đoạn code chính phục vụ **Windows Editor/Player** để chạy benchmark. Trên các platform khác, interface báo không hỗ trợ thay vì thử load một DLL Windows sai CPU/OS.

```csharp
using System;
using System.Runtime.InteropServices;

namespace MiniRunner.Geometry
{
    public static class NativeGeometry
    {
#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
        // DLL: Assets/Plugins/x86_64/geometry_native.dll.
        // DllImport KHÔNG thêm .dll vào tên.
        [DllImport("geometry_native", EntryPoint = "GeoSquaredOne",
            ExactSpelling = true,
            CallingConvention = CallingConvention.Cdecl)]
        private static extern float NativeOne(
            float x, float z, float centerX, float centerZ);

        [DllImport("geometry_native", EntryPoint = "GeoSquaredBatch",
            ExactSpelling = true,
            CallingConvention = CallingConvention.Cdecl)]
        private static extern int NativeBatch(
            [In] float[] positionsXZ, int count,
            float centerX, float centerZ,
            [Out] float[] outputSquared);
#endif

        public static bool TryProbe(out string error)
        {
            error = null;
#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
            try
            {
                // (3-1)^2 + (4-2)^2 = 8
                float result = NativeOne(3f, 4f, 1f, 2f);
                if (Math.Abs(result - 8f) > 0.0001f)
                {
                    error = "Native ABI/algorithm trả sai phép thử.";
                    return false;
                }
                return true;
            }
            catch (DllNotFoundException ex)
            {
                error = "Thiếu DLL hoặc dependency: " + ex.GetType().Name;
                return false;
            }
            catch (EntryPointNotFoundException ex)
            {
                error = "Thiếu native export: " + ex.GetType().Name;
                return false;
            }
            catch (BadImageFormatException ex)
            {
                error = "Sai kiến trúc/định dạng DLL: " + ex.GetType().Name;
                return false;
            }
#else
            error = "Lab native DLL chỉ được cấu hình cho Windows.";
            return false;
#endif
        }

        public static float SquaredOne(
            float x, float z, float centerX, float centerZ)
        {
#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
            return NativeOne(x, z, centerX, centerZ);
#else
            throw new PlatformNotSupportedException(
                "Chưa có plugin native cho target này.");
#endif
        }

        public static void SquaredBatch(
            float[] positionsXZ, int count,
            float centerX, float centerZ, float[] outputSquared)
        {
            // Quan trọng: native không biết chiều dài CLR array.
            GeometryKernels.ValidateBuffers(
                positionsXZ, count, outputSquared);
#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
            int status = NativeBatch(
                positionsXZ, count, centerX, centerZ, outputSquared);
            if (status != 0)
                throw new InvalidOperationException(
                    "GeoSquaredBatch failed: code=" + status);
#else
            throw new PlatformNotSupportedException(
                "Chưa có plugin native cho target này.");
#endif
        }
    }
}
```

**Hợp đồng P/Invoke:** `[In] float[]` và `[Out] float[]` diễn đạt hướng dữ liệu; runtime marshaller quản lý lifetime trong **lời gọi đồng bộ**. Nó có thể pin hoặc copy theo runtime/backend và dạng tham số, vì vậy không tuyên bố plugin là **zero-copy** chỉ từ chữ ký C#. C++ **không giữ địa chỉ** sau khi return; nếu callback bất đồng bộ hoặc native giữ pointer, phải có thiết kế ownership và pinning/`GCHandle` hoặc native memory riêng cùng quy tắc giải phóng rõ ràng.

**Không bắt mọi lỗi:** wrapper `TryProbe` chỉ nhận diện lỗi **load/entrypoint/định dạng thư viện**. Access violation do ghi vượt mảng, use-after-free hoặc ABI sai có thể làm sập Player; `try/catch` managed **không bảo vệ được** ứng dụng khỏi mọi lỗi native. Các kiểm tra `count`/length phải giữ ở phía C# trước khi vào native.

### 6.1. Ba cách gọi có cùng dữ liệu và cùng output

```csharp
// C# thuần: một lệnh gọi managed, N phép tính.
GeometryKernels.SquaredBatchManaged(
    positions, n, cx, cz, resultCSharp);

// C++ theo lô: đúng một lời gọi P/Invoke.
NativeGeometry.SquaredBatch(
    positions, n, cx, cz, resultBatch);

// C++ từng điểm: N lời gọi P/Invoke, chỉ dùng để so chi phí.
for (int i = 0; i < n; ++i)
{
    int j = 2 * i;
    resultScalar[i] = NativeGeometry.SquaredOne(
        positions[j], positions[j + 1], cx, cz);
}
```

Đừng gán `NativeGeometry.SquaredOne` vào `Update()` trên từng Enemy prefab rồi mong cải thiện performance: nó chuyển chi phí từ vòng C# sang **hàng nghìn lần P/Invoke**. Muốn dùng native, **batch ở cấp hệ thống** (ví dụ một GameObject manager tập hợp các điểm cần đo), một call cho cả lô rồi áp kết quả cho các Enemy.

## 7. Kiểm đúng kết quả trước khi đo nhanh/chậm

### 7.1. Đáp án tay

Với tâm `C=(1,2)`:

| Điểm | Phép tính | Kết quả `d²` |
| --- | --- | ---: |
| `P0=(1,2)` | `0²+0²` | **0** |
| `P1=(3,4)` | `2²+2²` | **8** |
| `P2=(-2,6)` | `(-3)²+4²` | **25** |
| `P3=(1,-1)` | `0²+(-3)²` | **9** |

Input dạng interleaved là `[1,2, 3,4, -2,6, 1,-1]`, `count=4`, output phải bằng `[0,8,25,9]`. Khi kiểm `pointCount`, **đừng truyền `count=8`** chỉ vì input có 8 float: C++ sẽ đọc tới `positionsXZ[15]` và có thể truy cập sai bộ nhớ.

### 7.2. Test oracle độc lập

Một test NUnit nhỏ đảm bảo **bản C#** đúng trước khi so với native. Trong Unity project lab, đặt test trong **Editor Test assembly** (đã tham chiếu Unity Test Framework/NUnit), ví dụ `Assets/Tests/Editor/GeometryKernelsTests.cs`:

```csharp
using System;
using MiniRunner.Geometry;
using NUnit.Framework;

public sealed class GeometryKernelsTests
{
    [Test]
    public void SquaredDistanceMatchesHandCalculatedValues()
    {
        float[] xz = { 1f, 2f, 3f, 4f, -2f, 6f, 1f, -1f };
        float[] output = new float[4];
        GeometryKernels.SquaredBatchManaged(xz, 4, 1f, 2f, output);
        CollectionAssert.AreEqual(new[] { 0f, 8f, 25f, 9f }, output);
    }

    [Test]
    public void ZeroPointsDoesNotWriteOutput()
    {
        float[] output = { 123f };
        GeometryKernels.SquaredBatchManaged(
            Array.Empty<float>(), 0, 1f, 2f, output);
        Assert.AreEqual(123f, output[0]);
    }

    [Test]
    public void RejectsInsufficientCoordinateBuffer()
    {
        Assert.Throws<ArgumentException>(() =>
            GeometryKernels.SquaredBatchManaged(
                new float[3], 2, 0f, 0f, new float[2]));
    }

    [Test]
    public void RejectsInsufficientOutputBuffer()
    {
        Assert.Throws<ArgumentException>(() =>
            GeometryKernels.SquaredBatchManaged(
                new float[4], 2, 0f, 0f, new float[1]));
    }
}
```

Test kết quả **native** cần chạy riêng khi đúng DLL đã được load; không dùng kết quả managed rồi tự đặt native = PASS nếu plugin không có. Với cặp mảng sinh ngẫu nhiên, kiểm:

\[
|d^{2}_{C\#}-d^{2}_{C++}|
\le \epsilon_\text{abs}
  +\epsilon_\text{rel}\max(|d^{2}_{C\#}|,|d^{2}_{C++}|).
\]

Trong lab lấy `ε_abs=10^{-4}` và `ε_rel=10^{-5}` (do nhóm chọn); cần điều chỉnh cho khoảng giá trị tọa độ thực. Các trình biên dịch có thể tạo kết quả `float` khác ở vài bit khi thực hiện FMA hoặc tối ưu, vì vậy không mặc định phải bit-identical. Tuy nhiên `NaN`/`Infinity` là **FAIL** trong tập đầu vào hữu hạn của lab, không được bỏ qua chỉ vì so sánh `NaN > tolerance` trả false.

**Các trường hợp cần quyết định rõ:** mảng rỗng, `count<0`, `count>int.MaxValue/2`, center/coordinates chứa `NaN` hoặc `Infinity`, điểm rất xa gây overflow `float`, input/output trùng buffer, và liệu native có quyền ghi ngoài `count` không. Bản lab chỉ hỗ trợ dữ liệu hữu hạn trong phạm vi nhỏ và hai mảng input/output riêng; **đừng công bố ABI an toàn với dữ liệu tùy ý**.

### 7.3. Quy tắc kiểm output

- So **mọi** phần tử ở các ca unit nhỏ; ở lô lớn có thể so mọi phần tử một lần **ngoài vùng timing**.
- Thử `N=1, 2, 64, 4096, 65536` để bao phủ dữ liệu nhỏ/vừa/lớn.
- Kiểm `NativeGeometry.TryProbe` trước, rồi chạy native batch và native scalar cùng buffer để đối chiếu C#.
- Không ép output native trùng output managed bằng cách dùng chung array cho cả ba phép đo; mỗi đường ghi buffer riêng.
- Không tiếp tục benchmark khi có sai số vượt ngưỡng hoặc khi library không tồn tại: một thuật toán nhanh nhưng trả sai **không phải tối ưu**.

## 8. Viết benchmark có warm-up, buffer tái sử dụng và median/P95

Tạo một scene độc lập `GeometryBenchmark.unity`, gắn component `GeometryBatchBenchmark` vào một GameObject. Đây là benchmark **microkernel** phục vụ chọn phương án, không phải một bài đo toàn frame; sẽ có thêm end-to-end test ở mục 9.

### 8.1. Code chạy trên Editor/Player

```csharp
// Assets/Scripts/Geometry/GeometryBatchBenchmark.cs
using System;
using System.Collections;
using System.Diagnostics;
using System.Globalization;
using MiniRunner.Geometry;
using UnityEngine;

public sealed class GeometryBatchBenchmark : MonoBehaviour
{
    [SerializeField] private int seed = 2026;
    [SerializeField] private bool runOnStart = true;

    // Các lô nhỏ kiểm overhead; lô lớn kiểm throughput.
    private static readonly int[] Sizes =
        { 1, 8, 64, 256, 4096, 65536 };

    private const int SampleCount = 17; // số lẻ cho median
    private const float Cx = 1.25f;
    private const float Cz = -2.5f;

    private static volatile float sink; // quan sát output sau timing

    private enum Mode { Managed, NativeScalar, NativeBatch }

    private struct Timings
    {
        public double MedianUs;
        public double P95Us;
    }

    private IEnumerator Start()
    {
        if (!runOnStart) yield break;
        yield return null; // để Player khởi động xong một nhịp
        RunComparison();
    }

    [ContextMenu("Run Geometry Comparison")]
    public void RunComparison()
    {
        if (!Application.isPlaying)
        {
            UnityEngine.Debug.LogWarning(
                "Hãy vào Play hoặc chạy Player benchmark.");
            return;
        }

        bool nativeReady = NativeGeometry.TryProbe(
            out string nativeReason);
        if (!nativeReady)
            UnityEngine.Debug.LogWarning(
                "[BENCH] Native unavailable: " + nativeReason +
                ". Chỉ đo C#, KHÔNG tính native là PASS.");

        UnityEngine.Debug.Log(
            "[BENCH] platform=" + Application.platform +
            " unity=" + Application.unityVersion +
            " seed=" + seed +
            " samples=" + SampleCount +
            " unit=us_per_batch");

        foreach (int n in Sizes)
        {
            var random = new System.Random(seed + n);
            float[] positions = new float[2 * n];
            float[] managed = new float[n];
            float[] batch = new float[n];
            float[] scalar = new float[n];

            for (int i = 0; i < n; i++)
            {
                positions[2 * i] =
                    (float)(random.NextDouble() * 16.0 - 8.0);
                positions[2 * i + 1] =
                    (float)(random.NextDouble() * 16.0 - 8.0);
            }

            // TÍNH ĐÚNG: trước phép đo.
            GeometryKernels.SquaredBatchManaged(
                positions, n, Cx, Cz, managed);
            if (nativeReady)
            {
                NativeGeometry.SquaredBatch(
                    positions, n, Cx, Cz, batch);
                for (int i = 0; i < n; ++i)
                {
                    int j = 2 * i;
                    scalar[i] = NativeGeometry.SquaredOne(
                        positions[j], positions[j + 1], Cx, Cz);
                    AssertClose(managed[i], batch[i], i, "batch");
                    AssertClose(managed[i], scalar[i], i, "scalar");
                }
            }

            // Số lần lặp giúp phép đo nhỏ dài hơn độ phân giải
            // timer; giới hạn tránh benchmark chạy quá lâu.
            int repetitions = Mathf.Clamp(200000 / n, 8, 20000);

            // Warm-up: chuẩn bị JIT/cache, không ghi log trong vòng.
            for (int w = 0; w < 64; ++w)
            {
                Execute(Mode.Managed, positions, n, managed);
                if (nativeReady)
                    Execute(Mode.NativeBatch, positions, n, batch);
                if (nativeReady && n <= 256)
                    Execute(Mode.NativeScalar, positions, n, scalar);
            }

            Timings cs = Measure(
                Mode.Managed, positions, n, managed, repetitions);
            UnityEngine.Debug.Log(Describe(n, "CSharp", cs));

            if (!nativeReady) continue;

            Timings cpp = Measure(
                Mode.NativeBatch, positions, n, batch, repetitions);
            UnityEngine.Debug.Log(Describe(n, "CppBatch", cpp));

            // Per-point native chỉ đo cho N nhỏ: quá nhiều P/Invoke
            // ở lô lớn gây benchmark dài không cần thiết.
            if (n <= 256)
            {
                Timings one = Measure(
                    Mode.NativeScalar, positions, n, scalar,
                    repetitions);
                UnityEngine.Debug.Log(
                    Describe(n, "CppScalar", one));
            }

            double speedup = cs.MedianUs / cpp.MedianUs;
            UnityEngine.Debug.Log(
                "[BENCH] N=" + n + " speedup_CSharp_over_CppBatch=" +
                speedup.ToString("F3", CultureInfo.InvariantCulture));
        }
    }

    private static void Execute(
        Mode mode, float[] positions, int count, float[] output)
    {
        switch (mode)
        {
            case Mode.Managed:
                GeometryKernels.SquaredBatchManaged(
                    positions, count, Cx, Cz, output);
                break;

            case Mode.NativeBatch:
                NativeGeometry.SquaredBatch(
                    positions, count, Cx, Cz, output);
                break;

            case Mode.NativeScalar:
                for (int i = 0; i < count; ++i)
                {
                    int j = 2 * i;
                    output[i] = NativeGeometry.SquaredOne(
                        positions[j], positions[j + 1], Cx, Cz);
                }
                break;
        }
    }

    private static Timings Measure(
        Mode mode, float[] positions, int count,
        float[] output, int repetitions)
    {
        double[] samples = new double[SampleCount];
        double toMicroseconds =
            1000000.0 / Stopwatch.Frequency;

        for (int s = 0; s < samples.Length; ++s)
        {
            long before = Stopwatch.GetTimestamp();
            for (int k = 0; k < repetitions; ++k)
                Execute(mode, positions, count, output);
            long after = Stopwatch.GetTimestamp();

            // Đơn vị: microsecond / một lần gọi nguyên lô.
            samples[s] = (after - before) *
                toMicroseconds / repetitions;
        }

        // Đọc kết quả NGOÀI vùng đo, ngăn vô tình bỏ qua output.
        sink = output[0] + output[count - 1];

        Array.Sort(samples);
        int p95Index =
            (int)Math.Ceiling(samples.Length * 0.95) - 1;
        return new Timings
        {
            MedianUs = samples[samples.Length / 2],
            P95Us = samples[p95Index]
        };
    }

    private static void AssertClose(
        float expected, float actual, int index, string method)
    {
        if (float.IsNaN(expected) || float.IsNaN(actual) ||
            float.IsInfinity(expected) || float.IsInfinity(actual))
            throw new InvalidOperationException(
                "NaN/Infinity at point " + index + " via " + method);

        float tolerance = 0.0001f +
            0.00001f * Math.Max(
                Math.Abs(expected), Math.Abs(actual));
        if (Math.Abs(expected - actual) > tolerance)
            throw new InvalidOperationException(
                "Mismatch point=" + index + " via=" + method +
                " expected=" + expected + " actual=" + actual);
    }

    private static string Describe(int n, string label, Timings x)
    {
        return "[BENCH] N=" + n + " method=" + label +
            " median_us=" +
            x.MedianUs.ToString("F3", CultureInfo.InvariantCulture) +
            " p95_us=" +
            x.P95Us.ToString("F3", CultureInfo.InvariantCulture);
    }
}
```

### 8.2. Lưu ý để chạy mã đúng

1. Kéo `GeometryBatchBenchmark` vào một GameObject duy nhất trong scene trống. Tạo **Windows x64 Player build** (ưu tiên **Release, IL2CPP** nếu đó là cấu hình phát hành) và chạy scene này.
2. Giữ `runOnStart=true` nếu muốn Player tự chạy benchmark; trong Editor Play Mode có thể tắt và dùng menu `Run Geometry Comparison` để smoke test nhanh, **không dùng Editor làm số liệu phát hành**.
3. Code yêu cầu DLL Windows có mặt. Nếu `TryProbe` thất bại, chỉ in kết quả C# và cảnh báo native không khả dụng; **không được diễn giải là C++ chậm bằng 0 hoặc PASS**.
4. Cấp phát `positions/managed/batch/scalar` **ngoài vùng timer**. C# và C++ dùng cùng data; riêng output buffer từng phương án giúp phát hiện sai khác.
5. `Measure` ghi **microsecond trên một batch**; mẫu thứ 95 dùng **nearest-rank** trên 17 giá trị đã sort. Không đo `Stopwatch` từng điểm bằng một dấu thời gian riêng vì nhiễu timer sẽ lớn.
6. `NativeScalar` cố ý giới hạn `N<=256` để tránh hàng triệu P/Invoke ở lô 65.536; **không** coi giá trị thiếu là thất bại, ghi `N/A` khi báo cáo.
7. `sink` đọc output sau khi đo. Thử nghiệm vẫn phải kiểm compiler/backend và khảo sát bằng profiler; `volatile` không phải lời bảo đảm mọi tối ưu bị tắt.
8. Vòng benchmark **chiếm main thread** trong scene thử nghiệm; đừng gắn component này vào game đang live rồi dựa vào FPS đo được. Dùng test harness riêng, không bấm chạy liên tục ở trận có network.

**Lưu ý kỹ thuật:** `Execute` chứa một `switch` cho mỗi lần gọi lô; điều này làm phép đo phản ánh **wrapper end-to-end** tương tự phương án thật hơn, nhưng ở `N=1` overhead dispatch, check buffer, GC safe point và chính vòng benchmark có thể chiếm tỷ lệ lớn. Nếu cần phân tách chi phí từng thành phần, bổ sung một benchmark native độc lập và một baseline C# không có wrapper; **không thay đổi phương pháp giữa hai phương án mà vẫn gọi là A/B công bằng**.

## 9. Đo đúng trên Unity Player: kernel benchmark khác gameplay frame

### 9.1. Chuẩn benchmark tối thiểu

| Trường | Bắt buộc ghi | Ví dụ |
| --- | --- | --- |
| Unity version / scripting backend | Exact patch + Mono hay IL2CPP | `6000.3.x / IL2CPP` |
| Thiết bị/OS/CPU | Model và kiến trúc | `Windows x64, CPU mẫu` |
| Compiler C++ | MSVC/Clang/GCC và flags | `MSVC x64 /O2` |
| Plugin hash / ABI | Tên DLL, checksum, export version | `geometry_native.dll SHA-256 ...` |
| Workload | `N`, seed, center, distribution | `N=1..65536, seed=2026` |
| Số lần lặp/mẫu | 17 samples, repetitions theo `N` | Ghi vào log |
| Cấu hình máy | Mức tải nền, nguồn điện, thermal | Cắm sạc, tránh throttling |
| Kết quả | Median/P95 **µs/batch**, speedup | Tính từ log, không đoán |
| Kết quả đúng | Mọi điểm so theo tolerance | PASS/FAIL trước timing |

Chạy ít nhất ba lần độc lập, **đổi thứ tự phương án** để kiểm nhiễu nhiệt/cache và ghi kết quả theo build ID. Microbenchmark có thể tạo sai lệch do CPU turbo/thermal, JIT warmup, instruction cache, background tasks, process scheduling và cấp phát ở phần không đo. Tắt **Deep Profiling** khi đo thời gian micro; có thể dùng Profiler marker ở **ngoài** kernel để quan sát luồng tổng, rồi đo lại bản Release không instrument nặng.

**Profiler so với stopwatch:** `Stopwatch` đo thời gian một đoạn C# cụ thể; Unity Profiler trên **Development Build** giúp xem frame thread, GC/Jobs/Physics và spikes nhưng có overhead. Theo hướng dẫn Unity, đo trên **Player thiết bị đích** đáng tin hơn Editor Play Mode. Kết luận performance phát hành nên kiểm cả **Release Player** và Developer profiling data, không dựa vào một screenshot Profiler trong Editor.

### 9.2. Từ kernel sang đường dữ liệu thực

Trong game thật:

```text
GameObject/Transform[] positions
        │
        ▼
Gather: đọc transform.position và pack x/z vào float[]
        │
        ├──── C# SquaredBatchManaged ─────┐
        │                                 │
        └──── P/Invoke → C++ batch ───────┤
                                          ▼
                             Apply results to gameplay
                              (AI/VFX/spawn/selection)
                                          │
                                          ▼
                                  Frame time/GC/quality
```

Hai đường được so **trên cùng một tập điểm**, cùng chi phí gather/apply hoặc **cả hai** được đo end-to-end từ sau gather đến sau apply. Nếu bạn chỉ benchmark native kernel rồi bỏ ngoài `Transform.position` và viết kết quả lên GameObjects, số liệu **không trả lời** câu hỏi gameplay có nhanh hơn không.

**Ví dụ:** đo `gather=0,40 ms`, `apply=0,30 ms`, `C# kernel=0,15 ms`, `native batch=0,09 ms` (đều **giả định**, chưa chạy). Tổng C# là `0,40+0,15+0,30=0,85 ms`; tổng native là `0,40+0,09+0,30=0,79 ms`. Kernel native nhanh hơn `0,15/0,09≈1,67×`, nhưng toàn đường gameplay chỉ nhanh hơn `0,85/0,79≈1,076×` (~**7,1%**). Nếu ngưỡng quyết định yêu cầu cải thiện ít nhất 15% tổng thời gian, **không đủ lý do** thêm C++ dù kernel thắng.

### 9.3. Không bỏ qua cách làm ít phức tạp hơn

Trước khi đưa native plugin vào nhiều nền tảng, kiểm lần lượt:

1. **C# thuần + SoA/flat arrays**: tránh gọi `GetComponent`/`Transform.position` nhiều lần, pool buffers và bỏ `Mathf.Sqrt` khi không cần.
2. **C# Jobs + Burst** nếu project/platform hỗ trợ: Burst có thể vectorize/compile native code trên cấu trúc `NativeArray`/`IJobParallelFor`, mà không phải tự duy trì DLL/ABI cho mỗi OS.
3. **C++ batch** khi cần tái sử dụng thuật toán native hiện có, middleware riêng, vectorization/CPU instruction đặc biệt hoặc kernel nặng đủ để bù marshalling.
4. **GPU compute** chỉ khi khối lượng lớn, có đường dữ liệu GPU thích hợp và chi phí upload/readback được tính; không chuyển một phép tính bé sang GPU để “tăng tốc” mà bỏ qua transfer.

Với kernel khoảng cách bình phương hai phép nhân và một phép cộng, **C# có khả năng đã rất cạnh tranh**. Tối ưu đáng chọn là tối ưu **có số đo** và không làm tăng rủi ro build/QA một cách bất cân xứng.

## 10. Port sang Android, Linux, macOS và iOS: cùng thuật toán, không cùng binary

Trong Unity, **native plug-in là mã theo OS và CPU architecture**. Một Windows x64 DLL không chạy trên Android ARM64, iOS ARM64 hoặc Linux x64. `DllImport` chỉ khai báo cách liên kết; nó **không** tự biên dịch C++ hoặc đóng gói thư viện phù hợp cho mọi Player.

| Nền tảng | Binary/source thường dùng | Tên trong `DllImport` | Kiểm tra quan trọng |
| --- | --- | --- | --- |
| **Windows x64** | `geometry_native.dll` | `"geometry_native"` | PE x64, export C ABI, Plugin Inspector Editor/Standalone |
| **Linux x64** | `libgeometry_native.so` | `"geometry_native"` | ELF x64, dependencies/rpath, Linux player |
| **macOS** | `.bundle`/`.dylib` phù hợp Unity importer | `"geometry_native"` cho dynamic | macOS architecture, code signing/entitlements nếu áp dụng |
| **Android ARM64** | `libgeometry_native.so` build bằng NDK | `"geometry_native"` | CPU architecture, ABI arm64-v8a, page size/alignment theo target |
| **iOS ARM64** | C/C++ source hoặc static library linked vào Player | thường `"__Internal"` | IL2CPP/linking, symbol export và signing |
| **Web** | Một workflow riêng cho native/static code với IL2CPP, hoặc dùng C# | **Không** dùng Windows DLL | Web build/import/linking và browser sandbox |

Unity 6 hỗ trợ **binary native plug-ins** cho các OS tương ứng; với **C++ source plug-ins**, Unity có thể link source vào Player IL2CPP nhưng **không** compile source plug-in thành DLL để dùng trong Editor Play Mode. Vì vậy không dùng `[DllImport("__Internal")]` trên Editor Windows rồi cho rằng Unity đã link C++ source ở đó.

### 10.1. Ví dụ build Linux (mở rộng)

```bash
# Trên máy Linux x64 có trình biên dịch C++ tương ứng:
g++ -std=c++17 -O3 -fPIC -shared \
  -o libgeometry_native.so geometry_native.cpp
```

Đưa `libgeometry_native.so` vào thư mục plugin cho Linux, chọn **Linux x64** trong Plugin Inspector. Nếu .so phụ thuộc thư viện native khác, phải cấu hình runtime library search path/`rpath` hoặc đóng gói dependencies thích hợp; chạy bằng Player test thay vì chỉ xem file tồn tại.

### 10.2. Android và iOS không nên lạm dụng `#if`

Ở Android, biên dịch C++ thành `libgeometry_native.so` bằng **Android NDK** cho đúng ABI, đặt vào project và cấu hình Android + CPU trong Plugin Inspector. Trong managed wrapper, phần `DllImport("geometry_native")` có thể được bật khi `UNITY_ANDROID`, **sau khi** có binary tương ứng. Không mở cờ Android trong ví dụ Windows trước lúc thư viện Android thực sự sẵn sàng.

Ở iOS với plugin **linked vào Player**, theo tài liệu Unity dùng `[DllImport("__Internal")]` và C linkage `extern "C"`. Đồng thời cần bảo đảm file C++/static library được thêm vào Xcode build và đúng kiến trúc. Ví dụ mẫu wrapper Windows sẽ phải được **thay bằng một lớp conditional compilation có hai tên thư viện**, kiểm cả iOS Player build thực, không chỉ Editor.

```csharp
// HÌNH THỨC lựa chọn tên thư viện cho một wrapper đã hỗ trợ iOS:
#if UNITY_IOS && !UNITY_EDITOR
    private const string NativeLibrary = "__Internal";
#else
    private const string NativeLibrary = "geometry_native";
#endif
// [DllImport(NativeLibrary, CallingConvention = CallingConvention.Cdecl)]
// chỉ hoạt động trên platform đã import/link đúng plugin.
```

**Đừng trộn hai chiến lược**: trên desktop dynamic DLL dùng tên thư viện, còn iOS static/source-linked dùng `__Internal`. Sau khi port, kiểm target CPU, coding convention, ABI symbols và đầy đủ dependencies trong bản **Release/IL2CPP**. Với Android mới có cấu hình **16 KB memory pages** trên một số thiết bị, native libraries còn cần tương thích alignment/toolchain theo yêu cầu nền tảng; kiểm tài liệu Unity và Android của **bản Editor/NDK bạn đang phát hành**, không chỉ smoke test trên emulator cũ.

### 10.3. C# fallback: thất bại khi bench, có chiến lược khi gameplay thật

Nếu game chỉ dùng native như tối ưu tùy chọn, có thể chọn C# thuần khi plugin **không hỗ trợ platform**. Nhưng lúc **đánh giá native** phải nói rõ:

- `nativeAvailable=false` → **N/A, không thể so**, tuyệt đối không lấy thời gian fallback và gắn nhãn C++.
- Nếu release **bắt buộc** có plugin, thiếu DLL/symbol → **build/release gate FAIL**, không âm thầm fallback rồi phát hành sai cấu hình.
- Nếu native chỉ tối ưu, fallback C# phải trả **cùng kết quả** và được kiểm performance riêng. Một lỗi native như access violation **không luôn bắt được** để fallback an toàn.

## 11. Bài đo minh họa: tính ngưỡng hòa vốn, không bịa benchmark

Để hiểu tại sao **batch size** quan trọng, giả định một mô hình chi phí (toàn bộ số liệu **do bài đặt, không đo từ Unity**):

| Đại lượng giả định | Giá trị | Đơn vị |
| --- | ---: | --- |
| `T_CSharpPoint` | 0,020 | µs/điểm |
| `T_nativePoint` | 0,010 | µs/điểm |
| `T_marshalPoint` | 0,004 | µs/điểm |
| `T_call` | 0,800 | µs/lần P/Invoke |

Khi đó:

\[
T_{C\#}(N)=0{,}020N,\qquad
T_{\mathrm{batch}}(N)=0{,}800+0{,}014N.
\]

Với cách C++ **gọi từng điểm** và bỏ qua chi phí chuẩn bị dữ liệu khác:

\[
T_{\mathrm{scalar}}(N)=N(0{,}800+0{,}010)=0{,}810N.
\]

| Số điểm `N` | C# thuần (µs/lô) | C++ theo lô (µs/lô) | C++ gọi từng điểm (µs/lô) | Nhận xét theo giả định |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0,020 | 0,814 | 0,810 | Overhead native chi phối |
| 64 | 1,280 | 1,696 | 51,840 | C# tốt hơn native batch |
| 256 | 5,120 | 4,384 | 207,360 | Native batch bắt đầu có lợi |
| 1.024 | 20,480 | 15,136 | 829,440 | Native batch thắng trong mô hình |
| 8.192 | 163,840 | 115,488 | 6.635,520 | Per-point P/Invoke rất bất lợi |

**Ngưỡng hòa vốn**:

\[
0{,}020N=0{,}800+0{,}014N
\Rightarrow 0{,}006N=0{,}800
\Rightarrow N\approx133{,}33.
\]

Với **giả định này**, native batch dự đoán nhanh hơn khi `N>=134`. Đây **không phải** ngưỡng áp dụng cho Unity hay cho CPU cụ thể; latency thật không đơn giản là tuyến tính trên mọi `N` vì cache, vectorization, pinning/copying, JIT/IL2CPP, khả năng branch prediction và thermal.

### 11.1. Phân biệt ba phát biểu

- **“Kernel C++ nhanh hơn”:** chỉ nói về `T_batch` vs `T_CSharp` trong phép đo kernel.
- **“Gameplay nhanh hơn”:** phải tính cả `T_gather + T_kernel + T_apply` và frame scheduling.
- **“Đáng thay bằng C++”:** phải cộng thêm khả năng build/import/test/maintain ở mọi platform, độ phức tạp dữ liệu, crash/ABI risk, nhu cầu code reuse và các giải pháp C# Jobs/Burst.

Một khoản tiết kiệm **20 µs** nếu chỉ chạy một lần mỗi giây có thể vô nghĩa so với chi phí bảo trì; tiết kiệm **1,5 ms trên main thread ở mỗi frame** lại rất đáng quan tâm nếu được đo đúng trong game thật.

### 11.2. Cách ghi quyết định

```text
Experiment: GEO-BATCH-01 (dữ liệu bên dưới là cấu trúc mẫu)
Unity:       exact 6000.x patch + backend Mono/IL2CPP
Player:      Release Windows x64 / model CPU / OS build
Plugin:      geometry_native.dll hash + compiler /O2
Dataset:     N=1,8,64,256,4096,65536; seed=2026
Validation:  all outputs equal within eps_abs/eps_rel
Metrics:     median_us/batch, p95_us/batch, GC alloc,
             gameplay gather_ms, compute_ms, apply_ms
Outcome:     Native faster / Equal / C# faster / N/A
Decision:    Keep C# / Try Burst / Adopt C++ batch
             (ghi rationale và platform coverage)
```

**Nếu chưa chạy benchmark:** ghi `NOT MEASURED`, không điền các số ở bảng giả định làm kết quả thiết bị. Có thể lưu CSV/log từ Player sau khi test, nhưng source data phải có **build ID, SHA hoặc profile** để kết quả không bị lấy nhầm giữa các bản.

## 12. Lab MiniRunner: quyết định bằng số đo

### 12.1. Chuẩn bị

1. Chọn một project Unity 6 có scene `GeometryBenchmark.unity`, target **Standalone Windows x64**, xác định rõ Mono hay IL2CPP.
2. Biên dịch `geometry_native.cpp` bằng MSVC x64 **Release optimized** và import `geometry_native.dll` vào `Assets/Plugins/x86_64`.
3. Kiểm Plugin Inspector: tương thích Editor Windows và Player Windows x64, không chọn Android/iOS nếu chưa có binary.
4. Tạo ba C# files được nêu trong bài: `GeometryKernels.cs`, `NativeGeometry.cs`, `GeometryBatchBenchmark.cs`.
5. Chạy EditMode tests `GeometryKernelsTests`; dùng `TryProbe` và so **mọi phần tử** batch/scalar vs managed trước khi đo.
6. Build Windows x64 **Player**, chạy benchmark riêng với data/seed cố định, không bật Deep Profiling; thu log median/P95 cho từng `N`.
7. Thay thứ tự đo giữa các chạy (C# → native, native → C#), quan sát chênh lệch khi machine nóng/cold; phân biệt **nhiễu** và xu hướng ổn định.
8. Đặt một scene gameplay thực có `EnemyManager` đọc vị trí `N` GameObjects, đóng gói input và áp output; đo **gather+kernel+apply** cho cả đường C# và native, không so kernel với full gameplay.
9. Nếu native nhanh rõ ở kernel nhưng tổng game không cải thiện đáng kể, thử **C# Jobs + Burst** hoặc tối ưu gather/apply trước khi quyết định port native.
10. Ghi quyết định có điều kiện, ví dụ: “giữ C# cho `N<=256`; chỉ dùng native batch ở workload lớn và platform đã được QA” **nếu số đo thật chứng minh**. Không áp quyết định của ví dụ giả định cho mọi máy.

### 12.2. Ma trận kiểm thử 20 ca

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **N01** | C++ DLL được biên dịch x64 và import | `TryProbe` PASS, đúng export |
| **N02** | DLL không có trong project | Báo `DllNotFoundException`, không báo native PASS |
| **N03** | DLL có nhưng tên export bị mangle | Phát hiện `EntryPointNotFoundException`; kiểm `extern "C"` |
| **N04** | DLL sai x86/x64 | Fail có giải thích architecture/loader, không chạy Player crash âm thầm |
| **N05** | Dữ liệu tay 4 điểm | Output `[0,8,25,9]` trên C# và native |
| **N06** | `N=0` | Không ghi output, hành vi được quy định |
| **N07** | Input thiếu `2*N` floats | Managed wrapper throw trước native |
| **N08** | Output thiếu `N` floats | Managed wrapper throw trước native |
| **N09** | `count<0` hoặc quá lớn | Reject, không overrun |
| **N10** | Dữ liệu gồm điểm trùng tâm | `d²=0`, không `NaN` |
| **N11** | Một điểm ở biên radius r | `d²=r²`; quy tắc inclusive |
| **N12** | Nhiều điểm ngẫu nhiên với seed cố định | Mọi kết quả nằm trong tolerance |
| **N13** | C++ code được thay trong Editor đã load DLL | Restart Editor rồi kiểm version DLL mới |
| **N14** | `N=1,8,64,256` | Có timings micro/batch và correctness |
| **N15** | `N=4096,65536` | Đo C# và C++ batch, scalar ghi N/A |
| **N16** | Microbenchmark alloc mảng trong timed loop | Test setup **FAIL**, sửa tạo buffers trước |
| **N17** | So data khác nhau giữa C# và C++ | Test setup **FAIL**, sử dụng một input |
| **N18** | Chỉ có Editor Play Mode result | Chưa đủ để quyết định phát hành; đo Player target |
| **N19** | Gameplay gather/apply tốn phần lớn frame | Báo kernel gain và end-to-end gain riêng |
| **N20** | Test trên Android mà chỉ có DLL Windows | **N/A/unavailable**, phải port .so trước, không giả native PASS |

**Giới hạn của ma trận:** N06–N12 kiểm correctness của thuật toán/buffers; chúng không chứng minh thread safety cho lời gọi native bất đồng bộ hoặc an toàn với pointer được giữ qua frame. Những kịch bản đó cần ABI/lifetime contract và bộ test riêng.

### 12.3. Release gate nếu quyết định dùng plugin

- **Correctness PASS** trên mỗi nền tảng được hỗ trợ, cả test nhỏ và dữ liệu lớn.
- Không có **access violation**/crash khi Player load plugin, scene unload/reload hoặc khi có concurrency thực tế.
- Native DLL/.so/bundle nằm đúng **CPU/OS**, phiên bản native đi kèm build ID/commit tương ứng; kiểm signing và supply-chain.
- Kernel và tổng gameplay có **lợi ích đo được ổn định**, không chỉ một run ngẫu nhiên.
- Không phát sinh GC/copy lớn ngoài ý muốn; Profiler không có hitch mới.
- Có managed fallback hoặc đường chặn release phù hợp **chính sách sản phẩm**, không phát hành im lặng khi plugin bắt buộc bị thiếu.

## 13. Bài tập tự kiểm tra và tính toán

### Đề bài

1. Với tâm `C=(1,2)` và các điểm `(1,2)`, `(3,4)`, `(-2,6)`, hãy tính bình phương khoảng cách. Mảng interleaved có độ dài bao nhiêu và `count` bằng bao nhiêu?
2. Game xét bán kính `r=5`. Một điểm có `d²=24`, điểm khác `d²=26`. Điểm nào nằm trong vùng? Có cần `Sqrt` không?
3. Một vòng `Update` xử lý 8.192 điểm. Với native **scalar**, có bao nhiêu lần P/Invoke mỗi frame? Với native batch, có bao nhiêu lần?
4. Nếu `pointsXZ.Length=200`, `output.Length=100`, số điểm tối đa có thể truyền đúng là bao nhiêu? Vì sao `count=200` nguy hiểm?
5. Theo mô hình giả định ở mục 11, tính `T_CSharp` và `T_batch` khi `N=64`. Cách nào nhanh hơn? Chênh bao nhiêu µs?
6. Cũng theo mô hình đó, tìm ngưỡng `N` nguyên nhỏ nhất để native batch nhanh hơn C# (không bằng nhau).
7. Với `N=1024`, mô hình cho `T_CSharp=20,480 µs` và `T_native=15,136 µs`. Tính speedup `T_CSharp/T_native` và phần trăm giảm thời gian kernel.
8. Giả sử trên **Player thực tế** đo kernel C# `0,15 ms`, native `0,09 ms`; gather `0,40 ms`, apply `0,30 ms` cho cả hai. Tính hai tổng và phần trăm giảm thời gian end-to-end.
9. Một benchmark C# cấp phát `new float[4096]` trong mỗi lần gọi nhưng C++ dùng buffer tái sử dụng. Kết quả có dùng để kết luận native thắng không? Hãy đề xuất cách sửa.
10. C++ xuất `GeoSquaredBatch` có `extern "C"`, DLL Windows x64, nhưng C# báo `DllNotFoundException`. Có chắc là thiếu `extern "C"` không? Nêu ít nhất ba nguyên nhân có thể.
11. Một game chạy Editor Windows ổn, Android ARM64 crash khi dùng `geometry_native.dll`. Vì sao không thể sử dụng DLL Windows? Cần thay những gì?
12. Một phương án C++ batch nhanh hơn C# **50% trong kernel**, nhưng đường gather/apply tiêu tốn **95% frame budget** của hệ thống đó. Có nên vội ship native? Những phép đo và lựa chọn khác cần cân nhắc?

### Tự đối chiếu

- **1:** `[0,8,25]`; `3` điểm → mảng interleaved dài `2×3=6` floats, `count=3`. Không dùng mảng có 6 float rồi truyền `count=6`.
- **2:** `r²=25`; điểm có `24<=25` nằm trong, `26>25` ở ngoài. Không cần `sqrt`.
- **3:** C++ scalar: **8.192 lần/frame**; C++ batch: **1 lần/frame** nếu gom tất cả vào một batch.
- **4:** Tối đa `min(200/2,100)=100` điểm. Với `count=200`, native có thể đọc 400 floats khi chỉ có 200, dẫn tới out-of-bounds/memory corruption.
- **5:** `T_CSharp=0,020×64=1,280 µs`; `T_batch=0,800+0,014×64=1,696 µs`. C# nhanh hơn **0,416 µs/lô** theo giả định.
- **6:** `0,020N>0,800+0,014N ⇒ N>133,333...`. Số nguyên nhỏ nhất **134** điểm, nhưng chỉ cho mô hình giả định.
- **7:** Speedup `20,480/15,136≈1,353×`; giảm thời gian `(20,480−15,136)/20,480×100≈26,09%`.
- **8:** C# `0,40+0,15+0,30=0,85 ms`; C++ `0,40+0,09+0,30=0,79 ms`. Tiết kiệm `0,06 ms`, giảm `0,06/0,85×100≈7,06%`, không phải 40% end-to-end.
- **9:** **Không**, benchmark đã so thêm GC/allocator chỉ ở C#. Sửa bằng cùng input, cấp phát/pool trước timing và sử dụng output buffer riêng tái dùng.
- **10:** **Không**. `DllNotFoundException` có thể do DLL chưa được import đúng, sai đường dẫn/Plugin Inspector target, dependency hệ thống của DLL bị thiếu hoặc loader không thể load đúng architecture. `extern "C"` thiếu thường dẫn tới **EntryPointNotFoundException** nếu DLL vẫn load được nhưng symbol sai.
- **11:** Windows DLL là PE x64; Android cần thư viện `.so` build bằng NDK cho ABI `arm64-v8a`, import đúng CPU/OS, sửa managed platform guard `UNITY_ANDROID`, test Player IL2CPP và alignment/toolchain theo Android target.
- **12:** **Chưa đủ để quyết định**. Đo gather+kernel+apply theo frame/P95, GC, thiết bị đích; cân nhắc SoA/buffer reuse, C# Jobs+Burst, giảm đọc Transform, pooling, rồi mới cân nhắc chi phí DLL cross-platform.

## 14. Troubleshooting — lỗi có thể bị nhầm là “C++ chậm”

| Triệu chứng | Khả năng gốc | Cách kiểm/khắc phục |
| --- | --- | --- |
| `DllNotFoundException` | DLL thiếu, plugin import target sai hoặc native dependency thiếu | Kiểm binary, Plugin Inspector, load dependencies |
| `EntryPointNotFoundException` | Export name sai, thiếu `extern "C"`/dllexport | `dumpbin /exports`, sửa ABI và build lại |
| `BadImageFormatException` | X86/x64 hoặc định dạng DLL không khớp | Cài đúng architecture; restart Editor |
| Player crash không catch được | Native out-of-bounds, use-after-free, ABI/calling convention sai | Validate count/length, native debugger/ASan, kiểm ABI |
| DLL sửa rồi nhưng Editor vẫn gọi mã cũ | Native plugin đã load, Editor không unload | Restart Editor sau khi đổi plugin |
| C++ per-point tệ hơn hàng trăm lần | Hàng nghìn lời gọi P/Invoke | Gom input và dùng batch |
| C++ batch chậm hơn với `N=1` | Fixed overhead chi phối | Giữ C# cho lô nhỏ hoặc gom nhiều điểm |
| Tốc độ native biến động mạnh | CPU scheduling, nhiệt, cache, GC, timer noise | Warm-up, nhiều samples/runs, median/P95, stable environment |
| C++ trả kết quả lệch lớn | Nhầm interleaved x/z, `count` hoặc center space | Unit test 4 điểm và toàn bộ output |
| Một vài float khác bit | FMA/optimizer/rounding | Tolerance tuyệt đối+tương đối, không che NaN |
| Kernel nhanh nhưng gameplay không nhanh | Gather/apply/engine physics/render chi phối | Đo end-to-end, giảm GetComponent/Transform reads |
| Kết quả nhanh trong Editor nhưng Player chậm | Backend Mono/IL2CPP và Editor overhead khác | Build/đo target release thật |
| Native trên Android không load | Dùng .dll Windows, sai `arm64-v8a`/plugin settings | Compile NDK .so và chọn CPU chính xác |
| Build iOS có undefined symbols | `__Internal`/static linking/export không đúng | Kiểm Xcode project và C ABI |
| C++ dùng flags AVX2 rồi crash CPU cũ | Native binary chứa instruction không hỗ trợ | Build baseline ISA hoặc CPU dispatch đã kiểm |
| Mảng `float[]` phát sinh copy bất ngờ | Backend marshalling không như giả định | Profile managed/native overhead, thử NativeArray/pointer với ownership rõ |
| Port code dễ vào C# nhưng ABI không ổn | Native giữ pointer sau lời gọi hoặc sai lifetime | Synchronous call contract; pin/copy nếu async và release đúng |
| benchmark DLL không có mà vẫn báo speedup | Fallback C# được gắn nhãn native | Đặt Native=N/A, fail gate nếu bắt buộc |
| Dùng GPU compute nhưng chậm hơn | Upload/readback chi phối | Đo cả transfer, lựa chọn workload phù hợp |

## 15. Tổng kết và nguồn Unity chính thức

Để **chọn một phép tính hình học theo lô và so chi phí C++ với C# thuần**:

1. Chọn kernel **độc lập, đo được, không cần UnityEngine trong native**: bình phương khoảng cách `N` điểm tới một tâm trên XZ.
2. Khóa **hợp đồng dữ liệu**: `float[]` interleaved, count là số điểm, output preallocated; C++ C ABI, không giữ pointer.
3. Tạo **C# baseline công bằng** và cả hai phương án C++ **scalar vs batch**: `N` P/Invoke khác hẳn **1** P/Invoke.
4. **Correctness PASS trước benchmark**: test input tay, mọi phần tử output, edge cases và tolerance số học.
5. Đo **Release Player trên thiết bị đích**, đủ lô nhỏ/lớn, warm-up và median/P95; ghi backend, compiler, seed, build/plugin hash.
6. **Không kết luận từ microkernel**: tính gather+compute+apply và phần ngân sách frame thực được tiết kiệm.
7. So với **C# Jobs + Burst** và chi phí shipping native library cho Windows/Android/iOS trước khi lựa chọn.
8. Khi không có DLL phù hợp, báo **native unavailable** thay vì ghi kết quả fallback như C++.

### Tài liệu chính thức tham khảo

- [Unity 6 — Introduction to native plug-ins: C ABI, P/Invoke, marshalling](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/plug-ins/native/overview)
- [Unity 6 — Native plug-ins overview and calling from C#](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/plug-ins/native)
- [Unity 6 — Building plug-ins for desktop platforms](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/plug-ins/for-desktop)
- [Unity 6 — Plugin Inspector: OS/CPU platform selection](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/plug-ins/plug-in-inspector)
- [Unity 6 — Pass data between managed and unmanaged code](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/plug-ins/native/pass-data)
- [Unity 6 — Native plug-ins for iOS](https://docs.unity.com/en-us/engine/6000.3/manual/platform-specific/iphone/ios-developing/plugins-for-ios)
- [Unity 6 — Native plug-ins on Android and CPU architecture](https://docs.unity.com/en-us/engine/6000.6/manual/platform-specific/android/developing/plugins-for/plugin-types/native-plugins/import)
- [Unity 6 — Android requirements and 16 KB native library page support](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/android/introducing/requirements-and-compatibility)
- [Unity 6 — Profiling applications on the target Player](https://docs.unity.cn/6000.0/Documentation/Manual/profiler-profiling-applications.html)
- [Unity — C# and DOTS-specific performance, including Burst](https://learn.unity.com/article/c-and-dots-specific-performance-tips)
