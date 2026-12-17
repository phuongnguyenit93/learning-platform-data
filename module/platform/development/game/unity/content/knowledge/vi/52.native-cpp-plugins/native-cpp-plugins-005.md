# Chuyển kết quả từ luồng nền về luồng chính trước khi cập nhật GameObject

Một trò chơi Unity dùng plugin C++ để tính toán hướng di chuyển, xử lý dữ liệu cảm biến hoặc chuẩn bị kết quả mô phỏng trên luồng nền. Khi phép tính xong, lập trình viên muốn thay đổi vị trí của `GameObject` trong scene. Cách gọi thẳng `transform.position = ...` từ callback/luồng C++ dễ gây lỗi thread-safety, crash hoặc trạng thái chỉ hỏng ở bản IL2CPP trên thiết bị. Chuyển hết phép tính về `Update` có thể tránh race nhưng lại gây giật frame.

Hướng xử lý là **tách nơi tạo kết quả và nơi áp dụng kết quả**. Plugin native chỉ tính toán trên dữ liệu thuần và đưa kết quả vào **hàng đợi thread-safe**; `MonoBehaviour` lấy tối đa một số kết quả trong `Update` ở **Unity main thread**, kiểm tra vòng đời và độ mới, rồi mới cập nhật GameObject. Mục tiêu là không chặn luồng chính vì phép tính nặng, không sử dụng Unity API sai thread và không để callback sống lâu hơn đối tượng nhận kết quả.

Bài thuộc chương **Plugin C++ cho Unity**, module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject/prefab, viết hành vi bằng C#/MonoBehaviour, tích hợp vật lý, đồ họa, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ví dụ tập trung vào **native C++ plugin + C# P/Invoke + Unity lifecycle**; các phép tính trong ví dụ là hình học đơn giản để làm rõ đường truyền dữ liệu, **không phải ví dụ chứng minh native thread nhanh hơn C#**.

> **Phạm vi phiên bản và nền tảng:** Tên mục Plugin Import Settings, khả năng tải DLL/dylib/.so, compiler/ABI và cấu hình IL2CPP phụ thuộc Unity version cùng target platform. Android/iOS có quy định đóng gói native khác nhau; iOS thường liên kết plugin tĩnh và dùng `__Internal`. WebGL không được mặc định hỗ trợ cùng mô hình native `std::thread`; phải kiểm tra build/threading và quyền môi trường. Các đoạn mã không được biên dịch hoặc chạy thật trong bài viết; thực hiện smoke/stress test trên Player build trước khi phát hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Nêu chính xác vì sao **UnityEngine Object API không được gọi tùy tiện từ native/managed worker threads**.
2. Phân biệt **main thread**, C++ `std::thread`, `Task.Run`, Unity Jobs và callback bất đồng bộ.
3. Thiết kế **contract C ABI** truyền dữ liệu blittable giữa C++ và C#.
4. Dùng `std::mutex`, `std::condition_variable` và **bounded queue** để đồng bộ request/result.
5. Tạo worker bằng plugin native, gửi công việc không chặn main thread và lấy kết quả bằng **polling**.
6. Gọi P/Invoke từ `MonoBehaviour.Update` và **chỉ ở đó áp dụng kết quả lên GameObject**.
7. Bảo vệ **request ID, owner, lifecycle và generation** để loại kết quả của đối tượng đã chết hoặc yêu cầu đã cũ.
8. Dừng/join worker đúng thứ tự, tránh **use-after-free, deadlock và leak** khi unload scene, tắt Play Mode hoặc domain reload.
9. Biết khi nào dùng **callback từ C++ sang C#** và vì sao callback phải enqueue, không đụng UnityEngine trực tiếp.
10. Kiểm định ABI/architecture, DllImport/`__Internal`, IL2CPP/AOT và plugin import theo target.
11. Đo **latency, queue depth, thời gian poll/apply, p95 frame time** và kiểm tra contention.
12. Xây một bài thử gồm scene unload giữa tính toán, nhiều request, callback muộn và bản Player release.

## 2. Vấn đề gốc: hai loại luồng, một scene graph

Unity quản lý phần lớn GameObject, Transform, Component, scene, Animator, UI, Camera và Physics API theo vòng đời trên **main thread**. Dù C++ tính ra được một vị trí hợp lệ, vị trí đó **chưa phải là lệnh hợp lệ để worker tự sửa scene**.

| Công việc | Nên thực hiện ở đâu? | Lý do |
| --- | --- | --- |
| Đọc `transform.position` / `GetComponent` | Unity main thread | Truy cập UnityEngine scene objects |
| Chụp dữ liệu position/velocity thành struct | Main thread | Tạo snapshot nhất quán |
| Thuần toán học trên float/array | Native worker thread | Không phụ thuộc UnityEngine API |
| Ghi result vào thread-safe queue | Native worker | Không cần scene object |
| Lấy kết quả từ queue | Main thread trong `Update` | Bước chuyển luồng rõ ràng |
| Áp `Transform`, `CharacterController.Move` | Main thread tại pha phù hợp | Unity API và gameplay ownership |
| `Rigidbody.MovePosition` | Main thread ở `FixedUpdate` theo physics policy | Tương thích physics simulation |
| Tạo/destroy GameObject, load scene, cập nhật UI | Main thread | Vòng đời engine |
| Đóng native worker/handle | Owner kiểm soát từ main thread | Dọn tài nguyên và chặn kết quả muộn |

**Không được lập luận “C++ worker là native nên được phép sửa Transform”**. Unity engine không trở thành thread-safe chỉ vì lời gọi xuất phát từ C++.

### Sai lầm phổ biến

~~~csharp
// KHÔNG làm:
// Một native background callback gọi managed delegate này
// trên chính luồng worker rồi truy cập UnityEngine Transform.
void OnNativeResult(float x, float z)
{
    transform.position = new Vector3(x, 0f, z);
}
~~~

Callback native chạy trên worker **không tự chuyển sang main thread**. Thậm chí nếu callback đi vào C# thành công, nó vẫn ở thread gọi callback trừ khi bạn chủ động dispatch.

## 3. Kiến trúc an toàn: snapshot → native queue → main thread

~~~mermaid
flowchart LR
    A[Unity Update: đọc snapshot Transform] --> B[C ABI Native_Request]
    B --> C[Native request queue: mutex]
    C --> D[C++ worker: tính toán thuần]
    D --> E[Native result queue: mutex]
    E --> F[Unity Update: Native_TryPop]
    F --> G{Còn đúng owner/request?}
    G -- Có --> H[Main thread: áp dụng GameObject]
    G -- Không --> I[Drop stale result + metric]
~~~

Bốn nguyên tắc quan trọng:

1. **Snapshot, không đưa Unity object qua boundary:** gửi float/ID thuần, không truyền `GameObject`, `Transform` hay con trỏ managed object vào worker.
2. **C ABI rõ:** dùng kiểu kích thước xác định, layout struct cố định, ownership minh bạch.
3. **Queue có giới hạn:** không để requests/results tăng vô hạn nếu main thread chậm hoặc worker không kịp.
4. **Apply theo chủ sở hữu:** chỉ MonoBehaviour/handler còn hợp lệ mới áp result; không tìm object bất kỳ theo tag để “cứu” result.

### Tại sao chọn polling?

- Main thread quyết định **lúc nào và tối đa bao nhiêu kết quả** được áp dụng.
- Worker không giữ delegate hay managed object, giảm rủi ro khi domain reload/despawn.
- Dễ gắn profiler markers và giới hạn ngân sách mỗi frame.
- Có thể không cần native→managed reverse P/Invoke callbacks, vốn phức tạp hơn trên IL2CPP/AOT.

Nhược điểm: kết quả có thể chờ tới frame tiếp theo; phải đo request-to-apply latency. Với gameplay thời gian thực, đây thường là đánh đổi hợp lý nếu không cần phản ứng từng microsecond.

## 4. Ví dụ thực hành: C++ tính hướng đi, Unity áp dụng

Giả sử một NPC trong scene có `Target` và `NativeSteeringFollower`. Unity đọc tọa độ hiện tại và tọa độ đích trên main thread. Native worker tính **hướng XZ chuẩn hóa** rồi đẩy vào result queue. Unity đọc kết quả trong `Update`, kiểm request ID, sau đó di chuyển NPC.

| Giá trị | Quy ước |
| --- | --- |
| Tọa độ snapshot | `fromX, fromZ, goalX, goalZ` kiểu `float` |
| Action native | Tính `(goal − from).normalized` trên mặt phẳng XZ |
| Result | `requestId, directionX, directionZ, status` |
| Request ID | `uint64_t` C++ / `ulong` C# |
| Trạng thái tính toán | `status = 0` hợp lệ, `status = 1` đã ở goal |
| Hàng đợi | Pending tối đa 256, Completed tối đa 256 |
| Tần suất gửi | Ví dụ 10 lần/giây, chỉ một job outstanding |
| Apply | `Update`, main thread |
| Khi kết thúc scene | Dừng gửi, join native worker, giải phóng handle |

**Phép normalize hai số float quá nhỏ để biện minh overhead native thread** trong ứng dụng thực tế. Mục đích của phép toán là kiểm pipeline truyền dữ liệu. Thay bằng path scoring, xử lý ảnh, codec, thuật toán native hoặc phân tích số liệu **khi chúng thật sự không cần Unity API**, và dùng Profiler để quyết định.

## 5. Hợp đồng nhị phân giữa C++ và C#

`P/Invoke` trên C# cần một **C ABI** được export bởi native plugin. Tránh đưa `std::string`, `std::vector`, `std::function`, C++ class hoặc exceptions trực tiếp qua boundary.

### NativeWork.h

~~~cpp
#pragma once
#include <cstdint>
#include <cstddef>

#if defined(_WIN32)
    #define NATIVE_API extern "C" __declspec(dllexport)
#else
    #define NATIVE_API extern "C" __attribute__((visibility("default")))
#endif

// Dữ liệu đơn giản có layout để marshaling.
struct NativeResult
{
    std::uint64_t requestId;  // Offset 0
    float directionX;        // Offset 8
    float directionZ;        // Offset 12
    std::int32_t status;     // Offset 16
    // Tail padding đến sizeof = 24 trên ABI minh họa.
};

static_assert(offsetof(NativeResult, requestId) == 0,
              "Unexpected requestId offset");
static_assert(offsetof(NativeResult, directionX) == 8,
              "Unexpected X offset");
static_assert(offsetof(NativeResult, directionZ) == 12,
              "Unexpected Z offset");
static_assert(offsetof(NativeResult, status) == 16,
              "Unexpected status offset");
static_assert(sizeof(NativeResult) == 24,
              "NativeResult must match C# layout");

// Opaque handle: C# chỉ giữ IntPtr, không truy cập Context.
NATIVE_API void* Native_Create() noexcept;

// Trả 1 nếu đã enqueue, -1 nếu handle/args lỗi,
// -2 nếu request queue đầy hoặc Context đang dừng.
NATIVE_API std::int32_t Native_Request(
    void* handle,
    std::uint64_t requestId,
    float fromX, float fromZ,
    float goalX, float goalZ) noexcept;

// Trả 1 nếu nhận một result, 0 nếu chưa có,
// -1 nếu handle hoặc output pointer không hợp lệ.
NATIVE_API std::int32_t Native_TryPop(
    void* handle,
    NativeResult* outResult) noexcept;

// Chỉ gọi sau khi owner ngừng mọi request/poll.
// Hàm có thể đợi worker hoàn tất nên KHÔNG gọi mỗi frame.
NATIVE_API void Native_Destroy(void* handle) noexcept;
~~~

### Cần thống nhất những gì?

| Chủ đề | C++ | C# |
| --- | --- | --- |
| ID | `std::uint64_t` | `ulong` |
| Real scalar | `float` 32-bit | `float` / `Single` |
| Status | `std::int32_t` | `int` |
| Opaque context | `void*` | `IntPtr` |
| Result layout | Các offset cố định, size 24 theo ABI | `StructLayout(LayoutKind.Sequential, Pack=8)`, verify size/offset |
| Bool | Không đưa `bool` vào struct ABI | Tránh mặc định marshaling native bool |
| String/array | Không có trong API mẫu | Nếu thêm, phải nêu encoding/length/owner |
| Errors | Return code, không ném C++ exception qua ABI | Phân loại mã lỗi tại wrapper |
| Thread | Worker xử lý C++ thuần | P/Invoke poll từ Unity main thread |

**ABI là hợp đồng thật:** cấu trúc `NativeResult` phải được kiểm size/offset trên từng architecture/compiler target. Các `static_assert` khiến build native thất bại rõ ràng nếu layout không khớp. Unity C# cũng nên kiểm `Marshal.SizeOf<NativeResult>() == 24` trước khi gọi.

### Lưu ý với struct padding

Giá trị `sizeof == 24` giả định cách căn chỉnh 8 byte được áp dụng cho `uint64_t` trên kiến trúc/compiler dùng ở đây. C++ `static_assert` sẽ chặn ABI khác. Không “chữa” mismatch bằng cách sửa Pack tùy tiện trên C# mà không kiểm đủ offsets và data alignment.

## 6. C++ worker: lock dữ liệu, không lock khi tính

Native Context giữ hai hàng đợi và một worker thread. Luồng chính chỉ gọi API `Native_Request` / `Native_TryPop` với thao tác cực ngắn. Worker lấy request, thả mutex, tính kết quả rồi enqueue.

### NativeWork.cpp — phần định nghĩa Context

~~~cpp
#include "NativeWork.h"
#include <atomic>
#include <cmath>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <new>
#include <thread>
#include <utility>

namespace
{
constexpr std::size_t kMaxPending = 256;
constexpr std::size_t kMaxCompleted = 256;

struct Request
{
    std::uint64_t requestId;
    float fromX;
    float fromZ;
    float goalX;
    float goalZ;
};

struct Context
{
    std::mutex mutex;
    std::condition_variable cv;
    std::deque<Request> pending;
    std::deque<NativeResult> completed;
    bool stopping = false;   // Protected by mutex.
    std::thread worker;
};

NativeResult Compute(const Request& request)
{
    float dx = request.goalX - request.fromX;
    float dz = request.goalZ - request.fromZ;
    float lengthSq = dx * dx + dz * dz;

    NativeResult result{};
    result.requestId = request.requestId;

    // Float hữu hạn ở input vẫn có thể overflow khi trừ
    // hoặc bình phương tọa độ rất lớn.
    if (!std::isfinite(dx) ||
        !std::isfinite(dz) ||
        !std::isfinite(lengthSq))
    {
        result.status = -3; // Invalid numeric computation.
        return result;
    }

    if (lengthSq <= 0.000001f)
    {
        result.directionX = 0f;
        result.directionZ = 0f;
        result.status = 1; // Đã ở goal.
        return result;
    }

    float inverseLength = 1f / std::sqrt(lengthSq);

    result.directionX = dx * inverseLength;
    result.directionZ = dz * inverseLength;
    result.status = 0;
    return result;
}

void RunWorker(Context* context)
{
    for (;;)
    {
        Request job{};

        {
            std::unique_lock<std::mutex> lock(context->mutex);

            context->cv.wait(lock, [context]
            {
                return context->stopping ||
                       !context->pending.empty();
            });

            if (context->stopping)
                return;

            job = context->pending.front();
            context->pending.pop_front();
        }

        // Tính toán không gọi Unity API, không giữ mutex.
        NativeResult result = Compute(job);

        {
            std::unique_lock<std::mutex> lock(context->mutex);

            // Bounded result queue, tránh tăng RAM vô hạn.
            context->cv.wait(lock, [context]
            {
                return context->stopping ||
                    context->completed.size() < kMaxCompleted;
            });

            if (context->stopping)
                return;

            context->completed.push_back(result);
        }

        context->cv.notify_all();
    }
}
} // namespace
~~~

**Điểm phải hiểu:** `mutex` bảo vệ `pending`, `completed` và `stopping`. Không đọc `stopping` ngoài mutex trong mẫu. `condition_variable::wait` thả mutex khi chờ, nên Unity main thread vẫn có thể lấy results và đánh thức worker. Phần `Compute` chạy ngoài critical section để giảm contention.

### Nếu worker tính dữ liệu lớn

Nếu phép toán kéo dài nhiều giây, việc gọi `Native_Destroy` có thể đợi lâu đến khi phép tính kết thúc. Trong sản phẩm hãy bổ sung **cancellation token/atomic stop flag kiểm định kỳ bên trong thuật toán**, hoặc chuyển việc cleanup sang một owner có khả năng quản lý shutdown không chặn main thread. Không detach thread rồi xóa Context vì đó là **use-after-free**.

## 7. C++ export functions: tạo, gửi, nhận và hủy an toàn

Phần tiếp theo đặt **trong cùng tệp `NativeWork.cpp`** với Context ở mục trước.

~~~cpp
NATIVE_API void* Native_Create() noexcept
{
    Context* context = nullptr;

    try
    {
        context = new Context();

        // Worker chỉ dùng pointer này cho đến khi Destroy join.
        context->worker = std::thread([context]
        {
            RunWorker(context);
        });

        return context;
    }
    catch (...)
    {
        delete context;
        return nullptr;
    }
}

NATIVE_API std::int32_t Native_Request(
    void* handle, std::uint64_t requestId,
    float fromX, float fromZ,
    float goalX, float goalZ) noexcept
{
    if (handle == nullptr ||
        !std::isfinite(fromX) ||
        !std::isfinite(fromZ) ||
        !std::isfinite(goalX) ||
        !std::isfinite(goalZ))
    {
        return -1;
    }

    Context* context = static_cast<Context*>(handle);

    try
    {
        {
            std::lock_guard<std::mutex> lock(context->mutex);

            if (context->stopping ||
                context->pending.size() >= kMaxPending)
            {
                return -2;
            }

            context->pending.push_back(
                Request{ requestId, fromX, fromZ, goalX, goalZ });
        }

        context->cv.notify_all();
        return 1;
    }
    catch (...)
    {
        return -1;
    }
}

NATIVE_API std::int32_t Native_TryPop(
    void* handle, NativeResult* outResult) noexcept
{
    if (handle == nullptr || outResult == nullptr)
        return -1;

    Context* context = static_cast<Context*>(handle);

    {
        std::lock_guard<std::mutex> lock(context->mutex);

        if (context->completed.empty())
            return 0;

        *outResult = context->completed.front();
        context->completed.pop_front();
    }

    context->cv.notify_all();
    return 1;
}

NATIVE_API void Native_Destroy(void* handle) noexcept
{
    if (handle == nullptr)
        return;

    Context* context = static_cast<Context*>(handle);

    {
        std::lock_guard<std::mutex> lock(context->mutex);
        context->stopping = true;
        context->pending.clear();
    }

    context->cv.notify_all();

    if (context->worker.joinable())
        context->worker.join();

    // Completed results chưa đọc không còn owner; hủy cùng Context.
    delete context;
}
~~~

### Nhận xét chuyên sâu về an toàn

- Các hàm public nhận **raw handle**: caller phải **không sử dụng handle sau khi Destroy**, không Destroy hai lần và không cho hai thread cùng dùng/delete handle trái ownership.
- `Native_Create` bắt lỗi khởi tạo thread và trả `nullptr`; trong ví dụ, thread chạy `RunWorker` không chủ động ném exception. Production nên có cơ chế worker-error state/try-catch bên trong worker entry nếu thuật toán native có thể throw.
- `Native_Request` bắt lỗi cấp phát hàng đợi; `Native_TryPop`/`Destroy` được thiết kế cho contract dùng đúng, không ném exceptions xuyên boundary. Các lỗi C++ cấp thấp/`std::terminate` không được chữa bằng `catch(...)` toàn năng.
- `Native_Destroy` **đợi thread kết thúc bằng `join`** trước khi xóa Context. Không gọi từ chính worker thread vì self-join không hợp lệ.
- Nếu worker đang đợi vì completed queue đầy, `stopping=true` + `notify_all` giải phóng wait; đó là lý do **điều kiện wait phải xét `stopping`**.
- Job đang chạy có thể hoàn thành sau khi shutdown được yêu cầu; worker kiểm `stopping` trước khi push. Đây là lý do plugin có thể bỏ pending/completed results khi hủy.
- Hàng đợi **không vô hạn**: `Native_Request` trả `-2` thay vì âm thầm thêm việc khi quá tải; Unity phải backoff/drop theo policy.
- Nếu muốn request cancellation theo ID, timeout, deadline hoặc xử lý nhiều workers, cần mở rộng protocol và định nghĩa **request ownership** trước. Không chia cùng Context cho nhiều GameObjects mà không thêm owner/generation.

### Một giới hạn compile/link cần lưu ý

Plugin thực tế cần link thư viện runtime thread tương ứng (ví dụ compiler toolchain/platform flags phù hợp `std::thread`), export symbols đúng kiến trúc và không để C++ name mangling trôi vào DllImport. `extern "C"` là **ổn định tên C ABI**, không làm tất cả ABI/compiler flags đồng nhất.

## 8. P/Invoke từ C#: marshaling và kiểm tra layout

### NativeWorkBindings.cs

~~~csharp
using System;
using System.Runtime.InteropServices;
using UnityEngine;

public static class NativeWorkBindings
{
#if (UNITY_IOS || UNITY_WEBGL) && !UNITY_EDITOR
    // Cần đúng static-link integration trên target.
    // WebGL chỉ dùng nếu target build thực sự hỗ trợ plugin.
    private const string LibraryName = "__Internal";
#else
    // Ví dụ: NativeWork.dll trên Windows, libNativeWork.so
    // trên Android/Linux, libNativeWork.dylib trên macOS.
    private const string LibraryName = "NativeWork";
#endif

    [StructLayout(LayoutKind.Sequential, Pack = 8)]
    public struct NativeResult
    {
        public ulong requestId;
        public float directionX;
        public float directionZ;
        public int status;
    }

    [DllImport(LibraryName, EntryPoint = "Native_Create",
        CallingConvention = CallingConvention.Cdecl)]
    public static extern IntPtr Create();

    [DllImport(LibraryName, EntryPoint = "Native_Request",
        CallingConvention = CallingConvention.Cdecl)]
    public static extern int Request(
        IntPtr context,
        ulong requestId,
        float fromX, float fromZ,
        float goalX, float goalZ);

    [DllImport(LibraryName, EntryPoint = "Native_TryPop",
        CallingConvention = CallingConvention.Cdecl)]
    public static extern int TryPop(
        IntPtr context,
        out NativeResult result);

    [DllImport(LibraryName, EntryPoint = "Native_Destroy",
        CallingConvention = CallingConvention.Cdecl)]
    public static extern void Destroy(IntPtr context);

    public static void AssertAbi()
    {
        int size = Marshal.SizeOf<NativeResult>();

        if (size != 24)
        {
            throw new InvalidOperationException(
                "NativeResult ABI mismatch: size=" + size);
        }

        if (Marshal.OffsetOf<NativeResult>(
                nameof(NativeResult.requestId)).ToInt64() != 0 ||
            Marshal.OffsetOf<NativeResult>(
                nameof(NativeResult.directionX)).ToInt64() != 8 ||
            Marshal.OffsetOf<NativeResult>(
                nameof(NativeResult.directionZ)).ToInt64() != 12 ||
            Marshal.OffsetOf<NativeResult>(
                nameof(NativeResult.status)).ToInt64() != 16)
        {
            throw new InvalidOperationException(
                "NativeResult ABI field offset mismatch.");
        }
    }
}
~~~

### Khi thêm fields hoặc kiểu phức tạp

- **String:** chọn UTF-8/UTF-16, length byte, null termination và ai cấp phát/giải phóng; không dùng `std::string*` với C# trực tiếp.
- **Array:** dùng pointer + element count, định nghĩa ai giữ buffer, thời gian sống và khi nào có thể free; không trả pointer tới `std::vector` tạm.
- **Callbacks:** delegate phải được giữ sống tới khi native chắc chắn không gọi nữa; AOT/IL2CPP cần kiểu callback tương thích và không dùng instance method trực tiếp.
- **`bool`:** C++ `bool`, Windows BOOL và managed `bool` có layout/marshaling khác. Dùng `int32_t` cho status qua ABI để tránh nhầm.
- **Struct version:** nếu production cần thêm field, thiết kế `structSize/version` hoặc API version mới để tránh DLL cũ bị đọc với struct mới.
- **Endianness/architecture:** chương trình Unity và plugin cùng process nhưng vẫn phải kiểm architecture và packing; không assume cross-platform binary layout từ một build Windows.

### Lưu ý platform đặc biệt

Nhánh `UNITY_WEBGL` nêu **đường tên liên kết tĩnh có thể gặp**, **không bảo đảm WebGL hỗ trợ C++ `std::thread` hoặc cùng cách triển khai polling**. WebGL/Emscripten cần toolchain và cấu hình threads/SharedArrayBuffer/cross-origin isolation phù hợp nếu muốn threads; nếu không, dùng **WebGL-specific single-thread/async implementation** hoặc không triển khai plugin này cho WebGL. Trên iOS, native functions có thể được link vào Player, nhưng phải kiểm entry points và plugin importer; không thể chép `NativeWork.dll` vào iOS rồi mong tải được.

## 9. MonoBehaviour: chỉ nhận kết quả trong Unity Update

Trong ví dụ, NPC chỉ giữ **một yêu cầu đang chờ**. Điều này cố ý đơn giản hóa việc loại kết quả cũ. Unity gửi snapshot khi có thời gian, native xử lý, Update đọc và kiểm request ID trước khi dùng hướng di chuyển.

### NativeSteeringFollower.cs

~~~csharp
using System;
using UnityEngine;

public sealed class NativeSteeringFollower : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float speed = 3f;
    [SerializeField, Min(0.02f)] private float queryInterval = 0.1f;
    [SerializeField, Min(1)] private int maxPollsPerFrame = 4;

    private IntPtr context;
    private ulong nextRequestId = 1;
    private ulong awaitedRequestId;
    private Transform requestedTarget;
    private Transform directionTarget;
    private bool awaiting;
    private Vector2 lastDirection;
    private float nextQueryAt;

    private static bool IsFinite(float value) =>
        !float.IsNaN(value) && !float.IsInfinity(value);

    private void OnEnable()
    {
        NativeWorkBindings.AssertAbi();

        context = NativeWorkBindings.Create();
        if (context == IntPtr.Zero)
        {
            Debug.LogError(
                "Native_Create failed. Plugin/worker unavailable.",
                this);
            enabled = false;
            return;
        }

        nextRequestId = 1;
        awaitedRequestId = 0;
        requestedTarget = null;
        directionTarget = null;
        awaiting = false;
        lastDirection = Vector2.zero;
        nextQueryAt = Time.unscaledTime;
    }

    private void Update()
    {
        if (context == IntPtr.Zero)
            return;

        // Hướng cũ không còn có owner khi đổi Target.
        if (directionTarget != target)
        {
            directionTarget = null;
            lastDirection = Vector2.zero;
        }

        // Request được gửi từ snapshot của Unity main thread.
        if (!awaiting && target != null &&
            Time.unscaledTime >= nextQueryAt)
        {
            Vector3 from = transform.position;
            Vector3 goal = target.position;

            ulong requestId = nextRequestId++;

            int submitStatus = NativeWorkBindings.Request(
                context, requestId,
                from.x, from.z, goal.x, goal.z);

            if (submitStatus == 1)
            {
                awaiting = true;
                awaitedRequestId = requestId;
                requestedTarget = target;
            }
            else
            {
                Debug.LogWarning(
                    "Native request failed: " + submitStatus, this);
            }

            // Gửi lại theo interval cả khi queue tạm đầy.
            nextQueryAt = Time.unscaledTime + queryInterval;
        }

        // Poll result, không block chờ worker.
        for (int i = 0; i < maxPollsPerFrame; i++)
        {
            int popStatus = NativeWorkBindings.TryPop(
                context, out var result);

            if (popStatus == 0)
                break; // Chưa có result.

            if (popStatus < 0)
            {
                Debug.LogError("Native_TryPop failed.", this);
                break;
            }

            // Ignore stale/foreign request IDs.
            if (!awaiting ||
                result.requestId != awaitedRequestId)
                continue;

            awaiting = false;

            // Target đã bị thay/hủy kể từ lúc gửi snapshot:
            // bỏ hướng cũ thay vì áp cho một mục tiêu mới.
            if (requestedTarget == null ||
                requestedTarget != target)
            {
                requestedTarget = null;
                lastDirection = Vector2.zero;
                continue;
            }

            requestedTarget = null;

            if (result.status == 0 &&
                IsFinite(result.directionX) &&
                IsFinite(result.directionZ) &&
                result.directionX * result.directionX +
                result.directionZ * result.directionZ <= 1.01f)
            {
                directionTarget = target;
                lastDirection = new Vector2(
                    result.directionX, result.directionZ);
            }
            else
            {
                directionTarget = null;
                lastDirection = Vector2.zero;
            }
        }

        // DUY NHẤT Unity main thread được áp Transform.
        // Demo kinematic, chưa giải quyết va chạm vật lý.
        if (target != null)
        {
            transform.position +=
                new Vector3(
                    lastDirection.x, 0f,
                    lastDirection.y) *
                (speed * Time.deltaTime);
        }
    }

    private void OnDisable()
    {
        IntPtr owned = context;
        context = IntPtr.Zero;

        awaiting = false;
        requestedTarget = null;
        directionTarget = null;
        lastDirection = Vector2.zero;

        if (owned != IntPtr.Zero)
        {
            // Destroy joins native worker: cần bounded shutdown.
            NativeWorkBindings.Destroy(owned);
        }
    }
}
~~~

### Điểm đúng của ví dụ

- `transform.position` của NPC và `target.position` đều được đọc trên **Unity Update/main thread** trước khi gọi P/Invoke.
- Native chỉ nhận float snapshot, không có `GameObject*` hay delegate trỏ Unity objects.
- `TryPop` kiểm queue **không chờ**; Unity vẫn chạy khi job chưa xong.
- `awaitedRequestId` bảo đảm result trả về đúng yêu cầu mà script đang đợi.
- `context` thuộc một MonoBehaviour; `OnDisable` đưa handle về zero trước khi Destroy để không Poll nữa.
- `lastDirection` được áp ở main thread, phục vụ animation/gameplay nếu bổ sung.
- Khi target bị Destroy, `target != null` trong Unity có ngữ nghĩa fake-null phù hợp, nên không gửi snapshot mới hay di chuyển tiếp.
- Nếu plugin bị thiếu trên platform, `DllNotFoundException`/`EntryPointNotFoundException` có thể phát sinh trước khi được code bảo vệ; production bootstrap nên có **platform/build validation và fallback** rõ, không mặc định một plugin có trên mọi target.

### Những giới hạn phải biết

1. Native result chỉ cung cấp **hướng**, không phải lệnh bắt buộc; khi có Rigidbody/CharacterController, hãy dùng mover phù hợp thay vì gán trực tiếp `transform.position`.
2. Với một request outstanding, nếu job bị kẹt vô thời hạn, `awaiting` không tự hết. Sản phẩm cần timeout/cancellation/fault recovery; không reset `awaiting` rồi reuse cùng request ID.
3. Khi `lastDirection` lấy từ snapshot cách đây nhiều frame, nó có thể không còn tối ưu nếu goal di chuyển; dùng request mới, timestamp và policy giới hạn tuổi result.
4. Mẫu tạo **một native worker thread cho một NPC**. Không dùng cách này cho 500 NPC; chuyển sang **shared worker pool** và jobs có owner IDs nếu đo thấy cần native.
5. Mẫu gọi `Debug.LogWarning` khi queue full; trong game tải cao nên rate-limit, tổng hợp metric thay vì spam log mỗi frame.
6. `Native_Destroy` có thể chặn OnDisable nếu native computation không kết thúc. Cần thiết kế cancellation và đo shutdown latency.
7. Trong Unity Editor có thể tắt Domain Reload/Scene Reload; lifecycle của plugin cần test cả các lựa chọn Enter Play Mode, không chỉ một cấu hình mặc định.
8. Nếu `target` là Transform thuộc scene vừa unload và ngay lập tức đổi thành scene mới, kiểm generation/owner để không áp hướng cũ vào logic mới.
9. Nếu scene restart yêu cầu reset runtime state, đừng tiếp tục dùng `lastDirection` còn từ goal cũ.
10. P/Invoke mẫu dùng `Cdecl`; phải bảo đảm chữ ký export trên mọi compiler target nhất quán, kể cả Windows x86/x64.


## 10. Kết quả muộn: request ID, target identity và generation

Một kết quả native có thể **đúng về toán học nhưng đã hết giá trị gameplay**.

### Ví dụ đổi target trong khi worker đang tính

~~~text
T=0 ms:  NPC gửi request #17, target = Player A.
T=20 ms: Player A bị Destroy; Player B được spawn.
T=40 ms: Worker trả hướng cho Player A, request #17.
T=50 ms: NPC Update đọc #17.
~~~

Nếu chỉ kiểm `requestId == 17` rồi áp kết quả, NPC có thể đi theo hướng **mục tiêu đã bị hủy**. Code ở mục 9 lưu `requestedTarget` và kiểm nó còn là `target` hiện tại. Nếu khác, bỏ result và reset hướng cũ.

### Cùng Transform nhưng vị trí đã đổi

Reference identity vẫn đúng khi target di chuyển xa trong lúc worker tính. Cần chính sách kiểm **tuổi và độ mới**:

- Lưu `snapshotGoalPosition` ở thời điểm gửi; khi nhận, so target đã dịch chuyển bao xa.
- Lưu `requestIssuedAt` và bỏ kết quả nếu vượt deadline phù hợp gameplay.
- Pathfinding nên gắn `worldRevision`, `navMeshVersion` hoặc `obstacleRevision` để bỏ kết quả khi thế giới đổi.
- Khi scene unload/reload, tăng `sceneGeneration`; không áp result từ scene cũ vào scene mới.
- Shared worker pool cần `ownerId` và `ownerGeneration` để không áp result vào instance đã được tái sử dụng.

### Mẫu protocol mở rộng

~~~text
Request:
  ownerId             logical entity ID, KHÔNG phải Unity pointer
  ownerGeneration     tăng khi respawn/pool reuse
  requestId           tăng trong phạm vi owner
  issuedAt            dùng kiểm hạn
  worldRevision       kiểm nội dung thế giới
  snapshotData        vector/array thuần

Result:
  ownerId
  ownerGeneration
  requestId
  worldRevision
  payload
  status
~~~

**Không truyền `GetInstanceID()` rồi dùng giá trị đó như một con trỏ native.** Unity instance ID không chứng minh object còn sống hay thuộc generation hiện tại.

### Quy tắc nhận kết quả

~~~text
Accept result only if:
  owner is alive and enabled
  AND generation matches
  AND requestId matches pending operation
  AND world revision is still relevant
  AND age fits gameplay deadline
  AND payload values are finite and within bounds
~~~

Trong demo một NPC, `context` riêng, `requestedTarget` và request ID thể hiện các bước chính. Với pool, multiplayer, rollback netcode hoặc nhiều NPC, dùng đầy đủ owner/generation/revision và kiểm trên main thread.

## 11. Tôn trọng vòng lặp Physics khi áp kết quả

`NativeSteeringFollower` trong bài gán `transform.position` trực tiếp cho NPC minh họa. Trò chơi có collider, Rigidbody hay CharacterController cần một **owner chuyển động duy nhất**.

| GameObject | Phương thức áp dụng phù hợp | Pha |
| --- | --- | --- |
| Kinematic không physics | `transform.position` theo gameplay | `Update`/`LateUpdate` |
| `CharacterController` | `CharacterController.Move` và gravity trong motor | Main thread, thường `Update` |
| `Rigidbody` 3D | `Rigidbody.MovePosition` hoặc lực/velocity | Main thread, thường `FixedUpdate` |
| `Rigidbody2D` | `Rigidbody2D.MovePosition` và 2D physics API | `FixedUpdate` |
| Animator root motion | Hướng native là input cho motor/root motion | Theo Animator update mode |
| Cinemachine camera | Đặt mục tiêu/rig state qua camera system | Main-thread camera lifecycle |
| Netcode authoritative player | Native result chỉ là đề xuất, được xác minh | Network tick/authority |

~~~mermaid
flowchart TD
    A[Unity Update poll result] --> B[Store validated direction in managed state]
    B --> C[Unity FixedUpdate]
    C --> D[Rigidbody.MovePosition]
    D --> E[Physics simulation]
~~~

### Ví dụ phần áp dụng Rigidbody

~~~csharp
// Phương thức thuộc MonoBehaviour có Rigidbody,
// khi direction đã được polling và validate trong Update.
private Rigidbody body;
private Vector3 desiredDirection;
private float moveSpeed = 3f;

private void FixedUpdate()
{
    if (body == null)
        return;

    Vector3 displacement =
        desiredDirection * (moveSpeed * Time.fixedDeltaTime);

    body.MovePosition(body.position + displacement);
}
~~~

Mã cần khởi tạo `body = GetComponent<Rigidbody>()`, cấu hình Rigidbody/collision/authority và gắn direction cho đúng owner. **Không gọi `MovePosition` trực tiếp từ native callback**. Nếu tính toán mang tính tick-specific, thêm `physicsTickId` và bỏ kết quả quá hạn.

## 12. Lỗi native phải trở thành dữ liệu, không phải Unity API call

Worker C++ có thể gặp input không hợp lệ, lỗi bộ nhớ, thuật toán bất khả thi hoặc file hỏng. Hãy trả **status code/result diagnostic**, không ném C++ exception qua C ABI.

| Status | Diễn giải trong ví dụ |
| --- | --- |
| `Native_Create = nullptr` | Khởi tạo plugin worker thất bại |
| `Native_Request = 1` | Request đã được enqueue |
| `Native_Request = -1` | Invalid input/context hoặc internal error |
| `Native_Request = -2` | Queue đầy hoặc Context đang stop |
| `Native_TryPop = 1` | Có kết quả hợp lệ để kiểm |
| `Native_TryPop = 0` | Chưa có kết quả, **không đồng nghĩa thất bại** |
| `Native_TryPop = -1` | Input/output pointer không hợp lệ |
| `NativeResult.status = 0` | Direction hợp lệ |
| `NativeResult.status = 1` | Đã ở goal, không cần di chuyển |
| `NativeResult.status = -3` | Kết quả không hợp lệ do phép tính số học (overflow/NaN) |

Production nên chia lỗi `-1` thành mã có ý nghĩa hơn vì bản demo đang gộp lỗi arguments và exception. Nếu worker tự chết nhưng queue không còn dữ liệu, polling `0` không giúp phát hiện; cần worker-failure flag/watchdog, timeout và cách dọn handle có kiểm soát.

### Những điều không làm từ worker

- Không gọi `Debug.Log`, `Transform`, `GameObject`, `Physics.Raycast` hoặc các UnityEngine APIs.
- Không trả pointer tới một buffer stack hoặc `std::vector` đã bị giải phóng.
- Không gọi delegate vào receiver đã Destroy hay GC thu hồi.
- Không tự xóa Context trong lúc C# vẫn giữ `IntPtr`.
- Không bắt exception rồi báo `status=0` như thể đã hoàn thành.
- Không ghi logs dày ở mỗi work item khi đang train/stress.

Đưa kết quả/lỗi vào queue, rồi ghi log trên Unity main thread với rate limit.

## 13. Shutdown an toàn: stop, notify, join, delete

~~~mermaid
flowchart TD
    A[MonoBehaviour OnDisable] --> B[Stop new requests]
    B --> C[Clear managed pending/direction]
    C --> D[Native_Destroy once]
    D --> E[Set stopping under mutex]
    E --> F[Notify all waiting workers]
    F --> G[Join worker]
    G --> H[Delete Context/queues]
~~~

Trong mẫu `OnDisable`, `context` được đưa về `IntPtr.Zero` trước khi gọi `Native_Destroy`; các lời gọi P/Invoke đều thuộc cùng một main-thread owner. `Native_Destroy` **join worker trước khi delete Context**.

### Ba race cần phát hiện

**Use-after-free:**

~~~text
Main: Native_Destroy(context); delete context
Worker: đọc context->completed sau delete
=> crash hoặc memory corruption
~~~

Cách sửa: worker đã ngừng và `join` hoàn tất mới free. Không `detach` thread rồi delete shared state.

**Deadlock vì completed queue đầy:**

~~~text
Worker: đợi completed queue có chỗ trống
Main: đợi worker join, nhưng không poll result
=> nếu worker không được báo stop, cả hai kẹt
~~~

Cách sửa: `Native_Destroy` đặt `stopping=true` và `notify_all`; mọi `wait` phải kiểm `stopping || condition`.

**Late callback vào owner đã unload:**

~~~text
Scene unload => MonoBehaviour đã mất
Native worker callback => giữ object/delegate cũ
=> access stale managed/native state
~~~

Cách sửa: nếu dùng callback, **unregister + stop + join** trước khi free token/delegate; với polling, không để handle được gọi sau `Destroy`.

### Không làm OnDisable treo nhiều giây

`join` đồng bộ đúng về memory ownership nhưng nếu computation kéo dài 10 giây, `OnDisable` có thể block main thread 10 giây. Trong hệ thật:

1. Worker kiểm cancellation flag ở các điểm dừng trong thuật toán.
2. Giới hạn thời gian một work item/chia nhỏ computation.
3. Không free Context khi thread vẫn còn chạy chỉ vì timeout.
4. Dùng shared worker service sống qua scene, để NPC release generation thay vì join per-NPC.
5. Đo `shutdownLatencyP95` và thử queue full/cancel.
6. Không dùng `Thread.Sleep` trong Unity Update để “đợi native dừng”.

### Unity Enter Play Mode không Domain Reload

Khi tắt Domain Reload, một số static C# state tồn tại giữa các phiên Play Mode. Singleton native service phải reset/đóng mọi `IntPtr` và delegate theo lifecycle thích hợp. Cần test các tùy chọn Enter Play Mode thực tế; đừng coi việc thoát Editor là cơ chế cleanup.

## 14. Native callback sang C# không tự đổi sang main thread

Một số SDK chỉ có callback push từ worker. Dù callback vào C# thành công, **C# được thực thi trên thread của callback** cho đến khi được dispatch chủ động.

~~~mermaid
flowchart LR
    A[C++ worker calls callback] --> B[C# callback copies payload]
    B --> C[ConcurrentQueue managed result]
    C --> D[MonoBehaviour Update drains]
    D --> E[Validate owner/ID/generation]
    E --> F[Apply GameObject on main thread]
~~~

### Phác thảo inbox phía managed

~~~csharp
using System.Collections.Concurrent;
using UnityEngine;

// Đây là phần inbox trong mô hình có callback từ SDK.
// Chưa phải reverse P/Invoke registration đầy đủ.
public sealed class NativeCallbackInbox : MonoBehaviour
{
    private struct ResultMessage
    {
        public ulong RequestId;
        public float DirectionX;
        public float DirectionZ;
    }

    private readonly ConcurrentQueue<ResultMessage> inbox =
        new ConcurrentQueue<ResultMessage>();

    public void EnqueueFromWorker(
        ulong requestId, float dx, float dz)
    {
        // CHỈ copy dữ liệu, không truy cập UnityEngine.
        inbox.Enqueue(new ResultMessage
        {
            RequestId = requestId,
            DirectionX = dx,
            DirectionZ = dz
        });
    }

    private void Update()
    {
        int budget = 32;

        while (budget-- > 0 &&
               inbox.TryDequeue(out ResultMessage result))
        {
            // Đây mới là Unity main thread.
            // Kiểm ID/owner/generation trước khi apply.
        }
    }
}
~~~

Mã trên **không thể đem đăng ký nguyên trạng làm C ABI callback**. Một adapter reverse P/Invoke hoàn chỉnh còn cần:

1. **Static callback method** với signature tương thích; với IL2CPP/AOT thường cần `[AOT.MonoPInvokeCallback(typeof(...))]`.
2. Delegate được giữ sống (static field hoặc lifetime quản lý bằng `GCHandle`).
3. Opaque `userData`/token để định tuyến receiver; không coi token là GameObject pointer.
4. C++ unregister callback, dừng và join worker **trước khi C# free GCHandle/delegate**.
5. Xác minh quy định attach native threads vào managed runtime của **đúng Unity/IL2CPP target**.
6. **Copy payload** ngay trong callback nếu native buffer chỉ sống trong thời gian gọi.
7. Bounded queue/backpressure, không để callback đến nhanh làm memory tăng vô hạn.
8. Không xem `SynchronizationContext.Current` lấy bên trong native worker là Unity main context.

Nếu được tự thiết kế plugin, **polling thường đơn giản và dễ kiểm thử hơn callback**. Nếu bắt buộc dùng callback từ SDK, callback chỉ enqueue rồi quay lại Unity Update.

## 15. Managed Task / SynchronizationContext là phương án khác

Nếu phép tính hoàn toàn bằng C#, `Task.Run` có thể chạy CPU work thuần và gửi kết quả lại qua dispatcher hoặc `SynchronizationContext` được **capture ở Unity main thread**. Không cần tạo plugin C++ chỉ để có worker.

~~~csharp
using System;
using System.Threading;
using UnityEngine;

public sealed class ManagedContextExample : MonoBehaviour
{
    private SynchronizationContext unityContext;
    private int generation;

    private void Awake()
    {
        unityContext = SynchronizationContext.Current;
    }

    // Phương thức này có thể được managed worker gọi.
    public void OnFinishedFromWorker(
        int issuedGeneration, Vector3 position)
    {
        var context = unityContext;

        if (context == null)
            return;

        context.Post(_ =>
        {
            // Post trên Unity context đã capture.
            if (this == null ||
                !isActiveAndEnabled ||
                issuedGeneration != generation)
                return;

            transform.position = position;
        }, null);
    }

    private void OnDisable()
    {
        generation++;
    }
}
~~~

**Khác biệt:** C++ native worker không tự có Unity `SynchronizationContext` và không thể chỉ gọi `Post` nếu chưa chuyển payload qua boundary. Với managed jobs cũng không được dùng UnityEngine Object API từ `Task.Run`. Vẫn cần cancellation/generation để không gọi vào object đã hủy.

## 16. Không tạo một native thread cho mỗi GameObject khi game lớn

Mẫu có một `Context` và một `std::thread` cho một NPC nhằm học ownership. Nếu 200 NPC đều dùng mẫu, ta có **200 native threads**, thường tốn stack memory, context switching và CPU scheduling hơn mức cần thiết.

### Kiến trúc shared worker pool

~~~text
Unity local session
  NPC #11 -> Request(owner=11, gen=2)
  NPC #12 -> Request(owner=12, gen=5)
  NPC #13 -> Request(owner=13, gen=1)
             |
             v
  Shared NativeWorkerService
    Pending jobs bounded queue
    Worker threads #1..N
    Completed results bounded queue
             |
             v
  Unity main-thread ResultRouter
    owner 11 gen 2 -> NPC 11
    owner 12 gen 5 -> NPC 12
    stale/unknown -> drop
~~~

Thành phần bổ sung cần có: `ownerId/generation`, request IDs, registry main-thread, cancellation theo owner/scene, priority/fairness, bounded queues, worker-failure recovery và profiling.

**Không mặc định pool nhanh hơn một hàm C# ngắn chạy trên main thread.** Nếu thuật toán chỉ normalize Vector2, overhead ABI/queue/thread có thể lớn hơn compute. Chỉ đưa native pool vào sản phẩm khi profile có bằng chứng.


## 17. Backpressure: queue hữu hạn và tốc độ xử lý

Queue giới hạn là một thuộc tính **an toàn**, không phải lỗi cần sửa bằng cách tăng dung lượng vô hạn.

### Ví dụ giả lập

Giả sử worker phục vụ trung bình **20 jobs/s**, nhưng gameplay gửi **30 jobs/s**. Trong điều kiện ổn định:

\[
\lambda_{\mathrm{in}}=30,\qquad
\mu_{\mathrm{worker}}=20,\qquad
\Delta q\approx10\ \text{jobs/s}.
\]

Nếu pending queue tối đa 256 jobs, ban đầu rỗng, bỏ qua fluctuations, thời gian gần đúng để đầy là:

\[
t_{\mathrm{fill}}\approx\frac{256}{30-20}=25,6\ \mathrm{s}.
\]

Đây là **số liệu giả lập**, không phải đo trên Unity. Throughput/latency thật còn phụ thuộc completed queue, số worker, contention, job variance và rate-limit ở phía gọi.

### Những chính sách có thể dùng

| Chính sách | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Drop request mới** | Đã có request đang chờ, đầu ra không khẩn | Không có update mới một thời gian |
| **Replace pending request cũ cùng owner** | Chỉ snapshot mới nhất còn giá trị | Cần coalescing/cancellation rõ ràng |
| **Exponential/backoff nhẹ** | Dữ liệu có thể chậm vài frame | Tăng tuổi của kết quả |
| **Ưu tiên local player hoặc boss** | Nhiệm vụ có mức quan trọng khác nhau | NPC ít quan trọng có thể starvation |
| **Tăng số workers** | CPU budget còn, compute thật có parallelism | Context switch và thermal tăng |
| **Giảm tần suất request** | Kết quả thay đổi chậm | Chuyển động dự đoán kém mượt |
| **Batch nhiều NPC một lần** | Snapshot cùng dạng, compute đều | Copy và memory layout phức tạp hơn |

**Không chặn `Update`** để đợi queue có chỗ. Nếu Native_Request trả `-2`, hãy quay lại gameplay, ghi metric và thử theo policy sau.

### Chỉ số ngoài số lượng jobs/s

- Pending queue depth p50/p95/max.
- Completed queue depth và số lần blocked vì đầy.
- Enqueue→start latency, compute latency và complete→poll latency.
- Request→apply p50/p95/p99.
- `staleResultDropRate` do target/owner/scene đổi.
- `queueRejectedCount` khi Native_Request = -2.
- `nativeWorkerErrorCount` và crash/hang reports.
- `nativeShutdownDurationP95`.
- CPU time main thread, frame p95, GC, memory footprint.

Một result hoàn thành sau 200 ms có thể **đã vô dụng** nếu target đổi hướng ở mốc 50 ms. Vì thế throughput cao chưa chắc có ích hơn **latency thấp và ít stale results**.

## 18. So sánh với C# Task, Unity Jobs/Burst và ECS

C++ plugin không phải cách duy nhất đưa tính toán ra khỏi main thread.

| Kỹ thuật | Lợi ích | Chi phí/ràng buộc |
| --- | --- | --- |
| **C# main thread** | Đơn giản, không marshaling | Tính nặng có thể block frame |
| **`Task.Run` + managed dispatcher** | Không build native binary | Worker không được truy cập UnityEngine Object |
| **Unity Job System** | Chạy dữ liệu thuần song song, có `JobHandle` | NativeArray/safety và explicit scheduling |
| **Burst compiler** | Tối ưu job/dữ liệu phù hợp | Giới hạn API và data layout |
| **ECS/Entities** | Tổ chức lượng lớn entities bằng systems/jobs | Đầu tư kiến trúc và version API |
| **C++ plugin + thread-safe queue** | Dùng native SDK/thuật toán C++ sẵn có | ABI, per-platform build, lifecycle, copying |
| **C++ native callback + C# inbox** | Khi SDK chỉ hỗ trợ push | AOT, delegate lifetime, thread attachment |

### Khi nên giữ native plugin

- Có SDK C++ bắt buộc dùng (codec, camera, thiết bị, analytics/simulation).
- Thuật toán CPU-bound đủ lớn để copy/queue không chiếm phần lớn thời gian.
- Toolchain có thể build và kiểm thử trên tất cả targets dự kiến.
- Có kế hoạch symbols/crash diagnostics/cancellation và release packaging.
- Profiler chứng minh không gây frame spikes, queue growth hoặc phá gameplay.

Với vài phép normalize Vector2, **native offload thường không có lợi ích hiệu năng**. Ví dụ trong bài được cố ý chọn nhỏ để quan sát thread handoff, không phải benchmark.

## 19. Profiling để chứng minh hiệu quả end-to-end

### Timeline minh họa

~~~text
Frame N, Unity main thread:
  SnapshotTransform        0,02 ms (giả lập)
  Native_Request           0,01 ms (giả lập)
  Other gameplay...

C++ worker:
  WaitForRequest           ...
  Compute                  31,00 ms (giả lập)
  QueueResult              0,01 ms (giả lập)

Frame N+2, Unity main thread:
  Native_TryPop            0,01 ms (giả lập)
  ValidateResult           0,01 ms (giả lập)
  ApplyTransform           0,03 ms (giả lập)
~~~

Một phép compute **31 ms trên worker** không nhất thiết block main thread 31 ms, nhưng **độ trễ request→apply** vẫn ảnh hưởng NPC. Nếu Unity phải copy 30 MB qua ABI và lấy lại 30 MB mỗi frame, lợi ích compute có thể bị triệt tiêu.

### Ví dụ ProfilerMarker phía Unity

~~~csharp
using Unity.Profiling;

public static class NativeBridgeMarkers
{
    public static readonly ProfilerMarker Snapshot =
        new ProfilerMarker("NativeBridge.Snapshot");

    public static readonly ProfilerMarker Submit =
        new ProfilerMarker("NativeBridge.Submit");

    public static readonly ProfilerMarker Poll =
        new ProfilerMarker("NativeBridge.Poll");

    public static readonly ProfilerMarker Apply =
        new ProfilerMarker("NativeBridge.Apply");
}
~~~

Trong code gameplay, dùng `using (NativeBridgeMarkers.Poll.Auto())` quanh polling và `using (NativeBridgeMarkers.Apply.Auto())` quanh phần áp dụng GameObject. **Marker P/Invoke trên main thread không đo trực tiếp thời gian compute của worker**; nếu cần phân tích sâu phải dùng native profiler/tracing và correlation ID phù hợp.

### A/B trên thiết bị

1. **Baseline main-thread:** cùng thuật toán/dữ liệu, không plugin.
2. **Native worker:** snapshot/queue/poll/apply với cùng kết quả gameplay.
3. Giữ scene, số NPC, đường đi, AI tick rate, build variant và target tương đương.
4. Ghi frame time p95/p99, CPU time, GC, memory peak và request latency.
5. Test ít nhất một vòng chạy dài để phát hiện queue growth, leak và throttling.
6. Ghi thermal status nếu thiết bị cung cấp; **không tự quy frame spikes cho nhiệt**.
7. Test trên Player build, không chỉ Editor/Development Build attached Profiler.
8. Không đổi đồng thời movement algorithm và plugin threading rồi tuyên bố biết nguyên nhân chênh lệch.

## 20. Unit tests: ABI và điều kiện nhận kết quả

Nên tách các phần có thể test **không cần Unity scene hoặc plugin native đã chạy**. ABI tests kiểm managed layout; C++ `static_assert` kiểm native layout khi compile; Player test kiểm cả hai gặp nhau.

### NativeResultAbiTests.cs (EditMode)

~~~csharp
using System;
using System.Runtime.InteropServices;
using NUnit.Framework;

public sealed class NativeResultAbiTests
{
    [Test]
    public void NativeResultHasExpectedLayout()
    {
        Assert.AreEqual(
            24,
            Marshal.SizeOf<NativeWorkBindings.NativeResult>());

        Assert.AreEqual(
            (IntPtr)0,
            Marshal.OffsetOf<NativeWorkBindings.NativeResult>(
                nameof(NativeWorkBindings.NativeResult.requestId)));

        Assert.AreEqual(
            (IntPtr)8,
            Marshal.OffsetOf<NativeWorkBindings.NativeResult>(
                nameof(NativeWorkBindings.NativeResult.directionX)));

        Assert.AreEqual(
            (IntPtr)12,
            Marshal.OffsetOf<NativeWorkBindings.NativeResult>(
                nameof(NativeWorkBindings.NativeResult.directionZ)));

        Assert.AreEqual(
            (IntPtr)16,
            Marshal.OffsetOf<NativeWorkBindings.NativeResult>(
                nameof(NativeWorkBindings.NativeResult.status)));
    }
}
~~~

### NativeResultGate.cs — mẫu mở rộng cho shared service

~~~csharp
public static class NativeResultGate
{
    public static bool ShouldApply(
        int activeOwnerId,
        int activeGeneration,
        ulong awaitedRequestId,
        int returnedOwnerId,
        int returnedGeneration,
        ulong returnedRequestId,
        bool ownerAlive)
    {
        return ownerAlive &&
            activeOwnerId == returnedOwnerId &&
            activeGeneration == returnedGeneration &&
            awaitedRequestId == returnedRequestId;
    }
}
~~~

### NativeResultGateTests.cs

~~~csharp
using NUnit.Framework;

public sealed class NativeResultGateTests
{
    [Test]
    public void ExactOwnerGenerationAndRequest_Accepts()
    {
        Assert.IsTrue(NativeResultGate.ShouldApply(
            7, 3, 42UL, 7, 3, 42UL, true));
    }

    [Test]
    public void OldGenerationAfterRespawn_Drops()
    {
        Assert.IsFalse(NativeResultGate.ShouldApply(
            7, 4, 42UL, 7, 3, 42UL, true));
    }

    [Test]
    public void WrongRequestOrDeadOwner_Drops()
    {
        Assert.IsFalse(NativeResultGate.ShouldApply(
            7, 4, 43UL, 7, 4, 42UL, true));

        Assert.IsFalse(NativeResultGate.ShouldApply(
            7, 4, 42UL, 7, 4, 42UL, false));
    }
}
~~~

**Giới hạn:** `NativeResultGate` là ví dụ cho **protocol có owner/generation**, không phải một hàm đã được tích hợp vào `NativeSteeringFollower` một-owner. Muốn dùng trong production phải mở rộng C++ struct, C ABI và P/Invoke để mang field đầy đủ, rồi gọi gate ở Unity main thread.

## 21. PlayMode và Player stress tests

| ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **N01** | Plugin Windows x64 trong Editor | Export/ABI hợp lệ |
| **N02** | From (0,0) tới (1,0) | Direction ≈(1,0), status=0 |
| **N03** | From trùng goal | Direction=(0,0), status=1 |
| **N04** | TryPop lúc queue rỗng | Trả 0 nhanh, không block |
| **N05** | Pending queue chạm giới hạn 256 | Trả -2, không tăng RAM vô hạn |
| **N06** | Completed queue đầy | Worker wait; shutdown vẫn wake/join |
| **N07** | Disable trong lúc worker compute | Không use-after-free, xử lý latency |
| **N08** | Destroy GameObject khi request pending | Không apply result lên object đã hủy |
| **N09** | Reload scene 100 vòng | Không leak worker/handle |
| **N10** | Target Transform bị Destroy/replace | Result cũ bị drop |
| **N11** | Pool reuse logical ID | Generation cũ bị drop |
| **N12** | Nhiều Context song song | Không trộn result |
| **N13** | Input NaN/Infinity/bounds không hợp lệ | Trả lỗi hoặc validation rõ |
| **N14** | Native callback SDK trễ | Không chạm Unity ngoài main, unregister đúng |
| **N15** | Enter Play Mode không Domain Reload | Không stale IntPtr |
| **N16** | Android IL2CPP ARM64 | Plugin kiến trúc đúng, load/ABI đúng |
| **N17** | iOS IL2CPP | Static link/export/callback lifecycle đúng |
| **N18** | WebGL target | Có implementation hỗ trợ hoặc feature bị chặn rõ |
| **N19** | Player Release chạy lâu | Không memory leak/queue growth; p95 đạt ngân sách |
| **N20** | Worker bị cố tình delay | Poll không chặn; shutdown theo cancellation |
| **N21** | Worker bị lỗi và không trả result | Timeout/fallback không treo chờ mãi |
| **N22** | Dùng Rigidbody/CharacterController | Áp result ở main physics/motor phase đúng |

**Test N07/N20 là tối quan trọng:** join đúng về lifetime nhưng vẫn có thể block main thread nếu công việc native kéo dài. Hệ cần cân bằng **không use-after-free** và **không gây freeze lúc unload**; test sẽ chỉ ra khi nào phải chuyển từ per-object thread sang service có cancellation/async lifetime.

### Đặt trạng thái kiểm thử

- **PASS:** đúng output, đúng owner, không chặn main thread vượt ngân sách, không leak.
- **FAIL:** áp sai object, callback chạm Unity từ worker, shutdown deadlock, queue tăng vô hạn.
- **BLOCKED:** chưa có plugin binary/platform để kiểm.
- **NOT_TESTED:** chưa chạy dù code unit test đã được viết.

Không báo `PASS Android/iOS` chỉ vì Editor trên Windows có thể gọi DLL.

## 22. Bài thực hành: NPC tính hướng ở C++ rồi đổi scene

### Đề bài

Tạo một scene `NativeSteeringLab` chứa một NPC, một Target chuyển động trên XZ và nút `ReloadScene`. NPC dùng `NativeSteeringFollower`: native worker tính hướng; Unity `Update` nhận và áp hướng. Sau đó thử **thay target khi request đang chờ**, **Destroy NPC giữa tác vụ** và **reload scene liên tục**.

### Dữ liệu thực hành giả định

| Thông số | Giá trị |
| --- | --- |
| NPC start | `(0,0,0)` |
| Target start | `(10,0,4)` |
| NPC speed | `3 units/s` |
| Native query interval | `0,1 s` |
| Thuật toán native | Normalize vector XZ |
| Pending queue cap | `256` |
| Completed queue cap | `256` |
| Poll budget | `4 results/frame` |
| Số vòng scene reload | `20` |
| Số NPC thử stress | `1 → 10 → 100` |
| Frame budget tham khảo | `16,7 ms` cho mục tiêu 60 FPS |
| Môi trường | Editor + ít nhất một Player build trên target hỗ trợ |

### Phần A — Tích hợp và đo lần đầu

1. Biên dịch `NativeWork.h`/`NativeWork.cpp` theo toolchain/architecture thực của project.
2. Kiểm `static_assert` layout và các exported symbol names.
3. Đưa plugin vào đúng Unity native plugin path, cấu hình Plugin Import Settings.
4. Gắn `NativeWorkBindings.AssertAbi()` vào bootstrap.
5. Tạo NPC + Target, gắn `NativeSteeringFollower` và điền Inspector references.
6. Chạy scene: NPC phải đi theo hướng từ native result, **không có callback trực tiếp sửa Transform**.
7. Đo thời gian `Native_Request`, `Native_TryPop` và Update apply.
8. So hướng trả về với phép normalize C# chạy trên main thread (tolerance hợp lý).

### Phần B — Race conditions và lifecycle

9. Di chuyển Target giữa hai request, ghi request ID và kết quả.
10. Thay Target bằng Transform mới khi request vẫn đang chờ; kết quả cũ phải bị drop.
11. Tắt component trong lúc có pending request; đo `Native_Destroy`.
12. Reload scene **20 lần**; kiểm không còn worker threads/handles cũ.
13. Thử queue full bằng native test harness hoặc bản shared service, không yêu cầu demo một pending/NPC lấp 256 requests.
14. Tạo 10 rồi 100 NPC và đo số threads; giải thích vì sao one-thread-per-NPC không phù hợp hệ lớn.
15. Nếu scene dùng physics, thay áp Transform bằng `CharacterController.Move`/`Rigidbody.MovePosition` ở pha main-thread phù hợp.
16. Thử Enter Play Mode options có/không Domain Reload nếu dự án sử dụng.
17. Kiểm plugin load được trên Player build architecture/IL2CPP mục tiêu.

### Phần C — Chấm kết quả

18. Ghi Unity/Plugin build versions, target, backend Mono/IL2CPP, CPU architecture, build variant.
19. Ghi frame p95 và request-to-apply latency, không chỉ compute time.
20. Ghi số requests bị reject, stale results bị drop và queue depths.
21. Nếu `OnDisable` chặn quá lâu, thiết kế cancellation hoặc shared worker service thay vì `detach` bừa.
22. So với C# main-thread baseline trên cùng scene; nêu rõ phép normalize đơn giản chưa chứng minh native nhanh hơn.
23. Lưu log lỗi native/PInvoke và crash report theo build ID; không chứa secrets.

### Bảng người học điền

| Ca | Kỳ vọng | Kết quả đo |
| --- | --- | --- |
| Native_Create | Handle khác IntPtr.Zero | … |
| ABI NativeResult | Size 24, offsets 0/8/12/16 | … |
| Request (0,0)→(1,0) | Direction≈(1,0), status 0 | … |
| TryPop rỗng | 0, non-blocking | … |
| Apply GameObject | Chỉ Unity Update/main thread | … |
| Target bị thay | Bỏ result cũ | … |
| OnDisable | Stop/notify/join/delete đúng một lần | … |
| Reload 20 lần | Không memory/thread leak | … |
| 10/100 NPC | Thread count/latency được đo | … |
| Backpressure | Có status khi queue đầy | … |
| Rigidbody/CharacterController | Áp ở main physics/motor phase | … |
| Player build | Load/ABI/lifecycle đúng target | … |

Dấu “…” nghĩa là **chưa có phép đo**. Frame time, memory peak, latency và shutdown duration phải được ghi từ Player/thiết bị thật nếu dùng làm căn cứ quyết định.

### Tự đối chiếu

- Worker chỉ thao tác `Request` và `NativeResult` là dữ liệu thuần.
- `std::mutex` và `condition_variable` bảo vệ queue, có giới hạn để tránh tăng RAM vô hạn.
- Unity main thread chụp snapshot, polling, kiểm ID/target, rồi mới gọi `transform.position`.
- Hủy Context chỉ sau khi worker đã dừng/`join`.
- Khi pooled GameObject đổi generation, result cũ không còn hợp lệ.
- Callback của SDK C++ không tự chuyển về Unity main thread.
- Shared pool phù hợp hơn khi có hàng trăm NPC, nhưng vẫn phải đo xem native có lợi hay không.
- Bản WebGL không được mặc nhiên chạy cùng plugin `std::thread` nếu target không hỗ trợ.
- Test Editor PASS không thay thế Android/iOS/desktop Player smoke test.

### Tiêu chí nghiệm thu

1. Không gọi UnityEngine Object API từ native worker.
2. ABI C++/C# được kiểm size/offset theo target.
3. Queue bounded, không block main thread khi poll.
4. Mọi result được check request/target/owner/generation/freshness trước Apply.
5. Có phản ứng rõ cho queue full, worker error và cancellation.
6. Shutdown không use-after-free/deadlock.
7. Scene reload/Domain Reload không giữ handle/delegate stale.
8. Platform plugin binary/architecture được kiểm trên Player build.
9. Có unit/PlayMode/Player tests cùng logs.
10. Quyết định dùng native offload có số liệu end-to-end chứng minh phù hợp.

## 23. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Kiểm tra đầu tiên | Cách sửa |
| --- | --- | --- |
| `get_transform can only be called from the main thread` | Code callback native/managed worker | Queue result, Apply trong Update |
| Crash khi scene unload | Worker còn giữ Context/delegate | Stop/notify/join trước khi free |
| Disable deadlock | Worker chờ completed queue đầy | Wait predicate có stopping và notify |
| Game đứng hình lúc unload | `Native_Destroy` join phép tính quá dài | Cancellation/bounded compute |
| `DllNotFoundException` | Plugin Import Settings/architecture | Export/import đúng binary |
| `EntryPointNotFoundException` | C ABI/name mangling/symbol visibility | `extern "C"` và kiểm symbols |
| Sai số/struct rác | Pack/size/field order mismatch | C++ static_assert, C# layout test |
| NPC nhận kết quả người khác | Owner/generation/router | Kiểm ID trước khi áp |
| Result đến muộn làm NPC rẽ sai | Goal/scene đổi | Timeout/freshness/revision |
| Queue tăng mãi | Input rate > throughput | Backpressure/batching |
| CPU cao vì nhiều NPC | One-thread-per-object | Shared pool |
| IL2CPP crash | AOT callback/lifetime/ABI | Kiểm reverse PInvoke và target |
| NPC mất vị trí do NaN | Numeric validation thiếu | `std::isfinite`/bounds hai phía |
| Update mượt nhưng motion giật | Stale direction/FixedUpdate mismatch | Tick-aware motor |
| Native nhanh nhưng frame chậm | Copy/Apply lớn, contention | Profile end-to-end |
| WebGL build fail | Threading/link unsupported | Target-specific fallback |
| Restart Play Mode crash | Static IntPtr stale | Reset lifecycle đúng |
| SDK callback sau Destroy | Chưa unregister hoặc join | Chặn late callback trước free |

### Debug theo tầng

1. Xác nhận worker có truy cập UnityEngine APIs hay không. Nếu có, sửa ranh giới ngay.
2. Nếu crash lúc load, kiểm ABI/Plugin Import Settings/CPU architecture.
3. Nếu sai NPC, kiểm owner, target và request/generation.
4. Nếu không có result, kiểm worker-fault flag, queues và deadlock.
5. Nếu lỗi khi unload, kiểm cancel/stop/join/lifetime.
6. Nếu motion giật, kiểm age, physics owner và update timing.
7. Nếu performance kém, so baseline và native bằng Profiler trên Player, không suy từ việc “đã dùng C++”.

## 24. Câu hỏi ôn tập

1. Vì sao native worker không được tự sửa `Transform.position`?
2. Unity main thread và native `std::thread` khác nhau ở quyền gọi Unity API thế nào?
3. Tại sao gửi snapshot floats tốt hơn truyền `GameObject*`?
4. C ABI giúp giải quyết vấn đề gì, và chưa giải quyết vấn đề gì?
5. Vì sao không đưa `std::vector` hoặc C++ exception trực tiếp qua P/Invoke?
6. `uint64_t`, `float`, `int32_t` map sang kiểu C# nào?
7. Tại sao phải kiểm `sizeof/offsetof` và `Marshal.SizeOf/OffsetOf`?
8. Tail padding của `NativeResult` đến 24 bytes giúp phản ánh điều gì?
9. Worker có nên giữ mutex trong suốt `Compute` không?
10. `condition_variable::wait` có giữ mutex lúc đang ngủ không?
11. Vì sao pending/completed queue đều cần giới hạn?
12. `Native_TryPop=0` có chứng minh worker đã hỏng không?
13. Tại sao polling trong Update giúp giữ Unity object thread-safe?
14. `Native_Request=-2` nên được xử lý thế nào để không block frame?
15. Request ID đúng nhưng target đã thay có được áp result không?
16. Vì sao cần `ownerGeneration` khi object pooling?
17. Target giữ cùng Transform nhưng đã di chuyển xa: identity check đã đủ chưa?
18. Tại sao không coi `GetInstanceID()` là native pointer?
19. Trình tự dừng và xóa native worker là gì?
20. Vì sao `detach` rồi delete Context nguy hiểm?
21. Làm sao tránh deadlock khi completed queue đầy trong Destroy?
22. Nếu join mất nhiều giây, cần đổi kiến trúc thế nào?
23. Callback native sang C# có chạy trên Unity main thread không?
24. Reverse P/Invoke IL2CPP cần chú ý delegate/AOT ra sao?
25. Vì sao `SynchronizationContext.Current` trong native worker không có nghĩa là Unity context?
26. Khi dùng Rigidbody, nên áp native direction lúc nào?
27. Khi nào shared pool có lợi hơn mỗi NPC một thread?
28. Vì sao normalize Vector2 trong native không phải performance win mặc định?
29. Cần những metric gì ngoài native compute time?
30. Vì sao phải test Plugin trong Android/iOS IL2CPP Player, không chỉ Editor?
31. Khi WebGL không hỗ trợ mô hình `std::thread`, giải pháp là gì?
32. Những điều kiện nào chứng minh plugin integration an toàn khi scene unload?

## 25. Tài liệu tham khảo và điểm cần đối chiếu theo phiên bản

- [Unity Manual — Native plug-ins](https://docs.unity3d.com/Manual/NativePlugins.html): tích hợp native plugin theo platform.
- [Unity Manual — Plug-in Inspector](https://docs.unity3d.com/Manual/PluginInspector.html): chọn CPU architecture/target và import settings.
- [Unity Scripting API — MonoBehaviour.Update](https://docs.unity3d.com/ScriptReference/MonoBehaviour.Update.html): nơi poll/apply trong Unity main-thread lifecycle.
- [Unity Manual — Script execution order](https://docs.unity3d.com/Manual/ExecutionOrder.html): `OnEnable`, `Update`, `OnDisable`, `OnDestroy`.
- [Unity Manual — Platform dependent compilation](https://docs.unity3d.com/Manual/PlatformDependentCompilation.html): `UNITY_IOS`, `UNITY_ANDROID`, `UNITY_WEBGL`.
- [Unity Manual — IL2CPP scripting backend](https://docs.unity3d.com/Manual/IL2CPP.html): AOT, native interop và platform restrictions.
- [Unity Scripting API — ProfilerMarker](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.html): đo chi phí snapshot/poll/apply.
- [Unity Scripting API — CharacterController.Move](https://docs.unity3d.com/ScriptReference/CharacterController.Move.html): motor chuyển động ở main thread.
- [Unity Scripting API — Rigidbody.MovePosition](https://docs.unity3d.com/ScriptReference/Rigidbody.MovePosition.html): physics movement đúng pha.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@latest): EditMode/PlayMode tests.

Nếu dùng SDK C++ có callback từ thread riêng, phải đọc chính **thread/lifetime/unregister contract** của SDK đó. Không coi mọi native library có cùng cách attach worker vào managed runtime. Những mã C++/PInvoke trong bài là **mẫu kiến trúc**: cần biên dịch và xác minh với chính Unity/IL2CPP/CPU target trước khi quyết định phát hành.

**Kết luận:** Native C++ có thể tính toán ở luồng nền nhưng **GameObject chỉ được cập nhật qua Unity main thread**. Cách dễ kiểm chứng là chụp dữ liệu thuần trong `Update`, gửi qua **C ABI**, tính ở native worker, đưa `NativeResult` vào **bounded thread-safe queue**, rồi polling/validate đúng owner/request/generation trước khi gọi UnityEngine API. Cần dừng/join worker trước khi free, tránh late callback, kiểm ABI/IL2CPP theo platform và đo tổng chi phí. **Correctness của vòng đời là yêu cầu bắt buộc; hiệu năng chỉ được kết luận từ phép đo Player thật.**



