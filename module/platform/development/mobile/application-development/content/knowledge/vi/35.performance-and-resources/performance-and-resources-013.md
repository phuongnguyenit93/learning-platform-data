# Đo số lần sao chép bộ đệm ảnh khi gọi thư viện C++ qua JNI và qua lớp bọc Swift

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **một lần sao chép bộ đệm** là gì; phân biệt sao chép toàn khung, ghi đầu ra do thuật toán yêu cầu, chuyển đổi định dạng, giải mã và chỉ truyền con trỏ.
2. Tính dung lượng ảnh theo **width × height × bytes/pixel**, stride và khoảng padding; ước lượng lượng dữ liệu đi qua RAM khi xử lý ảnh ở 30/60 FPS.
3. Vẽ sơ đồ dữ liệu đi qua **Kotlin/Java → JNI → C++** và **Swift → C/Objective-C++ → C++**, đánh dấu từng chỗ có khả năng tạo bản sao.
4. Phân biệt `ByteArray`, `GetByteArrayRegion`, `GetByteArrayElements`, `GetPrimitiveArrayCritical` và `DirectByteBuffer`; hiểu **pin hay copy là lựa chọn của VM** tại một số JNI APIs.
5. Dùng `GetDirectBufferAddress/GetDirectBufferCapacity` đúng cách, xét **capacity, position, lifetime, writable output và ownership**, tránh con trỏ treo sau Java garbage collection.
6. Phân tích đường ảnh Android qua `Bitmap`, `AndroidBitmap_lockPixels`, `ImageReader/Image.Plane` và `AHardwareBuffer` mà không đánh đồng mapping bộ nhớ với cam kết không có copy vật lý.
7. Phân biệt **Swift Array/ContiguousArray/Data** và **Copy-on-Write**, dùng `withUnsafeBytes/withUnsafeMutableBytes` để gọi C API đồng bộ mà không giữ con trỏ sau closure.
8. Thiết kế một **C ABI** rõ width, height, pixel format, row stride, buffer length và error code; gọi từ cả JNI và Swift/C/Objective-C++ với cùng thuật toán C++.
9. Giải thích đường ảnh iOS từ `UIImage/CGImage` sang bytes CPU, `CVPixelBufferLockBaseAddress`, planar buffers, `Metal texture` và chi phí transform/copy có thể xảy ra.
10. Thiết kế **counters đo copies do ứng dụng thực hiện**, đo số bytes được chuyển bằng `memcpy/memmove`, phân biệt chúng với allocations, CPU writes, GC pinning và copies nội bộ thư viện/OS.
11. Đo **latency, throughput, peak RSS/PSS/VM, allocations, native/graphics memory, GC/ARC pressure** và chi phí chuyển qua ABI bằng cách so sánh các pipeline có **đầu vào, đầu ra và phép toán tương đương**.
12. Tránh kết luận không có copy chỉ vì không thấy `memcpy` trong code ứng dụng hoặc địa chỉ pointer không đổi; xác định rõ **phạm vi đo** và độ tin cậy.
13. Thiết kế **warm-up, repetitions, baseline native, preallocated buffers, anti-optimization guard, dữ liệu synthetic và thiết bị thực** cho benchmark có thể tái hiện.
14. Nhận biết **OOM, stride sai, UAF, double-free, dangling pointer, overflow, race và JNI critical-region blocking**; chọn cách giảm copy mà không đánh đổi tính an toàn.
15. Dùng Android Studio CPU/Memory profiler, Perfetto/System Trace, CheckJNI, AddressSanitizer/HWASan và Apple Instruments/Allocations/Time Profiler khi phù hợp để xác minh giả thuyết.
16. Áp dụng một tình huống xử lý ảnh ngoại tuyến có **bảng số liệu, ma trận kiểm thử và tiêu chí nghiệm thu**, sau đó tự giải một bài tập độc lập về camera/video frames.

Bài thuộc chương **Hiệu năng và tài nguyên** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS bằng SDK gốc, xét vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng. Phạm vi bài này hẹp nhưng sâu: **đo chính xác nhất có thể chi phí chuyển dữ liệu ảnh giữa ngôn ngữ/runtime và một thư viện C++ dùng chung**, không phải chỉ tối ưu thuật toán xử lý pixel.

**Nguyên tắc trung tâm:** *“Có con trỏ trỏ đến dữ liệu” không có nghĩa “0 bản sao trên toàn pipeline”.* Việc JNI/Swift chuyển lời gọi không nhất thiết sao chép payload; ngược lại quá trình tạo `Bitmap/UIImage`, chuẩn hóa định dạng, upload texture, tạo `Data` liên tục hoặc phân bổ output có thể sao chép/tạo buffer mới ở những tầng khác. Phải xác định **ranh giới đang đo**, rồi đối chiếu bằng instrumentation và profiler.

## 1. Tình huống xuyên suốt và phạm vi phép đo

### 1.1. Một thư viện C++ xử lý frame trên Android và iOS

Ứng dụng giả định **FieldInspection Mobile** dùng camera để đọc ảnh tem thiết bị trước khi đính kèm biên bản. Cùng một thư viện C++ nhận **BGRA 8-bit, 4 kênh**, thực hiện biến đổi màu đơn giản trên mỗi pixel và trả ra khung cùng kích thước. Android gọi qua **JNI**; iOS dùng **Swift gọi C API** hoặc một lớp bọc Objective-C++ gọi lõi C++.

Dữ liệu chuẩn để so sánh (đều là synthetic):

| Trường | Giá trị giả định | Ý nghĩa |
| --- | --- | --- |
| Test run | `run-buffer-042` | Fixture riêng, không dùng ảnh/PII khách hàng |
| Input frame | **1920 × 1080 px**, BGRA 8 bit | 4 bytes/pixel, interleaved |
| Input row stride | **7680 bytes** | Trong ca cơ sở: 1920 × 4, không padding |
| Output | **1920 × 1080 BGRA**, buffer riêng | Cùng format và orientation |
| Lặp thử | **100 lần đo** sau warm-up (giả định ban đầu) | Chỉ là kế hoạch đo, chưa phải kết quả |
| Nhịp video thử | **30 FPS** | Đánh giá traffic sao chép theo giây |
| Module tính toán | Đổi kênh đỏ `R' = 255 - R`, giữ B/G/A | Cùng thuật toán cho Android/iOS |
| Cache | **Không dùng decoded image cache** trong microbenchmark | Cô lập chi phí ABI và buffer |
| Thiết bị | Một Android ARM64 và một iPhone ARM64 được ghi rõ model/build | So kết quả từng máy, không coi là một bộ nhớ giống hệt |
| Không thuộc benchmark | Upload, UI image decoding, network và GPU rendering | Đo riêng ở thử nghiệm end-to-end |

Không có dữ liệu `PRACTICE_CONTEXT` từ Prime; các số liệu trong bài là **ví dụ thiết kế độc lập**. Những lần đo được trình bày dưới dạng cách thu thập, không ngụ ý đã chạy benchmark thật.

### 1.2. Một frame chiếm bao nhiêu byte?

\[
N_{\text{pixels}} = 1920 \times 1080 = 2\,073\,600.
\]

\[
S_{\text{frame}} = 1920 \times 1080 \times 4
= 8\,294\,400\ \text{bytes}
\approx 7.91\ \text{MiB}.
\]

Nếu tạo **một bản sao đầy đủ** của frame, ít nhất **8.294.400 byte** được ghi vào vùng đích; thường cũng phải đọc tương ứng từ nguồn. Ở **30 FPS**, lượng payload sao chép thêm:

\[
8\,294\,400 \times 30 = 248\,832\,000\ \text{bytes/s}
\approx 237.30\ \text{MiB/s}.
\]

**Hai bản sao dư thừa** mỗi frame có payload đích khoảng **474,61 MiB/s**. Đây là **lượng byte logic được chuyển**, không phải tổng băng thông DRAM đo được: cache CPU, vectorization, write-allocate, GPU DMA và các memory controllers làm traffic vật lý khác.

### 1.3. “Copy” phải được định nghĩa trước khi đếm

Trong bài, dùng ba chỉ số không đồng nhất:

| Chỉ số | Định nghĩa | Cách quan sát |
| --- | --- | --- |
| **C_app** | Số lần ứng dụng yêu cầu **sao chép nguyên payload** giữa hai vùng buffer khác nhau, ngoài bước output bắt buộc của thuật toán | Counters đặt quanh `memcpy/memmove/ByteBuffer.put/arraycopy` do team sở hữu |
| **B_app** | Tổng bytes đi qua những copy calls được ghi nhận | Sum `length` đã copy |
| **C_runtime_unknown** | Copies/pinning/mapping/flattening có thể xảy ra trong VM, Foundation, Core Graphics, decoder, driver | API docs + profiler/trace + kiểm thực nghiệm; có thể chỉ biểu diễn **khoảng/không biết** |

**Không** cộng `C_runtime_unknown` thành một con số chắc chắn nếu runtime không lộ cơ chế thực thi. Ví dụ `GetByteArrayElements` có thể **pin** thay vì copy; `GetDirectBufferAddress` tránh API array-copy tại JNI boundary nhưng không nói gì về bước tạo direct buffer trước đó.

### 1.4. Đếm “đầu ra thuật toán” thế nào?

C++ xử lý ảnh phải ghi output BGRA ở mỗi pixel. Đó là **một lượt ghi kết quả có ích**, không nhất thiết là **“bản sao dữ liệu dư thừa”**. Nếu biến đổi đảo kênh đỏ được thực hiện trực tiếp khi đọc nguồn và ghi đích, không có một `memcpy` trung gian toàn khung.

~~~text
Case A — output writing, no extra staging copy:
  input BGRA -> C++ transform -> output BGRA
  Required output writes: 1 frame
  Extra full-frame application copies: 0

Case B — staging:
  input BGRA -> copy to staging -> C++ transform -> output BGRA
  Required output writes: 1 frame
  Extra full-frame application copies: 1

Case C — output then UI copy:
  input BGRA -> C++ transform -> output BGRA
  -> copy to another UI-visible buffer
  Required output writes: 1 frame
  Extra full-frame application copies: 1
~~~

Nếu phép toán là **copy thuần túy** (output bằng input), một lượt copy chính là thuật toán; định nghĩa “extra copy” phải điều chỉnh để không báo “0 byte công việc”. Vì thế dùng **cùng phép biến đổi không-trivial** giữa các pipeline benchmark.

### 1.5. Sơ đồ tổng quan hai đường đi

~~~mermaid
flowchart LR
    KA["Android Image/Bitmap/ByteArray"] --> JB["JNI bridge"]
    JB --> C["Shared C++ pixel core"]
    SA["iOS CVPixelBuffer/UIImage/Data"] --> SW["Swift/C or ObjC++ wrapper"]
    SW --> C
    C --> OA["Android output buffer"]
    C --> OI["iOS output buffer"]
    KA -. "decode/convert/copy? measure separately" .-> JB
    SA -. "materialize/flatten/copy? measure separately" .-> SW
~~~

**Mấu chốt:** số bản sao phụ thuộc **kiểu nguồn/đích, quyền sở hữu và chuẩn format**, không phụ thuộc riêng số tầng `Kotlin → JNI → C++` so với `Swift → wrapper → C++`.

## 2. Mô hình bộ nhớ ảnh: pixel buffer, stride, planes và ownership

### 2.1. Kích thước hình học không đủ để đọc buffer an toàn

Với ảnh packed BGRA:

- `width` và `height` là số pixel.
- `pixelStride` = **4 bytes** trong ví dụ.
- `rowBytes` là khoảng cách từ đầu hàng `y` tới đầu hàng `y+1`.
- `rowBytes` có thể **lớn hơn** `width*4` vì alignment/padding.
- `capacity` là số byte bộ nhớ có thể truy cập hợp lệ.

Địa chỉ pixel (x, y):

\[
\operatorname{offset}(x,y) = y\cdot\operatorname{rowBytes} + 4x.
\]

Thay vì luôn giả capacity bằng `width*height*4`, một frame có các hàng padded có thể yêu cầu:

\[
L_{\min} = (\text{height}-1)\cdot \text{rowBytes} + 4\cdot\text{width}.
\]

Đây là **số byte tối thiểu để truy cập pixel cuối của hàng cuối**, không nhất thiết bằng kích thước vùng cấp phát đầy đủ `height*rowBytes`. Cần tính bằng số nguyên đủ rộng và kiểm overflow.

### 2.2. Ví dụ stride padded

Ảnh **1920 × 1080**, BGRA packed có `rowBytes=8192`:

| Đại lượng | Giá trị |
| --- | ---: |
| Số byte ảnh hữu ích mỗi hàng | 1920 × 4 = **7680 B** |
| Padding mỗi hàng | 8192 − 7680 = **512 B** |
| Vùng `height × rowBytes` | **8.847.360 B** |
| Minimum reachable length | 1079 × 8192 + 7680 = **8.846.848 B** |
| Pixel payload thực | **8.294.400 B** |

Nếu bridge tạo vùng **tightly packed** 8.294.400 B từ input padded, đó là một **repack/copy/transform** cần được đếm hoặc tách thành conversion, không thể coi “chỉ chuyển JNI/Swift con trỏ”.

### 2.3. YUV420 camera không phải BGRA

Android CameraX/ImageReader thường có `YUV_420_888` với các planes và `rowStride/pixelStride`; iOS `CVPixelBuffer` có thể lưu NV12/bi-planar YCbCr. Mỗi nguồn không tự động là contiguous BGRA:

~~~text
YUV 4:2:0 1920x1080 (ideal 1.5 B/pixel):
  Y plane ~ 2,073,600 B
  U/V combined ~ 1,036,800 B
  total ideal ~ 3,110,400 B ≈ 2.97 MiB

BGRA 1920x1080:
  total pixel payload = 8,294,400 B ≈ 7.91 MiB
~~~

Chuyển **YUV → BGRA** là **chuyển đổi định dạng** và tạo output lớn hơn, không nên gộp vào “JNI copy”. Đo nó riêng với phần bridge để công bằng. Nếu lõi C++ có thể xử lý trực tiếp planar YUV, có thể bỏ conversion nhưng phải cập nhật API, stride validation, thuật toán và kiểm fidelity.

### 2.4. Vòng đời và quyền sở hữu

Mỗi buffer cần trả lời:

1. **Ai cấp phát?** VM Java, Kotlin direct buffer, Android `Bitmap/Image`, Swift `Data/Array`, `CVPixelBuffer`, `malloc`, thư viện C++ hay GPU?
2. **Ai giải phóng?** GC, ARC, `free`, `ReleaseByteArrayElements`, `AndroidBitmap_unlockPixels`, `CVPixelBufferUnlockBaseAddress`?
3. **Con trỏ có hiệu lực đến khi nào?** Trong JNI access region, closure `withUnsafeBytes`, một frame acquire/close, hoặc lâu hơn do retain?
4. **Ai được ghi?** Input const, output mutable riêng, hoặc in-place có hợp đồng rõ?
5. **Có thread-safe không?** Một buffer không được hai tasks ghi đồng thời khi chưa đồng bộ.

Thêm một copy có thể là cái giá **cần thiết để đảm bảo tính độc lập và an toàn** nếu nguồn đang bị camera/decoder tái sử dụng. Ưu tiên xác nhận ownership trước khi xóa copy bằng mọi giá.

## 3. Lõi C++ dùng chung: định dạng ABI và quy tắc an toàn

### 3.1. Giữ thuật toán chung để so sánh công bằng

Ví dụ lõi C++ sẽ đảo kênh đỏ (BGRA byte thứ 3 tính từ 0) và giữ B/G/A. Input và output **không được chồng lấn** trong giao thức thử nghiệm; output được cấp phát sẵn. Nó đọc pixel theo `srcRowBytes`, ghi theo `dstRowBytes`, không sao chép padding.

~~~cpp
// image_core.h -- common C ABI for JNI and Swift bridges
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
enum ImageResult {
    IMAGE_OK = 0,
    IMAGE_BAD_ARGUMENT = 1,
    IMAGE_BUFFER_TOO_SMALL = 2,
    IMAGE_OVERLAP_UNSUPPORTED = 3
};

int image_invert_red_bgra(
    const uint8_t* source,
    size_t sourceCapacity,
    size_t sourceRowBytes,
    uint8_t* destination,
    size_t destinationCapacity,
    size_t destinationRowBytes,
    uint32_t width,
    uint32_t height
);
#ifdef __cplusplus
}
#endif
~~~

Trên iOS Swift có thể import C header qua module map/bridging header; trên Android C++ được liên kết với JNI shared library. Việc **export symbol C** tránh Swift cần gọi trực tiếp C++ ABI vốn có thể phụ thuộc compiler/toolchain. Nếu cần Objective-C++ wrapper (đuôi `.mm`), wrapper cũng gọi hàm C này hoặc C++ core trực tiếp ở nơi được phép.

### 3.2. Kiểm bounds và overflow trước khi chạm memory

~~~cpp
// image_core.cpp
#include "image_core.h"
#include <algorithm>
#include <limits>
#include <cstdint>

namespace {
bool required_length(
    size_t rowBytes,
    size_t usefulRowBytes,
    size_t height,
    size_t& required
) {
    if (height == 0 || rowBytes < usefulRowBytes) return false;
    const size_t rowsBeforeLast = height - 1;
    if (rowsBeforeLast >
        (std::numeric_limits<size_t>::max() - usefulRowBytes) / rowBytes) {
        return false;
    }
    required = rowsBeforeLast * rowBytes + usefulRowBytes;
    return true;
}
}

extern "C" int image_invert_red_bgra(
    const uint8_t* source,
    size_t sourceCapacity,
    size_t sourceRowBytes,
    uint8_t* destination,
    size_t destinationCapacity,
    size_t destinationRowBytes,
    uint32_t width,
    uint32_t height
) {
    if (!source || !destination || width == 0 || height == 0) {
        return IMAGE_BAD_ARGUMENT;
    }
    if (width > std::numeric_limits<size_t>::max() / 4) {
        return IMAGE_BAD_ARGUMENT;
    }
    const size_t useful = size_t(width) * 4;
    size_t needSource = 0, needDestination = 0;
    if (!required_length(sourceRowBytes, useful, height, needSource) ||
        !required_length(destinationRowBytes, useful, height, needDestination)) {
        return IMAGE_BAD_ARGUMENT;
    }
    if (sourceCapacity < needSource || destinationCapacity < needDestination) {
        return IMAGE_BUFFER_TOO_SMALL;
    }
    // Reject overlap of the address ranges touched by both buffers.
    // This uintptr_t range check targets Android/iOS architectures;
    // callers must still uphold pointer validity and ownership.
    const auto srcStart = reinterpret_cast<std::uintptr_t>(source);
    const auto dstStart = reinterpret_cast<std::uintptr_t>(destination);
    const auto addressMax =
        std::numeric_limits<std::uintptr_t>::max();
    if (srcStart > addressMax - needSource ||
        dstStart > addressMax - needDestination) {
        return IMAGE_BAD_ARGUMENT;
    }
    if (srcStart < dstStart + needDestination &&
        dstStart < srcStart + needSource) {
        return IMAGE_OVERLAP_UNSUPPORTED;
    }

    for (size_t y = 0; y < height; ++y) {
        const uint8_t* src = source + y * sourceRowBytes;
        uint8_t* dst = destination + y * destinationRowBytes;
        for (size_t x = 0; x < width; ++x) {
            const size_t p = 4 * x; // BGRA
            dst[p + 0] = src[p + 0]; // B
            dst[p + 1] = src[p + 1]; // G
            dst[p + 2] = uint8_t(255u - src[p + 2]); // inverted R
            dst[p + 3] = src[p + 3]; // A
        }
    }
    return IMAGE_OK;
}
~~~

Hàm trên có **một output write hữu ích theo thuật toán**, không dùng `memcpy` toàn khung. **Lưu ý an toàn:** ví dụ kiểm vùng địa chỉ chồng lấn bằng `std::uintptr_t` cùng phép cộng đã kiểm overflow trên các kiến trúc Android/iOS mục tiêu; cách so địa chỉ số nguyên phụ thuộc biểu diễn con trỏ của nền tảng, **không phải bảo đảm portable cho mọi C++ platform**. Adapter vẫn phải yêu cầu hai backing stores riêng, có lifetime hợp lệ và test cả **overlap một phần**; nếu thiết kế in-place, cần thuật toán/hợp đồng/tests riêng. Không để caller mutate/free vùng memory khi C++ đang xử lý.

### 3.3. Tại sao stride phải truyền xuống lõi?

Nếu C++ tự tính `width*4` để nhảy hàng trên input có padding, hàng thứ hai sẽ đọc **padding** như pixel, có thể tạo ảnh sọc hoặc out-of-bounds khi tính sai. API nhận `sourceRowBytes` và `destinationRowBytes`, đủ capacity của hai vùng, thay vì chỉ nhận `uint8_t* pixels`.

### 3.4. Một ví dụ không được gọi là “zero output writes”

Sử dụng `DirectByteBuffer` hoặc `withUnsafeBytes` có thể **không tạo bản copy phụ ở boundary**, nhưng lõi C++ vẫn phải đọc/ghi hơn **8 MB pixel payload**. Giảm copies là giảm **một phần** chi phí; nếu thuật toán nặng, phải tối ưu vectorization, threading, reuse allocator, I/O hoặc GPU sau khi đã profiling.

## 4. Bảng phân loại “có copy?” trước khi viết benchmark

| Thao tác | Có thể nói gì chắc chắn? | Không được kết luận |
| --- | --- | --- |
| `memcpy(dst, src, S)` do app gọi | Một yêu cầu copy `S` bytes; ghi nhận vào `C_app/B_app` | DRAM traffic chính xác là 2S |
| `System.arraycopy` hoặc `ByteBuffer.put(byte[])` | Một lần chuyển dữ liệu có semantics copy theo API | Runtime chỉ dùng đúng một CPU memcpy |
| JNI `GetByteArrayRegion` | Chép phần tử array vào native region được cung cấp | VM không làm thêm gì khác |
| JNI `GetByteArrayElements` | Trả pointer; có thể copy hoặc pin, `isCopy` có thể cho biết với lần truy cập đó | Luôn bằng 0 hoặc luôn bằng 1 bản |
| JNI `GetPrimitiveArrayCritical` | VM có thể pin hoặc copy; vùng critical phải cực ngắn | Luôn zero-copy và được phép block dài |
| JNI `GetDirectBufferAddress` | Truy cập backing memory của direct buffer khi hợp lệ | Khâu tạo direct buffer/CPU↔GPU không copy |
| Android `AndroidBitmap_lockPixels` | Có pointer pixels được lock theo API | Toàn bộ renderer/driver không có copy |
| Swift `Array.withUnsafeBytes` | Truy cập storage liên tục trong closure; không phải API copy toàn mảng mặc định | Không có COW trước hoặc copy ở nơi khác |
| Swift `Data.withUnsafeBytes` | Truy cập bytes đồng bộ trong closure | Data luôn cùng storage, luôn zero-copy mọi representation |
| `CVPixelBufferLockBaseAddress` | CPU có thể truy cập bộ nhớ backing phù hợp khi được lock | GPU synchronization/mapping tuyệt đối miễn phí |
| `CGContext.draw` tạo raster | Render/format conversion tạo vùng output | Đó chỉ là JNI/Swift “bridge copy” |
| `UIImage/Bitmap.createScaledBitmap` | Có thể tạo variant raster mới | Tối đa một buffer tạm trong mọi trường hợp |

Muốn báo số **“0 copy”**, phải nói đầy đủ: **“0 lượt sao chép nguyên khung *do adapter của chúng tôi chủ động tạo* tại đoạn X→Y trong phiên thử này, với input/output đã tồn tại”**. Không biến câu đó thành **“0 copy vật lý từ camera đến màn hình”**.

## 5. JNI với jbyteArray: GetByteArrayRegion và chi phí chắc chắn

### 5.1. Đường đi “dễ hiểu nhưng có hai lần copy ở boundary”

Ứng dụng nhận một `ByteArray` chứa ảnh BGRA packed, JNI gọi `GetByteArrayRegion` để đưa bytes vào native staging, C++ xử lý vào native output, rồi JNI gọi `SetByteArrayRegion` trả kết quả vào `ByteArray` đích.

~~~mermaid
flowchart LR
    A["Java/Kotlin input ByteArray"] -->|"GetByteArrayRegion: copy S"| B["Native staging source"]
    B -->|"C++ pixel processing: required writes"| C["Native staging output"]
    C -->|"SetByteArrayRegion: copy S"| D["Java/Kotlin output ByteArray"]
~~~

Trong điều kiện **source/output đã tồn tại** và hai vùng staging được cấp sẵn, có **2 operation copy toàn khung với semantics rõ** ở JNI boundary: từ Java array sang native staging và từ native output về Java array. Ngoài ra thuật toán ghi đầu ra một khung. Chi phí allocations native buffers và Kotlin arrays phải được báo **riêng**, không trộn “2 copy” thành “chỉ cấp 2 vùng”.

### 5.2. Kotlin khai báo native method

~~~kotlin
package com.example.fieldinspection

class NativeImage {
    external fun processArrayRegion(
        source: ByteArray,
        destination: ByteArray,
        width: Int,
        height: Int,
        rowBytes: Int
    ): Int

    companion object {
        init {
            System.loadLibrary("imagecore")
        }
    }
}
~~~

`System.loadLibrary` yêu cầu native library `imagecore` đã được build/đóng gói đúng ABI (ví dụ `arm64-v8a`) và Kotlin/native signature khớp. Package name này chỉ là ví dụ; tên JNI C được tạo theo Java class/method tương ứng.

### 5.3. JNI C++ với Region APIs

~~~cpp
#include <jni.h>
#include <cstdint>
#include <vector>
#include "image_core.h"

extern "C" JNIEXPORT jint JNICALL
Java_com_example_fieldinspection_NativeImage_processArrayRegion(
    JNIEnv* env,
    jobject /*receiver*/,
    jbyteArray sourceArray,
    jbyteArray destinationArray,
    jint width,
    jint height,
    jint rowBytes
) {
    if (!sourceArray || !destinationArray ||
        width <= 0 || height <= 0 || rowBytes <= 0) {
        return IMAGE_BAD_ARGUMENT;
    }
    if (width > INT32_MAX / 4 || rowBytes < width * 4) {
        return IMAGE_BAD_ARGUMENT;
    }
    const uint64_t length =
        uint64_t(height - 1) * uint64_t(rowBytes) +
        uint64_t(width) * 4u;
    if (length > uint64_t(INT32_MAX) ||
        env->GetArrayLength(sourceArray) < length ||
        env->GetArrayLength(destinationArray) < length) {
        return IMAGE_BUFFER_TOO_SMALL;
    }
    const jsize n = static_cast<jsize>(length);
    std::vector<uint8_t> nativeSource(n);
    std::vector<uint8_t> nativeDestination(n);

    env->GetByteArrayRegion(
        sourceArray, 0, n,
        reinterpret_cast<jbyte*>(nativeSource.data())
    );
    if (env->ExceptionCheck()) return IMAGE_BAD_ARGUMENT;

    const int result = image_invert_red_bgra(
        nativeSource.data(), nativeSource.size(), rowBytes,
        nativeDestination.data(), nativeDestination.size(), rowBytes,
        uint32_t(width), uint32_t(height)
    );
    if (result != IMAGE_OK) return result;

    env->SetByteArrayRegion(
        destinationArray, 0, n,
        reinterpret_cast<const jbyte*>(
            nativeDestination.data()
        )
    );
    if (env->ExceptionCheck()) return IMAGE_BAD_ARGUMENT;
    return IMAGE_OK;
}
~~~

**Giải thích và giới hạn:**

- JNI `GetByteArrayRegion` và `SetByteArrayRegion` có **semantics copy** từ/vào vùng được cung cấp; counter nên ghi thêm **2 events**, mỗi event `n` bytes. Với source stride padded, `n` có thể bao gồm padding giữa các hàng, vì Region copy một vùng liên tục.
- Đoạn ví dụ cấp mới **hai `std::vector`** mỗi call, nên benchmark cần tách chi phí allocation; có thể tái sử dụng buffers trong một owner riêng khi đã xử lý concurrency/lifetime.
- Dùng `uint64_t` khi tính length trước khi đổi sang `jsize`; JNI Java arrays bị giới hạn bởi độ dài phù hợp `jsize`. Production cần trả lỗi/phát Java exception có ý nghĩa và xử lý native allocation failure.
- Nếu `ExceptionCheck()` thấy exception đã pending, native method **không** nên tiếp tục gọi tùy ý JNI APIs. Code trả một mã nhưng Java exception đang pending vẫn được ném khi quay về; caller cần xử lý theo policy.
- `SetByteArrayRegion` copy cả padding bytes của native output đang không được lõi C++ khởi tạo. Trong ví dụ học tập, **để mã production an toàn cần đặt padding theo giá trị xác định hoặc chỉ copy từng hàng hữu ích**. Một cách khác là thiết kế đầu ra packed `dstRowBytes=width*4`, giúp không copy padding. Không gửi các byte native chưa khởi tạo vào lớp Java hay log.

### 5.4. Điểm dễ sai: đếm đúng “copy” nhưng xử lý padding sai

Nếu `rowBytes=8192`, hàm trên chỉ ghi 7680 bytes mỗi hàng và có vùng padding chưa khởi tạo trong `nativeDestination`. Trong C++ `std::vector<uint8_t>(n)` khởi tạo **các phần tử bằng 0**, nên ví dụ không rò uninitialized memory trong chính trường hợp này; tuy nhiên một phiên bản thay vector bằng `malloc(n)` **không có zero-init** sẽ tạo rủi ro. Bởi vậy nên thiết kế **row-wise copy phần pixel hữu ích** hoặc chuẩn hóa output packed nếu data contract yêu cầu. Khi counter ghi 2×`n`, cần biết bạn đang đo cả padding.

### 5.5. Các lựa chọn khác để giữ ByteArray

`GetByteArrayElements` có thể tránh explicit staging của app, nhưng VM quyết định pin/copy. `GetPrimitiveArrayCritical` có ràng buộc thời gian nghiêm ngặt; không phải lối tắt an toàn cho một phép xử lý video kéo dài. Nếu thuật toán hoạt động trên **direct buffer** đã tồn tại, cách đó thường dễ cô lập chi phí boundary hơn.

## 6. JNI GetByteArrayElements: có thể pin hoặc copy

### 6.1. API và cờ isCopy

~~~cpp
jboolean sourceWasCopied = JNI_FALSE;
jbyte* source = env->GetByteArrayElements(
    sourceArray,
    &sourceWasCopied
);
if (!source) {
    // An exception may be pending.
    return IMAGE_BAD_ARGUMENT;
}

// Use source synchronously; no JNI object may retain this pointer.
// Here process pixels into an existing separate native destination.

env->ReleaseByteArrayElements(
    sourceArray,
    source,
    JNI_ABORT
);
~~~

`sourceWasCopied == JNI_TRUE` cho biết **lần GetArrayElements này** VM đã cung cấp một bản sao thay vì con trỏ tới dữ liệu gốc, theo contract JNI. `JNI_FALSE` không chứng minh toàn pipeline đã zero-copy: ảnh có thể từng được convert từ `Bitmap` sang `ByteArray`, đầu ra vẫn phải được tạo, hoặc dữ liệu có thể bị copy khi render. `JNI_ABORT` thông báo **không copy ngược** thay đổi về source array và release; phù hợp với input chỉ đọc.

### 6.2. Đầu ra qua GetByteArrayElements

Nếu dùng `GetByteArrayElements` trên output `jbyteArray`, VM có thể pin hoặc tạo một bản tạm. Khi release:

- `ReleaseByteArrayElements(..., 0)`: copy-back/commit nếu cần và release resource.
- `ReleaseByteArrayElements(..., JNI_COMMIT)`: commit nhưng **không nhất thiết giải phóng** pointer/resource; thường cần release tiếp theo contract.
- `ReleaseByteArrayElements(..., JNI_ABORT)`: không copy-back thay đổi, bỏ kết quả nếu VM dùng bản sao.

**Không** dùng `JNI_ABORT` cho output được sửa rồi mong `ByteArray` Java nhận kết quả. Nếu một input `Get...Elements` có `isCopy=true`, thường sẽ có một bản copy khi acquire; với output `isCopy=true`, có thể có copy-back khi release. VM có thể còn chi tiết allocation/copy khác, nên ghi **“VM-reported copy”** thay vì tự tổng hợp “đúng N bytes vật lý đã chuyển”.

### 6.3. Cân nhắc GC pinning

Pin một Java array có thể gây hạn chế cho garbage collector di chuyển objects và tăng pause/fragmentation tùy VM. Một thuật toán xử lý ảnh vài chục ms không thể mặc định tốt hơn khi “pin thay copy”; **đo cả GC/latency tail**. Nếu cần xử lý dài, dùng buffer native/direct với ownership rõ hoặc sao chép một lần vào vùng native có lifetime phù hợp.

### 6.4. GetPrimitiveArrayCritical không dành cho việc tùy tiện

~~~cpp
void* pixels = env->GetPrimitiveArrayCritical(
    sourceArray,
    nullptr
);
if (!pixels) return IMAGE_BAD_ARGUMENT;

// ONLY short, bounded native work with critical restrictions.
// Do not block, perform arbitrary JNI calls or hold across async work.

env->ReleasePrimitiveArrayCritical(
    sourceArray,
    pixels,
    JNI_ABORT
);
~~~

JVM **có thể pin hoặc copy** tại critical API; quan trọng nhất là thời gian giữ pointer phải **rất ngắn**, hạn chế các thao tác có thể block hoặc làm GC trì hoãn. Không đưa network, file I/O, mutex waits dài, callback bất đồng bộ, shader compile hay một thuật toán full-HD quá nặng vào critical section chỉ để hy vọng tránh copy. Với lộ trình xử lý video, thử nghiệm direct/native buffers thường rõ ràng hơn.

### 6.5. Đừng nhầm JNI local reference với pixel memory

`jbyteArray` là **reference tới Java object**, không phải `uint8_t*`. Nếu lưu `jobject` qua native call, có thể cần global reference và cơ chế giải phóng, nhưng **global reference không tự làm pointer từ GetByteArrayElements hợp lệ vô hạn**. Đừng giữ `JNIEnv*` để gọi trên thread khác; nó gắn với thread, phải attach/detach theo quy tắc JNI.

## 7. JNI DirectByteBuffer: ít copy rõ ràng hơn, nhưng ai sở hữu bytes?

### 7.1. ByteBuffer.wrap khác allocateDirect

~~~kotlin
val wrapped = java.nio.ByteBuffer.wrap(inputByteArray)
val direct = java.nio.ByteBuffer.allocateDirect(inputByteArray.size)

check(!wrapped.isDirect)
check(direct.isDirect)

// This explicitly COPIES bytes into direct memory:
direct.put(inputByteArray)
direct.flip()
~~~

`ByteBuffer.wrap(array)` tạo heap-backed view, **không phải direct buffer**; JNI `GetDirectBufferAddress` không truy cập backing array theo contract direct. `allocateDirect` cấp vùng direct; nếu source ban đầu là `ByteArray`, `put(byte[])` tạo **một copy rõ ràng**. Báo “0 JNI copy” sau dòng `put` nhưng quên copy này là lỗi benchmark rất phổ biến.

### 7.2. Kotlin contract cho input/output direct

~~~kotlin
package com.example.fieldinspection

import java.nio.ByteBuffer

class NativeDirectImage {
    external fun processDirect(
        input: ByteBuffer,
        output: ByteBuffer,
        width: Int,
        height: Int,
        inputRowBytes: Int,
        outputRowBytes: Int
    ): Int

    companion object {
        init { System.loadLibrary("imagecore") }
    }
}

fun processFrame(
    engine: NativeDirectImage,
    source: ByteBuffer,
    target: ByteBuffer,
    width: Int,
    height: Int,
    sourceStride: Int,
    targetStride: Int
): Int {
    require(source.isDirect && target.isDirect)
    require(!target.isReadOnly)
    require(source !== target)
    // JNI address starts at buffer view start, not current position.
    // Create correctly bounded slices if the payload begins at an offset.
    return engine.processDirect(
        source, target, width, height,
        sourceStride, targetStride
    )
}
~~~

Không truyền buffer sau khi Java/Kotlin đã reuse backing memory cho frame mới, không cho hai async tasks ghi vào `target` đồng thời. `source !== target` chỉ chặn **cùng Java object**, không chứng minh các direct buffer views không alias nhau; contract còn cần kiểm **disjoint storage**. JNI cũng không tự xem `position/limit`; nếu frame nằm trong một vùng con, dùng `slice()` với offsets đúng và kiểm capacity trên view đó.

### 7.3. JNI truy cập backing memory của direct buffer

~~~cpp
#include <jni.h>
#include <cstdint>
#include "image_core.h"

extern "C" JNIEXPORT jint JNICALL
Java_com_example_fieldinspection_NativeDirectImage_processDirect(
    JNIEnv* env,
    jobject /*receiver*/,
    jobject input,
    jobject output,
    jint width,
    jint height,
    jint inputRowBytes,
    jint outputRowBytes
) {
    if (!input || !output || width <= 0 || height <= 0 ||
        inputRowBytes <= 0 || outputRowBytes <= 0) {
        return IMAGE_BAD_ARGUMENT;
    }
    void* src = env->GetDirectBufferAddress(input);
    void* dst = env->GetDirectBufferAddress(output);
    const jlong srcCap = env->GetDirectBufferCapacity(input);
    const jlong dstCap = env->GetDirectBufferCapacity(output);
    if (!src || !dst || srcCap < 0 || dstCap < 0) {
        return IMAGE_BAD_ARGUMENT; // Non-direct / unsupported buffer.
    }
    return image_invert_red_bgra(
        static_cast<const uint8_t*>(src),
        static_cast<size_t>(srcCap),
        static_cast<size_t>(inputRowBytes),
        static_cast<uint8_t*>(dst),
        static_cast<size_t>(dstCap),
        static_cast<size_t>(outputRowBytes),
        static_cast<uint32_t>(width),
        static_cast<uint32_t>(height)
    );
}
~~~

Trong phép thử này không có `GetByteArrayRegion/SetByteArrayRegion` hay `GetByteArrayElements`; **không phát sinh một copy do JNI array API** tại boundary trên những buffer direct đã được chuẩn bị. Nhưng buffer direct có thể đã được cấp bằng cách **copy từ Java array**, hoặc camera output có format khác khiến cần chuyển đổi, hoặc renderer phải copy/upload sau C++.

### 7.4. Truyền con trỏ trực tiếp từ native về Java có rủi ro riêng

JNI `NewDirectByteBuffer(nativePointer, capacity)` có thể tạo view Java tới native allocation, nhưng **Java ByteBuffer không tự biết khi nào C++ sẽ free vùng đó**. Khi JNI/free quá sớm, mọi truy cập sau đó là use-after-free; nếu không bao giờ free, có memory leak. Production cần owner rõ (native handle + explicit `close()`, hoặc scoped wrapper với Cleaner chỉ là phương án dự phòng), khóa đóng khi còn consumer và kiểm reentrancy/concurrency.

### 7.5. Cần giữ input và output sống đến lúc native trả về

Đối với native method **đồng bộ** như trên, caller giữ strong references tới các buffers trong phạm vi lời gọi. Không lưu `uint8_t*` trong `static/global` rồi xử lý sau khi JNI method đã return. Nếu thư viện C++ có API async, phải **retain/pin/copy/transfer ownership** theo hợp đồng riêng; không dùng pointer borrowed từ Java mà không quản lifetime.

### 7.6. Khi nào DirectByteBuffer giúp thật?

Nó có lợi nhất khi **nguồn đã ở native/direct memory** và **đích cũng được consumer native/renderer dùng trực tiếp**. Nếu trước gọi phải `ByteArray → direct.put`, sau gọi lại `direct.get → ByteArray` hoặc `Bitmap`, tổng end-to-end có thể vẫn là **2 copies hoặc nhiều hơn** dù **JNI boundary chỉ truyền con trỏ**. Phải vẽ **toàn pipeline** trước khi tuyên bố tối ưu.

## 8. Android Bitmap: lockPixels không đồng nghĩa toàn pipeline zero-copy

### 8.1. Bitmap và ByteArray là hai representation khác nhau

`Bitmap.copyPixelsToBuffer` có semantics **copy pixels từ bitmap vào buffer**; `copyPixelsFromBuffer` copy ngược. Nếu một JNI pipeline:

~~~text
Bitmap -> copyPixelsToBuffer(direct buffer)
       -> JNI GetDirectBufferAddress
       -> C++ transform into another direct buffer
       -> copyPixelsFromBuffer(output Bitmap)
~~~

thì có **2 app-level pixel buffer transfer operations** trước/sau xử lý, ngay cả khi đoạn JNI **không** gọi `GetByteArrayElements`. Ngoài ra các buffer/bitmap cấp phát, render hoặc GPU upload có chi phí riêng. Không ghi benchmark này là “0 copy” chỉ vì nguồn và đích của native kernel là direct buffers.

### 8.2. NDK jnigraphics: truy cập pixel của Bitmap

Với software `Bitmap` có định dạng hỗ trợ, native code có thể dùng `AndroidBitmap_getInfo`, `AndroidBitmap_lockPixels` và `AndroidBitmap_unlockPixels`:

~~~cpp
#include <jni.h>
#include <android/bitmap.h>
#include <cstdint>

extern "C" JNIEXPORT jint JNICALL
Java_com_example_fieldinspection_BitmapInspector_inspectBitmap(
    JNIEnv* env,
    jobject /*receiver*/,
    jobject bitmap
) {
    if (!bitmap) return -1;
    AndroidBitmapInfo info{};
    if (AndroidBitmap_getInfo(env, bitmap, &info) !=
        ANDROID_BITMAP_RESULT_SUCCESS) return -2;

    // This example accepts an Android RGBA_8888 bitmap,
    // NOT BGRA_8888 expected by our core transform.
    if (info.format != ANDROID_BITMAP_FORMAT_RGBA_8888)
        return -3;
    if (info.width == 0 || info.height == 0 ||
        info.stride < uint64_t(info.width) * 4u)
        return -4;

    void* pixels = nullptr;
    if (AndroidBitmap_lockPixels(env, bitmap, &pixels) !=
        ANDROID_BITMAP_RESULT_SUCCESS) return -5;

    // Pointer is usable only while pixels are locked.
    // Do not call the BGRA core on RGBA data without
    // an explicit format-aware adapter or conversion.
    const bool readable = (pixels != nullptr);

    AndroidBitmap_unlockPixels(env, bitmap);
    return readable ? 0 : -6;
}
~~~

**Quan trọng:** JNI bridge ở đây **chưa thực hiện xử lý ảnh**, chỉ kiểm nguồn pixels để minh họa access không cần `copyPixelsToBuffer` do app gọi. Android `ANDROID_BITMAP_FORMAT_RGBA_8888` là **RGBA**, không phải **BGRA** như lõi ở mục 3; không được trộn mà vẫn bảo cùng thuật toán. Một benchmark công bằng cần chuẩn hóa format **trước điểm bắt đầu đo** hoặc thêm parameter pixel-format và một kernel tương đương đã test. `lockPixels` có thể đồng bộ/mapping/chi phí runtime; không khẳng định 0 physical copies.

### 8.3. Ownership của Bitmap phải được giữ trong vùng lock

`pixels` chỉ có hiệu lực theo contract của `lock/unlock`. Không giữ pointer trong C++ singleton hoặc thread async sau `AndroidBitmap_unlockPixels`; không tự gọi `Bitmap.recycle` khi một GPU/image loader còn dùng nó. Khi source là hardware bitmap hoặc pixel config không hỗ trợ lockPixels tương ứng, cần API/pipeline khác phù hợp; **không** ép bytes tưởng tượng từ Java heap.

### 8.4. Cẩn thận với output Android Bitmap

Đầu ra của `image_invert_red_bgra` yêu cầu một vùng **BGRA** riêng. Nếu muốn hiển thị qua một Android Bitmap **RGBA**, cần một trong hai chiến lược:

- Viết kernel output **RGBA** trực tiếp với mapping channels đúng, bỏ bước convert; đảm bảo so cùng thuật toán và tính conversion costs.
- Thực hiện một bước **BGRA→RGBA** được instrument như format-conversion pass, không âm thầm gọi nó “không có copy”.

Thêm một output bitmap chỉ để hiển thị có thể làm footprint tăng, nhưng mức tăng tùy memory allocator và renderer. Đo riêng **native output buffer → Bitmap/texture**, không gộp vào JNI call duration.

## 9. Android camera: Image.Plane, rowStride, pixelStride và zero-copy khó hơn

### 9.1. ImageReader/CameraX có thể trả planes chứ không phải BGRA packed

Một `Image` hoặc `ImageProxy` của camera thường cung cấp YUV planes. Mỗi plane có `ByteBuffer`, `rowStride`, `pixelStride`; chroma planes có thể interleave, offset và padding. Vì vậy:

~~~kotlin
// Fragment illustrating inspection of an android.media.Image:
val image: android.media.Image = obtainCameraImage()
try {
    for ((index, plane) in image.planes.withIndex()) {
        val buffer = plane.buffer
        val rowStride = plane.rowStride
        val pixelStride = plane.pixelStride
        // Record only bounded, non-sensitive metadata.
        // Do not assume every plane is BGRA or tightly packed.
    }
} finally {
    image.close()
}
~~~

`obtainCameraImage()` là hàm giả định. Trong ứng dụng camera thực, `Image` thường do callback/reader cấp và phải được đóng theo contract để không làm nghẽn camera pipeline. Nếu xử lý async lâu hơn lifetime callback, phải retain/copy/take ownership bằng cơ chế được API hỗ trợ; **không** giữ raw `plane.buffer` rồi close image, sau đó mới đọc.

### 9.2. Direct plane.buffer chưa phải dữ liệu cho kernel BGRA

Một plane YUV direct buffer có thể dùng `GetDirectBufferAddress`, nhưng lõi C++ hiện cần **BGRA interleaved**. Có ít nhất ba lựa chọn:

1. **Chuyển YUV→BGRA trước JNI**, tạo vùng mới; hạch toán conversion và output writes.
2. **Truyền Y/U/V planes + strides vào C++** và để lõi hỗ trợ YUV trực tiếp; thay đổi kernel và tests.
3. Dùng **camera/OS pipeline cung cấp format phù hợp** nếu thiết bị/API cho phép; đo xem có conversion ẩn trong camera stack không.

Không công bố “direct camera frame zero-copy” khi thực tế đã tạo `Bitmap` từ YUV và copy BGRA pixel data trong Java. Ranh giới benchmark phải bắt đầu **từ source của user journey**, không chỉ sau bước có lợi.

### 9.3. AHardwareBuffer và GPU còn nhiều điều kiện

`AHardwareBuffer` có thể hỗ trợ chia sẻ allocation giữa producer/consumer phù hợp, nhưng quyền CPU access phụ thuộc **usage flags, format, mapping, synchronization fences** và API/driver. `AHardwareBuffer_lock` có thể yêu cầu chờ producer hoàn tất; mapping không bảo đảm miễn phí. Buffer đã ở GPU không nhất thiết cho C++ CPU đọc trực tiếp mà không synchronization hoặc chuyển đổi representation.

**Cân nhắc kiến trúc:** nếu phép toán chính là filter theo pixel và frame đã nằm trong GPU texture, có thể dùng GPU compute/render pipeline thay vì buộc download toàn frame về CPU → C++ → upload lên GPU. Tuy nhiên lựa chọn đó chuyển yêu cầu benchmark từ JNI copies sang **GPU/CPU transfer và end-to-end latency**; phải đo riêng.

### 9.4. Camera lifecycle và backpressure

Khi chạy 30 FPS, callback có thể tới khi frame trước chưa xử lý xong. Nếu API dùng chính buffer pool của camera:

- Giữ quá nhiều `Image/ImageProxy` chưa đóng có thể làm nghẽn producer.
- Reuse backing memory sau close gây **use-after-free/ảnh sai** nếu native pointer còn được giữ.
- Copy frame vào native-owned memory có thể là **một bản sao cần thiết** để tách lifetime trong một async queue.
- Giới hạn tối đa frames in flight; có chính sách drop newest/oldest phù hợp.

Đừng hi sinh an toàn buffer để đạt con số copies = 0. Benchmark phải ghi **fps thực, dropped frames, queue depth, frame age** và memory peak.

## 10. Swift Array, Data và Copy-on-Write: điều gì thực sự được truyền?

### 10.1. Swift Array/ContiguousArray

`[UInt8]` thường cung cấp contiguous storage cho `withUnsafeBytes`. Closure cho phép dùng con trỏ trong **thời gian callback**, nhưng **không được lưu lại** và dùng sau khi closure kết thúc. Swift `Array` có **Copy-on-Write**: hai biến có thể chia sẻ buffer cho đến khi một trong chúng bị sửa.

~~~swift
var original: [UInt8] = [10, 20, 30, 40]
var shared = original // May share Array storage.
shared[0] = 99        // Mutation can trigger COW.
// original remains logically unchanged.
~~~

Đừng suy “phép gán mảng tạo 1 full copy ngay” hoặc “không bao giờ copy”. Với phép đo COW, chạy scenario **unique storage** và **shared storage + mutate** riêng; coi runtime allocator/optimization và Swift version là biến thử nghiệm.

### 10.2. Data là container bytes, không phải lúc nào cũng trực tiếp là pixels

`Foundation.Data` là abstraction chứa bytes, có thể được tạo từ file/URL/NSData hoặc memory. `Data.withUnsafeBytes` cung cấp contiguous access **trong closure** nhưng implementation có thể phải materialize/flatten dữ liệu tùy storage. `Data(bytes:count:)` có semantics tạo sở hữu bản dữ liệu mới (copy data), còn `Data(contentsOf:)` có thể đọc và cấp buffer mới. Mặt khác `Data` chứa JPEG đã mã hóa **không phải** BGRA raster để truyền thẳng vào kernel.

Không dùng `UIImage.jpegData(compressionQuality:)` rồi gọi C++ transform BGRA trên kết quả. Phải **decode/normalize pixel format** trước; quá trình này có output allocation và có thể tạo copies khác.

### 10.3. withUnsafeBytes là vùng vay mượn, không phải lifetime dài

~~~swift
import Foundation

func useBytesSynchronously(_ input: Data) -> UInt8? {
    input.withUnsafeBytes {
        (raw: UnsafeRawBufferPointer) -> UInt8? in
        guard let first = raw.first else { return nil }
        return first
    }
}
~~~

Không đặt một `Task.detached` trong closure rồi giữ `raw.baseAddress` để xử lý muộn. Với C++ API async, thiết kế **owned native handle/copy** hoặc giữ lifetime có đồng bộ rõ; Swift borrowed pointer một closure không tự được “giữ sống” bởi GC/ARC bên kia.

### 10.4. Data.withUnsafeMutableBytes có thể làm phát sinh COW

Nếu `Data` bị chia sẻ và một consumer yêu cầu mutable bytes, Foundation có thể phải đảm bảo writable unique storage — có thể phát sinh copy/alloc. Benchmark cần ghi:

| Dữ liệu Swift | Kiểu truy cập | Điều cần quan sát |
| --- | --- | --- |
| Unique `[UInt8]` | Read-only `withUnsafeBytes` | Không yêu cầu explicit full-buffer copy |
| Shared `[UInt8]`, mutate one | `withUnsafeMutableBytes` hoặc subscript | COW có thể tạo full new storage |
| Unique `Data` | Read-only `withUnsafeBytes` | Có thể có representation work |
| Shared `Data` | Mutable `withUnsafeMutableBytes` | Có thể copy để duy trì value semantics |
| `Data(bytes: ptr, count:)` | Create owning Data | Explicit data duplication operation |

Không tự viết giá trị `C_runtime_unknown=0` nếu chỉ có `withUnsafeBytes`. Để giảm bất định, hãy dùng **preallocated contiguous input/output** và kiểm profiler/allocations.

## 11. Swift gọi trực tiếp C API: withUnsafeBytes và output preallocated

### 11.1. Import C header

C ABI ở mục 3 có thể được expose qua bridging header/module map, chẳng hạn:

~~~objc
// Bridging header (illustrative)
#include "image_core.h"
~~~

Khi target Swift có module chứa header, compiler import `image_invert_red_bgra` thành hàm nhận con trỏ và số nguyên tương ứng. Tên symbol, module/header search paths và linker settings phải được cấu hình trong Xcode; không phải cứ đặt code C++ ở Swift file là dùng được.

### 11.2. Hàm Swift gọi đồng bộ trên Data BGRA đã có sẵn

~~~swift
import Foundation

enum BridgeError: Error {
    case invalidDimensions
    case invalidCapacity
    case nullStorage
    case nativeFailure(Int32)
}

func transformBGRAData(
    _ input: Data,
    width: Int,
    height: Int,
    rowBytes: Int
) throws -> Data {
    guard width > 0, height > 0,
          width <= Int(UInt32.max),
          height <= Int(UInt32.max) else {
        throw BridgeError.invalidDimensions
    }
    let (useful, rowOverflow) = width.multipliedReportingOverflow(by: 4)
    guard !rowOverflow, rowBytes >= useful else {
        throw BridgeError.invalidDimensions
    }
    let (allBytes, overflow) = rowBytes.multipliedReportingOverflow(
        by: height
    )
    guard !overflow, allBytes > 0,
          input.count >= allBytes else {
        throw BridgeError.invalidCapacity
    }
    var output = Data(count: allBytes)

    let status: Int32 = input.withUnsafeBytes {
        (srcRaw: UnsafeRawBufferPointer) -> Int32 in
        output.withUnsafeMutableBytes {
            (dstRaw: UnsafeMutableRawBufferPointer) -> Int32 in
            guard let src = srcRaw.baseAddress?
                    .assumingMemoryBound(to: UInt8.self),
                  let dst = dstRaw.baseAddress?
                    .assumingMemoryBound(to: UInt8.self)
            else { return -1 }
            return image_invert_red_bgra(
                src, srcRaw.count, rowBytes,
                dst, dstRaw.count, rowBytes,
                UInt32(width), UInt32(height)
            )
        }
    }
    guard status == 0 else {
        throw BridgeError.nativeFailure(status)
    }
    return output
}
~~~

**Giới hạn quan trọng:**

- Input là **Data chứa BGRA raster**, không phải JPEG/HEIF encoded bytes. Code giả định source/destination không alias, kể cả underlying buffers có thể chia sẻ ở abstraction khác; output `Data(count:)` tạo vùng đích mới.
- Hàm tạo output `Data` mới và C++ ghi vào output: đây là **output storage bắt buộc** của thuật toán, không phải “copy 0 bytes làm mọi thứ miễn phí”.
- `Data.withUnsafeBytes` có thể có chi phí materialization/COW ẩn tùy input representation; **không tuyên bố 0 physical copies** chỉ vì code không gọi `memcpy`.
- `multipliedReportingOverflow` được dùng để tránh lỗi signed integer overflow khi kiểm row size và output allocation. Production còn cần giới hạn số pixels tối đa, đầu vào không tin cậy, output buffer ownership và khả năng `Data(count:)` cấp phát thất bại do tài nguyên thiếu.
- Không `await` giữa lúc lấy con trỏ và gọi C++; phép biến đổi phải hoàn tất trước khi các closures kết thúc.

### 11.3. Mẫu đúng với Array không làm biến mất COW

~~~swift
var output = [UInt8](repeating: 0, count: input.count)
let status = input.withUnsafeBytes { inRaw in
    output.withUnsafeMutableBytes { outRaw in
        // C API uses borrowed pointers synchronously here.
        // Bounds, format, lifetime validated before call.
        callCommonCppWithValidatedPointers(inRaw, outRaw)
    }
}
~~~

`callCommonCppWithValidatedPointers` là pseudocode cho hàm C ABI có validation. Với `Array` được cấp mới output, chưa có lý do tạo staging input copy, nhưng array value semantics/COW và compiler optimizations vẫn cần đo trên runtime cụ thể. Nếu output được chia sẻ trước khi mutate, COW có thể tạo copy.

### 11.4. Swift gọi C++ trực tiếp hay qua Objective-C++?

Swift và C++ có hỗ trợ interoperability với giới hạn tùy Xcode/Swift version, nhưng **C ABI** vẫn là ranh giới đơn giản để so cùng kernel trên Android và iOS:

- Swift → **C function** `image_invert_red_bgra` (cấu hình bridging header/module): tránh một tầng wrapper logic không cần thiết.
- Swift → **Objective-C++ `.mm` wrapper** → C++: phù hợp khi cần quản lý `UIImage/NSData/CVPixelBuffer` và SDK Objective-C; phải audit conversions, ARC và allocations trong wrapper.
- Swift → C++ interoperability trực tiếp: có thể được dùng khi target toolchain hỗ trợ đúng subset/API, nhưng không mặc định tránh mọi copies.

**Số tầng lời gọi không quyết định số bản sao payload**: wrapper có thể chỉ chuyển pointer, hoặc có thể gọi `Data(bytes:)`, `CGContext.draw` rồi tạo nhiều buffers.

## 12. Objective-C++ wrapper: NSData và UIImage khác nhau về chi phí

### 12.1. Một wrapper có thể chỉ chuyển bytes sang C++

Nếu input đã là `NSData` chứa **BGRA raster packed** và output là `NSMutableData` có đủ dung lượng, một Objective-C++ wrapper có thể gọi cùng C ABI:

~~~objc
// ImageBridge.h -- visible to Swift through bridging header
#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN
@interface ImageBridge : NSObject
+ (int)processBGRA:(NSData *)input
             output:(NSMutableData *)output
              width:(NSUInteger)width
             height:(NSUInteger)height
           rowBytes:(NSUInteger)rowBytes;
@end
NS_ASSUME_NONNULL_END
~~~

~~~objc
// ImageBridge.mm -- compiled as Objective-C++
#import "ImageBridge.h"
#include "image_core.h"
#include <limits>
#include <cstdint>

@implementation ImageBridge
+ (int)processBGRA:(NSData *)input
             output:(NSMutableData *)output
              width:(NSUInteger)width
             height:(NSUInteger)height
           rowBytes:(NSUInteger)rowBytes {
    if (width == 0 || height == 0 ||
        width > UINT32_MAX || height > UINT32_MAX) {
        return IMAGE_BAD_ARGUMENT;
    }
    if (width > std::numeric_limits<size_t>::max() / 4 ||
        rowBytes < width * 4) {
        return IMAGE_BAD_ARGUMENT;
    }
    const size_t useful = size_t(width) * 4;
    if (size_t(height - 1) >
        (std::numeric_limits<size_t>::max() - useful) / rowBytes) {
        return IMAGE_BAD_ARGUMENT;
    }
    const size_t required = size_t(height - 1) * rowBytes + useful;
    if ([input length] < required || [output length] < required) {
        return IMAGE_BUFFER_TOO_SMALL;
    }
    return image_invert_red_bgra(
        static_cast<const uint8_t*>([input bytes]),
        size_t([input length]),
        size_t(rowBytes),
        static_cast<uint8_t*>([output mutableBytes]),
        size_t([output length]),
        size_t(rowBytes),
        uint32_t(width),
        uint32_t(height)
    );
}
@end
~~~

Đây là **khung minh họa**, có điều kiện:

- Input phải **tồn tại và không bị mutate** khi native code đọc; output phải là một vùng **riêng biệt** để không alias source.
- `NSData.bytes` và `NSMutableData.mutableBytes` cung cấp pointer tới dữ liệu của object, không yêu cầu app tự `memcpy` trong body wrapper. Nhưng **cách tạo/bridge NSData từ Swift Data có thể đã tạo copy hoặc materialization**, nên cần đo trước khi vào wrapper.
- Wrapper tính minimum capacity bằng phép toán có kiểm **overflow-safe** trước khi truy cập con trỏ. Production còn cần giới hạn **kích thước nguồn tối đa** theo chính sách tài nguyên và kiểm các vùng source/destination **không chồng lấn**, thay vì chỉ chặn kích thước bằng `NSUInteger`.
- File `.mm` dùng C++ interop; header `.h` chỉ expose Objective-C types để Swift import. Module cần link đúng C++ library/framework.

### 12.2. Swift Data bridging có thể ẩn một bước

Ví dụ gọi:

~~~swift
var output = NSMutableData(length: expectedByteCount)!
let inputNSData: NSData = inputData as NSData

let status = ImageBridge.processBGRA(
    inputNSData,
    output: output,
    width: width,
    height: height,
    rowBytes: rowBytes
)
~~~

`inputData as NSData` là **bridge** giữa value type và Foundation object; có thể tránh bản sao ở một representation hoặc cần tạo backing object/bytes ở representation khác. Không báo `C_runtime_unknown=0` khi chưa đo allocations và so output. Việc trả một `NSMutableData` về Swift `Data` bằng bridge/copy sau xử lý cũng là phần phải audit.

### 12.3. UIImage là image object, không phải raw BGRA Data

Các code paths thường gây nhầm:

~~~text
UIImage
  -> cgImage
  -> CGContext bitmap render in BGRA output buffer
  -> NSData/Data wrapper
  -> C++ native kernel
  -> CGImage/UIImage creation for rendering
~~~

`CGContext.draw` vào bitmap buffer là một **rasterization/format-conversion pass**; buffer đó có thể được cấp phát mới và đi qua color-management/orientation operations. Phép đo của wrapper bắt đầu **sau** CGContext sẽ bỏ sót pass này. Nếu đầu vào thật đến từ camera, nên xét dùng `CVPixelBuffer` trực tiếp thay vì chuyển thành `UIImage` rồi lại bóc raw pixels.

### 12.4. Tránh chọn API chỉ vì số tầng ngôn ngữ ít

Một Objective-C++ wrapper kiểm chuẩn pixel format, giữ `CVPixelBuffer` và gọi kernel sync an toàn có thể **ít copy hơn** một lộ trình Swift trực tiếp nhưng phải tạo `Data` mới hai lần; ngược lại wrapper sai còn có thể thêm copies không cần. **Đo theo buffer transitions**, không theo nhãn ngôn ngữ.

## 13. iOS CVPixelBuffer: lockBaseAddress, planes và GPU mapping

### 13.1. CVPixelBuffer có thể là source phù hợp cho C++ CPU

`CVPixelBuffer` đại diện pixel data với backing storage và metadata về pixel format, width, height, bytes per row. Có thể được tạo qua pool, được camera/VideoToolbox/Core Image sử dụng. Khi source là **32BGRA non-planar CPU-accessible buffer**, có thể lock base address và gọi lõi C++ cùng định dạng với benchmark.

**Không** mặc định capture output là 32BGRA: video frames từ camera thường dùng **bi-planar YCbCr/NV12**; yêu cầu output BGRA có thể dẫn đến conversion ở camera/AVFoundation trước khi app nhận callback. Nếu benchmark bắt đầu tại callback BGRA, báo rõ không tính chi phí chuẩn bị đó.

### 13.2. Swift xử lý từ hai CVPixelBuffers đã có sẵn

~~~swift
import CoreVideo
import Foundation

enum PixelBufferBridgeError: Error {
    case invalidGeometryOrFormat
    case lockFailed
    case missingBaseAddress
    case nativeFailure(Int32)
}

func processBGRA(
    source: CVPixelBuffer,
    destination: CVPixelBuffer
) throws {
    guard source !== destination,
          CVPixelBufferGetPixelFormatType(source) ==
              kCVPixelFormatType_32BGRA,
          CVPixelBufferGetPixelFormatType(destination) ==
              kCVPixelFormatType_32BGRA else {
        throw PixelBufferBridgeError.invalidGeometryOrFormat
    }

    let width = CVPixelBufferGetWidth(source)
    let height = CVPixelBufferGetHeight(source)
    guard width > 0, height > 0,
          CVPixelBufferGetWidth(destination) == width,
          CVPixelBufferGetHeight(destination) == height,
          width <= Int(UInt32.max),
          height <= Int(UInt32.max) else {
        throw PixelBufferBridgeError.invalidGeometryOrFormat
    }
    let srcRow = CVPixelBufferGetBytesPerRow(source)
    let dstRow = CVPixelBufferGetBytesPerRow(destination)

    guard CVPixelBufferLockBaseAddress(
        source, .readOnly
    ) == kCVReturnSuccess else {
        throw PixelBufferBridgeError.lockFailed
    }
    defer {
        CVPixelBufferUnlockBaseAddress(source, .readOnly)
    }
    guard CVPixelBufferLockBaseAddress(
        destination, []
    ) == kCVReturnSuccess else {
        throw PixelBufferBridgeError.lockFailed
    }
    defer {
        CVPixelBufferUnlockBaseAddress(destination, [])
    }

    guard let rawSource = CVPixelBufferGetBaseAddress(source),
          let rawDestination =
            CVPixelBufferGetBaseAddress(destination) else {
        throw PixelBufferBridgeError.missingBaseAddress
    }
    let status = image_invert_red_bgra(
        rawSource.assumingMemoryBound(to: UInt8.self),
        CVPixelBufferGetDataSize(source),
        srcRow,
        rawDestination.assumingMemoryBound(to: UInt8.self),
        CVPixelBufferGetDataSize(destination),
        dstRow,
        UInt32(width),
        UInt32(height)
    )
    guard status == 0 else {
        throw PixelBufferBridgeError.nativeFailure(status)
    }
}
~~~

**Điều kiện:** function cần được build với C ABI đã import; sử dụng **non-planar** 32BGRA buffers có base address CPU-readable, **source/destination là allocations riêng** (identity check chưa chứng minh không share backing), có bounds đúng theo `rowBytes/dataSize`. Một số pixel buffers/backend có storage/synchronization restrictions khiến lock thất bại hoặc access không được cung cấp; phải báo lỗi thay vì ép con trỏ.

### 13.3. Lock/unlock không tự hứa không copy vật lý

`CVPixelBufferLockBaseAddress` là cơ chế bảo đảm truy cập CPU theo contract và đồng bộ backing storage cần thiết; lock có thể có chi phí flush/sync/mapping tùy memory type và pipeline. Một C++ kernel truy cập con trỏ sau lock có thể tránh **explicit `Data(bytes:)` copy** ở Swift wrapper, nhưng không được báo “0 camera→CPU→GPU copies”.

Đo riêng:

1. Chi phí **camera capture format** và có conversion YUV→BGRA không.
2. `CVPixelBufferLockBaseAddress/Unlock` latency.
3. C++ kernel processing time khi memory đã lock.
4. Render/Metal/CGImage integration sau output.

### 13.4. CVPixelBuffer planar là bài toán khác

Với NV12/bi-planar pixel buffer, `CVPixelBufferIsPlanar` trả true; dùng `CVPixelBufferGetBaseAddressOfPlane` và `CVPixelBufferGetBytesPerRowOfPlane` cho từng plane khi lock. Không truyền con trỏ Y plane vào hàm `image_invert_red_bgra` và bỏ qua UV planes. Thiết kế kernel YUV riêng có thể giảm conversion nhưng phải kiểm **color range, chroma sampling, orientation và stride**.

### 13.5. CVPixelBufferPool và output ownership

`CVPixelBufferPool` giúp tái sử dụng output allocations thay vì cấp mới mỗi frame. Nhưng pool không cho phép ghi output buffer khi một renderer/encoder còn dùng nó; cần mô hình **consumer lifetime/synchronization** rõ. Giới hạn số frames in flight để không làm pool tăng đột biến. Nếu output từ pool bị retain qua nhiều frames, đó có thể là **giữ bộ nhớ hợp lệ nhưng đắt**, không nhất thiết leak.

### 13.6. Metal texture và GPU-only pipeline

Một buffer ở CPU accessible không đồng nghĩa có thể render ngay mà không upload/sync; texture cache có thể map/bridge tài nguyên tương thích nhưng format và driver policy quyết định chi phí thực. Với thuật toán filter đơn giản, có thể so **C++ CPU kernel + bridges** và **Metal compute/fragment filter** end-to-end; phải đo frame age, GPU time và energy, không chỉ số `memcpy` phía CPU.

## 14. Đặt bộ đếm copies thế nào để không tự đánh lừa?

### 14.1. Chỉ số riêng cho từng nguồn quan sát

Xây một report gồm:

~~~text
run_id
platform / device / app_build / toolchain
pixel_format / width / height / src_stride / dst_stride
source_representation / destination_representation
explicit_app_copy_calls
explicit_app_copy_payload_bytes
jni_array_acquire_was_copy (true/false/unknown)
swift_cow_or_flatten_observed (yes/no/unknown)
native_allocated_bytes_peak
decoded_or_conversion_buffer_count
cpu_processing_duration_ns
boundary_call_duration_ns
end_to_end_frame_latency_ns
process_peak_memory / graphics_peak_memory
result_checksum / correctness
~~~

**Không** gộp cờ `JNI isCopy` và tổng `memcpy` thành “number of physical DRAM copies”. Thay vào đó báo **các thành phần quan sát được và phần chưa biết**.

### 14.2. Instrument copies do code app chủ động gọi

Một wrapper C++ cho `memcpy` có thể đếm khi **team sở hữu callsite**:

~~~cpp
#include <cstdint>
#include <cstring>
#include <atomic>

struct CopyCounters {
    std::atomic<uint64_t> calls{0};
    std::atomic<uint64_t> payloadBytes{0};
};

bool instrumented_copy(
    void* dst, const void* src,
    size_t n, CopyCounters& counters
) {
    if (!dst || !src) return false;
    // Code contract requires valid, non-overlapping ranges.
    std::memcpy(dst, src, n);
    counters.calls.fetch_add(1, std::memory_order_relaxed);
    counters.payloadBytes.fetch_add(n, std::memory_order_relaxed);
    return true;
}
~~~

**Phạm vi:** chỉ đếm `instrumented_copy` do app gọi, không đếm mọi calls của Foundation, VM, camera driver, decoder hoặc OS. Với `memmove`, dùng wrapper riêng và ghi copy class. `std::memcpy` có thể được compiler inline/vectorize; counter vẫn là **requested logical copy operation**, không phải số lệnh machine copy. Trong benchmark latency thuần túy, overhead atomics có thể làm sai số: chạy mode **instrumented** tách khỏi mode **timing-only**, hoặc aggregate per-thread/per-batch.

### 14.3. Counter cho Java/Kotlin copies

~~~kotlin
data class CopyEvent(
    val stage: String,
    val payloadBytes: Long,
    val kind: String // "EXPLICIT", "VM_REPORTED", "UNKNOWN"
)

fun copyToDirect(
    source: ByteArray,
    target: java.nio.ByteBuffer,
    events: MutableList<CopyEvent>
) {
    require(target.isDirect)
    require(target.remaining() >= source.size)
    target.put(source)
    events += CopyEvent(
        "heap_array_to_direct",
        source.size.toLong(),
        "EXPLICIT"
    )
}
~~~

Đây là code dùng **test-only events**; trong sản phẩm, không tạo `MutableList` event vô hạn ở mỗi frame. Ghi counters theo batch, không log raw frame data hoặc identifiers nhạy cảm. Nếu `put` ném exception trước khi hoàn tất, counter **không** được ghi như một successful full copy.

### 14.4. Counter cho JNI array methods

Ghi hợp đồng:

~~~text
GetByteArrayRegion(src, length=S):
  explicit/requested byte transfer S

SetByteArrayRegion(dst, length=S):
  explicit/requested byte transfer S

GetByteArrayElements:
  JNI isCopy=true  -> VM-reported copy for this array access
  JNI isCopy=false -> pinned/direct array access reported
  JNI isCopy absent or inaccessible -> unknown

DirectBuffer address:
  no JNI array-region copy at this call
  source materialization and downstream destination = separately measured
~~~

Không giả `GetByteArrayElements(isCopy=true)` chính xác bằng một CPU `memcpy(S)` có thể đếm qua app wrapper. Cũng không tự tin `JNI_ABORT` hủy mọi staging allocation ngay lập tức; dựa API contract cho release, profiler cho allocations.

### 14.5. Swift COW và Foundation internals khó đo từ code mắt thường

Trong Swift, có thể instrument những bước **app trực tiếp gọi**: `Data(bytes:count:)`, `Array(...)` tạo mảng mới, `memcpy` ở native layer, `CGContext.draw` vào output buffer. Nhưng copies do **COW, bridge Data↔NSData, Foundation contiguous materialization** có thể không có callback do app kiểm soát. Dùng Instruments Allocations/VM/Time Profiler và kiểm pointer/storage behavior như **bằng chứng hỗ trợ**, chứ không khẳng định “COW xảy ra đúng một lần theo mọi version Swift”.

### 14.6. Không dùng pointer equality làm bằng chứng duy nhất

So hai pointer bằng nhau **trong một phạm vi sống hợp lệ** có thể cho thấy đang cùng base address trong thời điểm đó, nhưng:

- Pointer có thể bị allocator tái sử dụng sau free.
- Một view có offset/stride khác nhưng chung backing allocation.
- Runtime có thể copy ở trước/sau điểm bạn lấy địa chỉ.
- GPU/driver copies không lộ ở địa chỉ CPU này.

Một báo cáo copy tốt kết hợp **API semantics, instrumentation callsites, allocator/profiler trace, memory/latency và end-to-end correctness**.

### 14.7. Phân biệt bytes copied và bytes allocated

`malloc(8 MiB)` tạo vùng đích mới nhưng chưa copy nguồn. `memset(8 MiB)` ghi 8 MiB nhưng không sao chép payload từ nguồn; `CGContext.draw` có thể là conversion/render pass, không phải một memcpy đơn giản. Vì vậy:

| Metric | Ví dụ |
| --- | --- |
| **Allocated bytes** | Một output `Data(count: S)` được cấp phát |
| **Copied payload bytes** | `memcpy(dst, src, S)` |
| **Mandatory processing writes** | C++ ghi `R'=255-R` vào output |
| **Memory traffic** | Reads/writes qua CPU caches/DRAM/GPU, cần profiler phần cứng nếu có |

Không cộng chúng thành một đại lượng duy nhất tên “số lần copy” nếu muốn so JVM và Swift một cách khoa học.

## 15. Thiết kế benchmark công bằng cho JNI và Swift wrapper

### 15.1. Ba phạm vi phải báo tách biệt

| Phạm vi | Bắt đầu | Kết thúc | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **Core-only** | Native input/output đã cấp, cùng format | C++ kernel return | Thuật toán C++ tự mất bao lâu? |
| **Boundary-only** | Input/output representation đã chuẩn bị | JNI/Swift C call return | ABI/adapter có chi phí bao nhiêu và có copy rõ ràng không? |
| **End-to-end** | Android camera/Bitmap hoặc iOS camera/UIImage | UI-visible image hoặc output file | Toàn pipeline có bao nhiêu conversion/allocations/copies/latency? |

Nếu Android đo từ `ByteArray` còn iOS đo từ `CVPixelBuffer` CPU-accessible, so trực tiếp thời gian sẽ không phản ánh một **phép thử input tương đương**. Cần chạy ít nhất một case **cùng BGRA packed buffer đã tồn tại** để cô lập bridge; sau đó mới đo các nguồn thực sự khác nhau bằng end-to-end test riêng.

### 15.2. Bảng các pipeline so sánh

| Biến thể | Android/iOS input | Các copy do app yêu cầu trong đoạn đo | Output |
| --- | --- | --- | --- |
| **NATIVE_BASE** | Native BGRA pointer | **0** extra staging | Native preallocated buffer |
| **JNI_REGION** | Java `ByteArray` | `GetByteArrayRegion` + `SetByteArrayRegion`: **2** logical full-frame copies nếu packed | Java `ByteArray` |
| **JNI_ELEMENTS** | Java `ByteArray` | **0 explicit app staging**, VM có thể pin/copy; ghi `isCopy` mỗi access | Java array/native output theo contract |
| **JNI_DIRECT_READY** | Direct buffers **đã tồn tại** | **0 JNI array copies** | Direct output buffer |
| **JNI_DIRECT_FROM_ARRAY** | Java array → direct.put | **1** copy để tạo input direct, output consumer tùy contract | Direct output buffer |
| **SWIFT_DATA_READY** | `Data` BGRA liên tục hợp lệ → C API | **0 explicit staging** trong closure; COW/materialization có thể xảy ra | Preallocated Data output |
| **SWIFT_NSBRIDGE** | Swift Data → NSData → Obj-C++ | **Không xác định** cho Data bridge; wrapper không tự `memcpy` | NSMutableData |
| **SWIFT_PIXELBUFFER** | CPU-accessible 32BGRA CVPixelBuffers đã tồn tại | **0 explicit Data copies** trong wrapper | Separate CVPixelBuffer |
| **SWIFT_UIIMAGE_CONTEXT** | UIImage → bitmap CGContext | **Một rasterization/conversion pass hoặc nhiều** tùy design; không gộp copy vào ABI | UIImage/CGImage output |

Những con số trong bảng là **phân tích API/callsite dưới giả định**, không phải phép đo thực tế trên thiết bị. Đặc biệt `JNI_ELEMENTS` không có một số copies cố định; phải ghi mỗi `isCopy` và kiểm release mode. Đối với `JNI_DIRECT_READY`, không cộng một copy để khởi tạo buffer **nằm ngoài phạm vi**; còn với end-to-end test phải tính đầy đủ.

### 15.3. Tách biến chuẩn bị input/output khỏi thời gian call

Ví dụ quy trình:

~~~text
SETUP (not timed in boundary-only test):
  allocate source and destination
  fill source with deterministic pixels
  ensure expected stride/format
  confirm input/output storage is disjoint
  warm up JNI/Swift/native code

TIMED:
  record monotonic start
  perform exactly one bridge + C++ transform
  record monotonic end

AFTER TIMED:
  validate all output bytes/rows
  record checksum/reference comparison
  collect copy counters / heap / OS profiler data
~~~

Nếu benchmark “full journey” thì **source creation/format conversion/target creation** phải nằm trong measured region tương ứng; đừng tắt chúng một cách tùy tiện chỉ vì pipeline Android thêm chi phí. Báo rõ tên measurement mode.

### 15.4. Warm-up trước khi ghi kết quả

- Android: Class loading, JNI symbol resolution, ART JIT, native library initialization, page faults ban đầu có thể ảnh hưởng lần đầu.
- Swift/iOS: module initialization, ARC/allocator caches, cold page faults và image pipeline configuration có thể ảnh hưởng.
- Native C++: CPU caches, thread scheduling, SIMD dispatch/branch predictors và memory frequency thay đổi.
- GPU/camera: capture/render pipelines có initialization, buffers pools và synchronization riêng.

Chạy **warm-up 30–100 lần** là điểm khởi đầu minh họa, không phải chuẩn bắt buộc. Với workload frame lớn, cân nhắc thời gian đo đủ dài nhưng tránh thermal throttling làm số cuối không so được số đầu. Báo số thực sự dùng và nhiệt/OS conditions nếu quan sát được.

### 15.5. Không đo bằng wall clock

Android:

~~~kotlin
import android.os.SystemClock

val startNs = SystemClock.elapsedRealtimeNanos()
val status = engine.processDirect(
    input, output, width, height, srcStride, dstStride
)
val elapsedNs = SystemClock.elapsedRealtimeNanos() - startNs
check(status == 0)
~~~

iOS:

~~~swift
import Foundation

let clock = ContinuousClock()
let start = clock.now
let status = invokeBridgeSynchronous()
let duration = start.duration(to: clock.now)
precondition(status == 0)
~~~

`invokeBridgeSynchronous` là hàm giả định. Thời gian đo bằng **monotonic clock**, không bằng timestamp từ server hay `Date()` có thể bị điều chỉnh. Với một JNI call chỉ vài microseconds, timer overhead đáng kể: cần **batch nhiều calls** và biết mình đang đo tổng thời gian/bình quân hay percentile theo từng call.

### 15.6. Đo p50/p95/p99, không chỉ một số trung bình

Mỗi biến thể nên có:

~~~text
platform, device, OS, build, optimization flags
pipeline name, pixel format, dimensions, strides
N warmups, N measurements, repetitions/batches
median/p50 latency, p95 latency, p99 latency
min/max with outlier policy documented
explicit copy calls, bytes, VM isCopy observation
peak memory, allocations, GC/ARC samples
thread/CPU frequency/thermal conditions if available
output correctness hash or pixel-by-pixel comparison
~~~

Một **p95** của 100 mẫu có thể biến động; báo phân phối và lặp lại nhiều runs thay vì chọn lần nhanh nhất. Nếu thuật toán xử lý 8 MiB frame, microbenchmark rất dễ chịu ảnh hưởng CPU cache; so **hot cache vs cold working set** theo hai kịch bản riêng và mô tả.

### 15.7. Core-only baseline và phân rã latency

Giả sử:

\[
T_{\text{E2E}} =
T_{\text{prepare}}+
T_{\text{bridge}}+
T_{\text{core}}+
T_{\text{publish}}+
T_{\text{cleanup}}.
\]

Các giai đoạn có thể chồng lấn trong pipeline bất đồng bộ, nên phép cộng chỉ đúng như **mô hình tuần tự đơn giản**. Khi so:

- `NATIVE_BASE` cho thời gian core C++.
- `JNI_DIRECT_READY` hoặc `SWIFT_DATA_READY` cho chi phí boundary trong điều kiện input/output đã cấp.
- `JNI_REGION` và `UIImage_CONTEXT` cho những đường có explicit data movement hoặc conversion.
- `END_TO_END` mới quyết định UX và pin/battery thực.

Không trừ hai median một cách cơ học rồi gọi đó là “chính xác JNI overhead”; distributions, cache effect và scheduler có thể khác. Báo **ước lượng** với giới hạn.

### 15.8. Phải có anti-optimization guard

Compiler có thể bỏ phần computation nếu output không được quan sát hoặc benchmark chỉ ghi vào vùng không dùng. Đảm bảo:

1. Đầu vào thay đổi một cách deterministic theo seed, không phải tất cả 0.
2. Output được kiểm **sau** vùng timing qua checksum/so từng pixel với reference.
3. C++ kernel thực sự được gọi và không bị bypass trong release optimization.
4. Validation không chiếm phần lớn vùng timing nếu mục tiêu là bridge cost.
5. Không cố tạo benchmark có target input/output alias trái hợp đồng chỉ để nhanh.

Nếu cần native baseline, compile cùng optimization flags và cùng thuật toán; không so debug-native với release-JNI.

### 15.9. So trên cùng thiết bị trước, giữa thiết bị sau

Kết luận hợp lệ thường là: **“Trên Android device X, JNI_DIRECT_READY nhanh hơn JNI_REGION Y% trong điều kiện và samples này”**, rồi **“Trên iOS device Z, SWIFT_PIXELBUFFER so với SWIFT_NSBRIDGE có phân phối latency…”**. Không nên khẳng định Swift bridge “nhanh hơn JNI” chỉ vì so một iPhone cao cấp với Android cấu hình thấp.

## 16. Công cụ profile, trace và kiểm copies ở nhiều tầng

### 16.1. Android: CPU profiler, Memory Profiler và System Trace

Đặt câu hỏi trước khi mở công cụ:

| Công cụ | Quan sát phù hợp | Giới hạn |
| --- | --- | --- |
| Android Studio CPU Profiler | Native/JNI call stacks, CPU hotspots | Sampling không thấy mọi copy nhỏ |
| Android Studio Memory Profiler | Java/Kotlin/native allocations, heap trends | GPU/driver resources không luôn hiện đầy đủ |
| Perfetto/System Trace | Scheduling, CPU activity, frame timing, I/O | Không tự đếm mỗi logical `memcpy` |
| `dumpsys meminfo` | Tổng quan PSS/heap/graphics theo OS | Không xác định ownership của từng frame |
| CheckJNI | Phát hiện nhiều kiểu JNI API misuse | Không phải profiler định lượng copies |
| ASan/HWASan (khi hỗ trợ) | Native buffer overflow/UAF | Có overhead; không dùng số latency làm performance benchmark |
| ART GC logs/debuggers | GC pressure/cancellation/pinning symptoms | Không chứng minh mọi `GetByteArrayElements` đã copy |

**Khuyến nghị:** chạy **validation/instrumented build** để phát hiện lỗi JNI/ownership; chạy **optimized timing build** để đo performance. Đừng so throughput khi ASan bật với throughput bình thường rồi quy khác biệt cho C++ core.

### 16.2. iOS: Instruments Allocations, VM Tracker và Time Profiler

| Công cụ | Quan sát phù hợp | Cần lưu ý |
| --- | --- | --- |
| Instruments Allocations | Số/kích thước allocations, lifetime, spikes | Allocation không đồng nghĩa copy payload |
| Instruments Leaks / Xcode Memory Graph | Retain cycle, leaked buffers/wrappers | Một cache/pool giữ memory có chủ đích chưa chắc leak |
| VM Tracker | Virtual memory regions, native/graphics allocation trends | Không bảo đảm tách mọi physical DMA copy |
| Time Profiler | Hot functions như `memcpy`, `CGContext.draw`, C++ kernel | Compiler inline/optimized paths có thể khó quy |
| Metal System Trace/GPU tools | GPU events, CPU-GPU synchronization và transfer-related costs | Không tự chuyển tất cả thành “JNI/Swift copy count” |
| Thread Sanitizer/Address Sanitizer (khi hỗ trợ) | Race/use-after-free trong native/wrapper | Instrumentation thay timing; đo performance riêng |

Một spike `Allocations` ~8 MiB có thể do tạo output cần thiết, không phải thêm một bản sao dư. Cần biết **buffer cũ có còn tồn tại và data đã được copy từ đâu**.

### 16.3. Static code audit đi cùng dynamic profiling

Tìm các callsites do team sở hữu:

~~~text
Android/Kotlin:
  Bitmap.copyPixelsToBuffer / copyPixelsFromBuffer
  ByteBuffer.put(byte[])
  ByteArray.copyOf / System.arraycopy
  Bitmap.createScaledBitmap
  JPEG decode -> Bitmap -> direct buffer

JNI/C++:
  GetByteArrayRegion / SetByteArrayRegion
  GetByteArrayElements / Release...
  std::memcpy / std::memmove / std::copy
  temporary std::vector allocations
  GetDirectBufferAddress / AndroidBitmap_lockPixels

Swift/iOS:
  Data(bytes:count:)
  Data/NSData bridging
  Array.copying, COW mutation
  CGContext.draw / CGImage conversion
  CVPixelBufferLockBaseAddress / pool allocation
  memcpy/memmove in Objective-C++
~~~

Audit này tìm **các điểm khả nghi** để instrument; không cho ra số physical copies tự động. Với thư viện bên thứ ba, có thể phải dùng trace/memory observations hoặc đọc documentation hợp lệ thay vì đo source code không sở hữu.

### 16.4. Debug metadata cần ít và không nhạy cảm

Một event có thể chứa:

~~~json
{
  "event": "native.image.stage_completed",
  "pipeline": "JNI_REGION",
  "width": 1920,
  "height": 1080,
  "format": "BGRA8888",
  "copy_stage": "JNI_SET_ARRAY_REGION",
  "requested_bytes": 8294400,
  "run_id": "run-buffer-042"
}
~~~

Không log raw frame pixels, EXIF GPS, nội dung biên bản, access token hoặc file path chứa thông tin người dùng. Trên CI tests chỉ dùng synthetic image data; profiler artifacts và heap dumps vẫn có thể chứa bộ nhớ riêng tư nếu chạy trên tài khoản thật.

### 16.5. Hardware counters không luôn sẵn

DRAM bandwidth và cache misses có thể được đo bằng hardware counters khi device/toolchain cho phép, nhưng **không phải mọi Android/iOS phiên bản cấp quyền giống nhau**. Nếu không có quyền, ghi **“physical memory traffic: not measured”**, không suy từ `C_app × S × 2` thành dữ liệu thiết bị thực. Correlation theo vùng timing, trace và native allocations là chứng cứ phụ trợ có thể có.

### 16.6. Đặc biệt chú ý CPU ↔ GPU

Một frame có thể tồn tại ở:

~~~text
Camera/decoder hardware buffer
    -> mapped CPU pixels
    -> C++ output
    -> GPU texture
    -> displayed layer
~~~

`GetDirectBufferAddress` và `withUnsafeBytes` có thể tránh **một lượt copy tại language boundary** nhưng không giúp tránh **CPU→GPU upload**. Nếu upload/format conversion mới là phần đắt nhất, quyết định kiến trúc có thể là xử lý ở GPU hoặc dùng shared allocation đúng capability, không chỉ đổi JNI `ByteArray` thành direct buffer.

## 17. An toàn bộ nhớ, concurrency và lifecycle khi giảm copies

### 17.1. Không giữ borrowed pointer sau khi scope kết thúc

| API | Vòng đời tối thiểu an toàn |
| --- | --- |
| `GetByteArrayElements` | Từ acquire đến `ReleaseByteArrayElements` đúng mode |
| `GetPrimitiveArrayCritical` | Critical region ngắn, không block/async |
| `GetDirectBufferAddress` | Trong thời gian backing native/direct buffer còn sống, không bị free/reused |
| `AndroidBitmap_lockPixels` | Chỉ khi Bitmap đang lock, đến `unlockPixels` |
| `Data/Array.withUnsafeBytes` | Chỉ trong closure, không lưu pointer sang Task/queue |
| `CVPixelBufferLockBaseAddress` | Trong vùng lock/unlock và backing buffer còn được sở hữu |

**Chú ý:** một pointer có giá trị số hợp lệ chưa đủ; nếu nguồn đã bị free/được reuse, truy cập có thể đọc dữ liệu mới, crash hoặc làm lộ nội dung khác.

### 17.2. Ownership explicit cho async C++ API

Nếu thư viện C++ cần xử lý sau khi Kotlin/Swift caller return:

- **Transfer ownership:** cấp native-owned buffer/handle và chuyển quyền theo API có `close/release`.
- **Retain with managed owner:** giữ `AHardwareBuffer/CVPixelBuffer` hoặc loại backing storage có retain/release được API bảo đảm, đồng bộ producer/consumer.
- **Copy once for isolation:** một lượt copy có thể cần thiết khi camera buffer sắp reuse, rồi xử lý queue an toàn.
- **Never:** lưu `UnsafeRawPointer` từ closure Swift hoặc `jbyte*` sau JNI release vào queue async không có ownership.

Thêm một copy **để bảo đảm tính đúng đắn** vẫn có thể là lựa chọn tối ưu tổng thể nếu tránh UAF/crash và giảm OS resource contention.

### 17.3. Java/Kotlin lifetime và thread safety

JNI local references có thời hạn theo native call; global refs giữ Java object nhưng **không tự pin backing pixels**. Native worker thread phải attach JVM, dùng `JNIEnv*` riêng thread theo contract. Không truyền một `JNIEnv*` lấy từ UI thread sang worker rồi sử dụng sau callback.

Khi một Java direct buffer được reuse cho frame sau, không được có native code đang đọc frame cũ trên cùng allocation. Cần **fence/ownership state hoặc ring buffer** có chỉ số slot và reference counts.

### 17.4. Swift ARC/COW và thread boundaries

Swift Data/Array dùng value semantics: việc truyền giá trị không nhất thiết copy ngay, nhưng mutation có thể thực hiện COW. Với `CVPixelBuffer`, ARC/Core Foundation retain có thể giữ backing memory, song **buffer vẫn cần lock/synchronization** theo producer/consumer contract. Nếu wrapper dùng closure capture mạnh giữ view/controller lâu, leak memory ảnh có thể làm sai phép đo peak.

### 17.5. Overflow, capacity và overlapping storage

Các lỗi hay gặp:

- `width * height * 4` tính bằng signed 32-bit dẫn đến overflow.
- `rowBytes < width*4` nhưng vẫn đọc pixels.
- Chỉ kiểm `capacity >= width*height*4`, bỏ qua padded stride.
- C++ nhận hai overlapping views rồi xử lý như độc lập.
- JNI `GetDirectBufferAddress` null nhưng vẫn dereference.
- `NSData/Data` trống, `baseAddress == nil`, nhưng wrapper vẫn gọi native.
- Output `ByteBuffer` read-only nhưng JNI ghi thẳng qua pointer.
- Một async job giữ source sau `Image.close/AndroidBitmap_unlockPixels/CVPixelBufferUnlockBaseAddress`.

Các checks phải nằm **trước mọi dereference**. Không xử lý overflow bằng “giới hạn 4K UI” nếu input còn có thể đến từ file/SDK khác; các domain trust boundaries cần validation riêng.

### 17.6. Race detector không thay benchmark timing

AddressSanitizer/HWASan, Thread Sanitizer và CheckJNI có thể phát hiện vấn đề an toàn rất quan trọng. Tuy nhiên overhead đo đạc làm thay đổi allocations, scheduling và throughput. **Tách acceptance**:

1. **Correctness/security suite** với sanitizers/tooling khi hỗ trợ.
2. **Performance suite** trên optimized binary với profiling có kiểm soát.
3. **End-to-end UX suite** kiểm frame rate, image fidelity, lifecycle và resource usage.

Nếu chỉ một phiên chạy với sanitizer thấy pipeline chậm hơn, không đủ kết luận design copy hiện tại kém.

### 17.7. Một frame bị drop không phải sự thất bại nếu policy cho phép

Camera live preview có thể ưu tiên **latest-frame** và bỏ frame cũ khi queue quá tải; chụp ảnh biên bản cần mọi ảnh đã xác nhận được giữ bền. Khi benchmark video:

~~~text
input frame rate       = 30 FPS target
processed frame rate   = actual accepted frames
dropped frame count    = measured
max in-flight buffers  = configured + observed
frame age p95          = capture-to-result latency
copy calls/frame       = per processed frame
copy bytes/second      = per actual throughput
~~~

Không báo copies/s giảm là “tốt” nếu thực tế app **đã drop một nửa frames** và ảnh preview bị trễ.

## 18. Tối ưu theo bằng chứng, không theo khẩu hiệu zero-copy

### 18.1. Thứ tự cải thiện thường có hiệu quả

1. **Giữ format đúng:** tránh biến đổi YUV→Bitmap→ByteArray→BGRA nếu lõi hỗ trợ nguồn khác hoặc chọn pixel format phù hợp từ producer.
2. **Tránh full-resolution không cần:** decode/resize theo mục đích trước khi gọi kernel nếu sản phẩm không cần toàn bộ pixels.
3. **Dùng buffer đã có:** `DirectByteBuffer`, `CVPixelBuffer`, native memory/AndroidBitmap pixels khi điều kiện support.
4. **Preallocate và pool:** tránh alloc/free toàn khung mỗi frame, quản ownership/ring buffer.
5. **Bỏ staging dư:** thay `GetByteArrayRegion` bằng pointer access phù hợp khi life/GC constraints cho phép.
6. **Batch bridge calls:** nếu thuật toán được gọi per pixel từ Kotlin/Swift, gom thành một call per frame hoặc vùng lớn.
7. **Cân nhắc GPU path:** nếu CPU-GPU transfer mới là bottleneck.

Không áp dụng tất cả thay đổi cùng lúc; profiling trước/sau với cùng fixture để biết bước nào tạo giá trị.

### 18.2. Zero-copy có thể tăng chi phí synchronization

Giữ camera buffer pinned/locked lâu để “0 copy” có thể làm producer hết buffer, GC chậm hoặc GPU block. Một copy ngắn để chuyển sang native-owned output có thể giảm **latency tail** và tăng throughput tổng. Vì vậy quyết định chọn pipeline phải xét:

| Tiêu chí | Direct/shared memory | Copy-once owned staging |
| --- | --- | --- |
| CPU copy payload | Thấp hơn trong đoạn được chia sẻ | Có một lượt copy rõ ràng |
| Ownership complexity | Cao, phải synchronize và retain | Dễ tách lifetime |
| GC/camera pressure | Có thể cao nếu pin/lock lâu | Có thể giảm nhờ trả buffer producer nhanh |
| Peak memory | Có thể thấp, nhưng còn GPU/OS | Cao hơn do staging |
| Async processing | Cần owner/fences rõ | Native-owned copy thuận lợi hơn |
| Debug complexity | Có alias/UAF/race đặc thù | Dễ đếm copies, vẫn phải quản pool |

Kết quả cuối là **trade-off có số đo**, không phải cuộc thi “ai có 0 copy” bằng mọi giá.

### 18.3. Tối ưu bộ đệm nhiều frames

Nếu xử lý 30 FPS, một buffer input và một output không thể bị 30 callbacks cùng dùng khi thuật toán chưa hoàn tất. Có thể dùng **ring buffer 2–4 slots** theo concurrency thực tế, với trạng thái `FREE/WRITING/PROCESSING/READY/IN_USE`. Mỗi slot có ownership rõ; không tái sử dụng cho frame mới khi GPU/UI/native task còn đọc.

Pool tạo thêm **allocated capacity**, không nhất thiết copy payload. Đo peak slots in use, queue length và dropped frames.

### 18.4. Đọc output đúng nơi cần

Nếu native output được renderer/computer-vision consumer khác dùng trực tiếp, giữ direct output có thể tránh một copy. Nếu UI framework yêu cầu `Bitmap/UIImage/CGImage`, output representation cần được kết nối qua API có ownership rõ; có thể cần upload/conversion copy. Không ép renderer dùng một dangling pointer chỉ để giữ thống kê copy thấp.

### 18.5. Nên tách hai báo cáo

**Báo cáo adapter microbenchmark**: số copies có thể đếm, capacity, VM flags, latency core/bridge, allocations. 

**Báo cáo sản phẩm**: FPS, frame latency, OOM, CPU/GPU load, power, đúng màu/orientation, upload/recovery và privacy. Một pipeline có microbenchmark tốt nhưng ảnh sai màu vì RGBA/BGRA nhầm hoặc treo camera vì không đóng frame **không đạt yêu cầu**.

## 19. Hai mươi bốn phản mẫu khi đo và giảm copy bộ đệm ảnh

### 19.1. “Có JNI call nghĩa là Java luôn copy mảng”

**Sai:** JNI truyền object/reference và arguments; payload có copy hay không phụ thuộc API và representation. **Sửa:** phân biệt `GetByteArrayRegion` (copy) với `GetByteArrayElements` (pin/copy) và direct buffer address.

### 19.2. “DirectByteBuffer = 0 copy từ camera tới UI”

**Sai:** input có thể đã đi qua `ByteArray.put`, YUV→BGRA conversion hoặc output phải copy vào Bitmap/texture. **Sửa:** audit nguồn và đích trước/sau JNI; đếm toàn pipeline riêng.

### 19.3. Lấy isCopy của JNI làm tổng số full-frame copies

**Sai:** `isCopy` chỉ nói cách VM trả array elements ở lần acquire, không đếm data preparation, copyback, GPU upload. **Sửa:** báo `vm_reported_acquire_copy` và các events khác.

### 19.4. Dùng JNI_ABORT cho output cần commit

**Sai:** output array không nhận bytes được thay đổi nếu VM dùng bản copy. **Sửa:** release mode phù hợp, test VM copy/pin variants; input read-only mới phù hợp `JNI_ABORT`.

### 19.5. Giữ GetPrimitiveArrayCritical qua xử lý lâu

**Sai:** có thể chặn/delay GC và vi phạm hạn chế critical region. **Sửa:** critical region ngắn hoặc dùng owned direct/native buffer với lifetime rõ.

### 19.6. Gọi GetDirectBufferAddress trên ByteBuffer.wrap

**Sai:** `wrap` trả heap-backed buffer, không phải direct. **Sửa:** kiểm `isDirect`, address/capacity, tách copy từ heap→direct nếu có.

### 19.7. Bỏ qua buffer.position và slice offset

**Sai:** native bắt đầu từ base của ByteBuffer view, không nhất thiết tại `position`. **Sửa:** tạo slice đúng vùng payload và kiểm capacity với byte offset/stride.

### 19.8. Dùng width×height×4 làm capacity cho ảnh padded

**Sai:** row stride lớn hơn width×4 có thể gây out-of-bounds ở hàng cuối. **Sửa:** kiểm `(height−1)*rowBytes + width*4` bằng số nguyên không overflow.

### 19.9. Truyền YUV plane vào kernel BGRA

**Sai:** dữ liệu 1/2/3 planes có color semantics và strides khác. **Sửa:** kernel YUV riêng hoặc explicit conversion đã tính cost.

### 19.10. Nhầm Android RGBA_8888 với BGRA của lõi

**Sai:** đảo nhầm màu hoặc ảnh xanh/đỏ đổi kênh. **Sửa:** kiểm format và dùng adapter/kernel đúng; kiểm output từng pixel.

### 19.11. Quên lock/unlock Bitmap/CVPixelBuffer

**Sai:** dereference ngoài vùng hợp lệ, camera/renderer có thể reuse memory. **Sửa:** lock, kiểm status/base address, xử lý đồng bộ, unlock bằng `defer/RAII`.

### 19.12. Giữ Swift pointer sau withUnsafeBytes closure

**Sai:** con trỏ chỉ borrowed trong scope, có nguy cơ use-after-free sau đó. **Sửa:** gọi native đồng bộ hoặc thiết kế owned buffer/handle cho async.

### 19.13. Coi Swift Array luôn copy khi gán

**Sai:** Swift Array có COW, thường chia sẻ cho đến mutation. **Sửa:** đo unique/shared/mutated scenarios riêng và không mặc định copy count cố định.

### 19.14. Coi Data.withUnsafeBytes luôn 0 physical copies

**Sai:** Foundation có thể materialize bytes để có contiguous view tùy representation. **Sửa:** báo rõ wrapper không có `memcpy` của app; profiler quan sát runtime.

### 19.15. Tự tạo Data(bytes:) trong wrapper mà không đếm

**Sai:** tạo owned Data từ pointer làm duplicate payload. **Sửa:** giữ borrowed pointer trong sync call hoặc ghi một copy hợp lệ khi thật sự cần ownership.

### 19.16. Tính output write là “sao chép dư thừa”

**Sai:** thuật toán cần ghi ảnh kết quả, dù không `memcpy`. **Sửa:** tách `required_output_bytes` khỏi `extra_copy_bytes`.

### 19.17. Gọi mỗi allocation là một bản sao

**Sai:** `malloc/Data(count:)` cấp vùng mới nhưng không copy source. **Sửa:** thống kê allocations và copied payload bytes độc lập.

### 19.18. Không kiểm buffers overlap

**Sai:** kernel nhận hai overlapping ranges có thể đọc pixels đã bị output ghi đè. **Sửa:** input/output tách biệt, kiểm address-range overlap trong adapter khi phù hợp và test in-place riêng nếu hỗ trợ.

### 19.19. Quên chống integer overflow

**Sai:** `width*height*4` tràn 32-bit, làm capacity check pass giả. **Sửa:** checked multiply/add với `size_t/uint64_t` hoặc Swift reporting-overflow APIs.

### 19.20. So median JNI với Swift trên hai máy khác cấp

**Sai:** phần cứng/OS/toolchain khác nhau, không thể quy mọi chênh lệch cho bridge. **Sửa:** so các pipelines **nội bộ từng platform**, rồi ghi nhận cross-platform theo điều kiện.

### 19.21. Tính cả input creation vào một variant, bỏ ở variant kia

**Sai:** JNI_REGION phải cấp vector, còn SWIFT_DATA_READY đã có Data; số liệu thiếu ranh giới. **Sửa:** ba báo cáo `core-only/boundary-only/end-to-end`.

### 19.22. Dùng debugger/sanitizer timings làm kết quả release

**Sai:** instrumentation thay allocations, scheduling và timing. **Sửa:** sanitizer để test an toàn; optimized timed build để đo performance.

### 19.23. Thấy số copies/s giảm nhưng không đo FPS

**Sai:** pipeline có thể đã drop frames, khiến traffic thấp hơn nhưng UX tệ hơn. **Sửa:** báo processed FPS, dropped count, queue depth và p95 frame age.

### 19.24. Tối ưu giảm copy rồi để C++ giữ dangling pointer

**Sai:** “zero-copy” không đáng giá nếu UAF/double-free, sai ảnh, rò tenant hoặc crash. **Sửa:** ownership contract, retain/release, bounded queue, fuzz/sanitizer tests, khôi phục qua lifecycle.

## 20. Ma trận 64 ca kiểm thử hợp đồng ABI, copies và hiệu năng

### 20.1. Phạm vi chứng minh

Mỗi ca `BUF-01` đến `BUF-64` xác định **đầu vào synthetic**, điều kiện runtime và bằng chứng. Không tự tạo expected “chính xác 0 bản sao vật lý” khi API không hứa. Các case kiểm copy counters dùng known callsites/byte lengths; cases profiler dùng metrics **quan sát và báo giới hạn**, không chốt số liệu giả.

| ID | Tình huống/đầu vào | Kết quả mong đợi hoặc điều phải ghi nhận | Tầng |
| --- | --- | --- | --- |
| BUF-01 | BGRA 1920×1080, 4 B/px. | Payload **8.294.400 B ≈ 7,91 MiB**. | Unit số học |
| BUF-02 | 30 FPS, một extra copy/frame. | **248.832.000 B/s ≈ 237,30 MiB/s** logic. | Unit số học |
| BUF-03 | 30 FPS, hai extra copies/frame. | **497.664.000 B/s ≈ 474,61 MiB/s** logic. | Unit số học |
| BUF-04 | rowBytes = 8192, width = 1920. | Minimum capacity đúng, không dùng width×height×4. | ABI unit |
| BUF-05 | rowBytes nhỏ hơn width×4. | `IMAGE_BAD_ARGUMENT`. | C++ |
| BUF-06 | width/height bằng 0. | Typed bad argument, không dereference. | C++ |
| BUF-07 | capacity thiếu byte cuối hàng cuối. | `IMAGE_BUFFER_TOO_SMALL`. | C++ |
| BUF-08 | Chỉ input/output base bằng nhau. | Overlap unsupported, không ghi. | C++ |
| BUF-09 | Vùng source/destination overlap một phần. | Overlap rejected theo native address-range contract. | C++ |
| BUF-10 | Kích thước gây overflow arithmetic. | Reject an toàn trước allocation/dereference. | C++/Swift |
| BUF-11 | Pixel BGRA B=1,G=2,R=3,A=4. | Kết quả B=1,G=2,R=252,A=4. | Cross-platform core |
| BUF-12 | Nhiều rows với padding bytes. | Chỉ pixels đổi; padding không bị đọc sai, output theo contract. | C++ |
| BUF-13 | Input/output ở allocations riêng. | Không alias; output đúng pixel-for-pixel. | C++ |
| BUF-14 | JNI_REGION packed, `GetByteArrayRegion`. | Ghi logical transfer S vào native staging. | JNI |
| BUF-15 | JNI_REGION packed, `SetByteArrayRegion`. | Ghi logical transfer S về Java output. | JNI |
| BUF-16 | JNI_REGION toàn pipeline packed. | **Hai region transfer operations** do adapter yêu cầu. | JNI counter |
| BUF-17 | JNI `GetByteArrayElements` source. | Ghi `isCopy`; không áp expectation cố định. | JNI runtime |
| BUF-18 | JNI output elements, release mode 0. | Output Java nhận data đúng theo release contract. | JNI |
| BUF-19 | JNI input elements, release JNI_ABORT. | Không copy-back data vào source nếu VM dùng bản sao. | JNI |
| BUF-20 | JNI output elements, release JNI_ABORT. | Test chứng minh đây không phải output commit policy đúng. | JNI negative |
| BUF-21 | JNI `JNI_COMMIT` resource lifetime. | Có final release đúng, không leak. | JNI |
| BUF-22 | JNI critical region giữ quá lâu. | Review/test policy reject unbounded/blocking path. | JNI safety |
| BUF-23 | `ByteBuffer.wrap`. | Non-direct; native direct address không được dùng. | Android |
| BUF-24 | `allocateDirect` + `put(byte[])`. | Đếm **một explicit copy** input preparation. | Android |
| BUF-25 | JNI_DIRECT_READY đã có input/output. | Không có JNI array Region/Elements copy do app. | JNI |
| BUF-26 | Direct ByteBuffer với position ≠ 0. | Dùng correctly bounded slice; không đọc nhầm base. | JNI/Android |
| BUF-27 | Direct buffer thiếu capacity/không direct. | Reject, không crash. | JNI |
| BUF-28 | Direct output read-only. | Rejected ở API boundary; không viết qua pointer. | Android |
| BUF-29 | Hai sliced direct views alias nhau. | Overlap rejected/owner prevents concurrent writes. | JNI/C++ |
| BUF-30 | NewDirectByteBuffer native allocation free sớm. | Ownership test phát hiện UAF; explicit close/retain. | Native safety |
| BUF-31 | Bitmap RGBA_8888 vào BGRA core. | Reject/adapt format; không sai màu âm thầm. | Android image |
| BUF-32 | AndroidBitmap lock/unlock. | Lock status/pointer lifetime đúng; không giữ sau unlock. | Android NDK |
| BUF-33 | Bitmap.copyPixelsToBuffer. | Copy operation được ghi dù JNI direct không copy. | Android E2E |
| BUF-34 | Camera YUV_420_888 planes. | Đúng row/pixel strides; không giả BGRA packed. | Android camera |
| BUF-35 | ImageProxy close trước native async. | Test/review phát hiện dangling frame ownership. | Android lifecycle |
| BUF-36 | AHardwareBuffer CPU mapping bị từ chối. | Fail/fallback hợp lệ, không dereference. | Android hardware |
| BUF-37 | Swift Array gán sang biến mới. | Quan sát COW behavior, không giả eager full copy. | Swift |
| BUF-38 | Swift Array shared rồi mutate. | Value semantics đúng; profiler quan sát COW allocation nếu có. | Swift |
| BUF-39 | Data.withUnsafeBytes sync. | Borrowed pointer không vượt closure. | Swift/C |
| BUF-40 | Data.withUnsafeMutableBytes output. | Input/output riêng, COW/allocs được đo chứ không giả. | Swift |
| BUF-41 | Data(bytes:count:) từ C buffer. | Ghi explicit owning copy in pipeline audit. | Foundation |
| BUF-42 | Swift Data bridge thành NSData. | Quan sát allocations/representation; report unknown nếu không xác định. | Obj-C bridge |
| BUF-43 | Objective-C++ wrapper NSData/NSMutableData. | Không thêm explicit memcpy trong wrapper, output đúng. | Obj-C++ |
| BUF-44 | UIImage→CGContext BGRA. | Conversion/output allocation được đo riêng khỏi ABI. | iOS image |
| BUF-45 | CVPixelBuffer non-planar 32BGRA. | Lock/access/format/stride đúng, C++ output đúng. | iOS CoreVideo |
| BUF-46 | CVPixelBuffer format NV12/planar. | Không truyền vào BGRA kernel thiếu conversion. | iOS video |
| BUF-47 | CVPixelBuffer lock thất bại. | Error typed, không đọc base address. | iOS lifecycle |
| BUF-48 | CVPixelBuffer source/dst aliases. | Reject/owner tách allocation, không gây race. | iOS safety |
| BUF-49 | CVPixelBufferPool reuse output còn in-use. | Không overwrite consumer, ownership/fence đúng. | iOS concurrency |
| BUF-50 | Swift Task giữ pointer sau withUnsafeBytes. | Static review/sanitizer rejects unsafe escape. | iOS safety |
| BUF-51 | Core-only optimized baseline. | C++ kernel đúng và latency có phân phối. | Benchmark |
| BUF-52 | JNI_REGION vs JNI_DIRECT_READY cùng pixels. | Phạm vi input/output chuẩn; đo copy/latency. | Android benchmark |
| BUF-53 | Swift Data vs CVPixelBuffer cùng pixels. | Khác representation được ghi rõ; measure separately. | iOS benchmark |
| BUF-54 | Instrumented counters vs timing-only. | Không tự tính overhead atomics vào kết quả release. | Benchmark |
| BUF-55 | Warm-up 30–100 lần theo plan. | Initialization effects được báo rõ. | Benchmark |
| BUF-56 | Cold vs warm cache/working set. | Phân phối kết quả được phân biệt. | Benchmark |
| BUF-57 | p50/p95/p99 qua repeated runs. | Không chọn một lần nhanh nhất làm kết luận. | Statistics |
| BUF-58 | Native output không được đọc sau call. | Anti-optimization guard/checksum đảm bảo work thật. | Benchmark |
| BUF-59 | Android CheckJNI/ASan/HWASan có hỗ trợ. | JNI misuse/UAF được phát hiện hoặc ghi giới hạn coverage. | Safety |
| BUF-60 | iOS ASan/TSan/Instruments khi hỗ trợ. | Detect unsafe memory/race; timings tách khỏi sanitized build. | Safety |
| BUF-61 | GPU/renderer upload sau native output. | End-to-end report có stage riêng, không gọi 0 copy toàn pipeline. | Profiling |
| BUF-62 | Async camera queue vượt tốc độ xử lý. | FPS, drop count, in-flight slots và frame age được ghi. | Resource |
| BUF-63 | CI synthetic frames/copy events. | Không log ảnh/PII/tokens, artifacts có retention/quyền. | Privacy |
| BUF-64 | Android + iOS release-like optimized builds. | Kết quả đúng, memory-safe và benchmark có metadata tái lập. | Release |

### 20.2. Đơn vị test đúng cho một vùng C++

Một unit test cho BGRA pixel mẫu:

~~~cpp
#include <array>
#include <cassert>
#include "image_core.h"

void test_one_pixel() {
    const std::array<uint8_t, 4> source{1, 2, 3, 4};
    std::array<uint8_t, 4> destination{};
    int result = image_invert_red_bgra(
        source.data(), source.size(), 4,
        destination.data(), destination.size(), 4,
        1, 1
    );
    assert(result == IMAGE_OK);
    assert(destination[0] == 1);
    assert(destination[1] == 2);
    assert(destination[2] == 252);
    assert(destination[3] == 4);
}
~~~

Chỉ có **một pixel** chưa đủ kiểm stride/padding, ảnh nhiều hàng, α, right-to-left row memory hoặc range overlap. Đặt test riêng với pixel patterns khác nhau theo tọa độ để phát hiện lỗi nhảy hàng.

### 20.3. Unit test chuẩn hóa bộ đếm khi có copy APIs

~~~text
For packed 1920x1080:
  S = 8,294,400 B

JNI_REGION source Region copy:
  explicit app transfer calls += 1
  requested payload bytes += S

JNI_REGION output Region copy:
  explicit app transfer calls += 1
  requested payload bytes += S

Expected:
  explicit copies = 2
  requested transfer bytes = 16,588,800 B
  native output writes = 8,294,400 B

NOT asserted:
  exact physical DRAM bytes
  hidden VM/OS copy count
~~~

Đếm theo **đoạn đã xác định**, không lấy `native output writes` cộng vào `explicit copies`. Nếu input có stride padded và JNI Region copy `n` bytes, con số cần dùng là `n`, không tự điền payload packed `S`.

### 20.4. Ma trận test cho “unknown”, không ép thành số 0

Nếu `isCopy` trả JNI_FALSE, ghi:

~~~text
jni_elements_acquire_copy = false
explicit_staging_copy_calls = 0
other_runtime_materializations = unknown
whole_pipeline_physical_copies = not_measured
~~~

Nếu Instruments không thấy một allocation ~8 MiB, cũng chưa chắc không có write vào memory pool đã được cấp trước. Kết quả **không quan sát được** là một kết quả hợp lệ của phép đo; đừng thay bằng con số trông đẹp hơn.

### 20.5. Kiểm hàng rào ownership trước benchmark

Để chạy `BUF-22/30/35/49/50`, dùng **negative tests hoặc sanitizer configurations** trên fixture/test builds phù hợp. Không cố tình gây UAF trên thiết bị production hoặc phát tán đoạn code unsafe đang chạy trong app người dùng. Với pointer leak hay crash, phải sửa trước khi dùng timing suite để khuyến nghị tối ưu.

## 21. Tình huống nghiệm thu: cùng một BGRA frame qua JNI và Swift

### 21.1. Hợp đồng và nguồn dữ liệu

Nhóm **FieldInspection Mobile** cần so sánh chi phí gọi một thư viện C++ dùng chung trên Android/iOS, không đánh giá camera driver hay network trong microbenchmark này.

| Trường | Giá trị của ca nghiệm thu | Điều kiện |
| --- | --- | --- |
| Run | `run-buffer-042` | Synthetic, không đọc ảnh thực của khách |
| Pixel format | **BGRA8888** | 4 bytes/pixel, không alpha premultiplication conversion trong core |
| Width/height | **1920 × 1080 px** | Không crop/orientation trong test |
| Input/output stride | **7680 B/row** | Packed, không padding |
| Input capacity | **8.294.400 B** | Tương ứng một frame |
| Output capacity | **8.294.400 B** | Vùng riêng, đã cấp trước |
| Thuật toán | **R' = 255 − R**, B/G/A giữ nguyên | Cùng C++ implementation |
| JNI pipeline 1 | `JNI_REGION` | Kotlin arrays → native staging → arrays |
| JNI pipeline 2 | `JNI_DIRECT_READY` | Direct buffers đã tồn tại trước vùng timing |
| Swift pipeline 1 | `SWIFT_DATA_READY` | Data BGRA + Data output preallocated |
| Swift pipeline 2 | `SWIFT_PIXELBUFFER` | Two preexisting non-planar 32BGRA CVPixelBuffers |
| Thí nghiệm | **50 warm-ups**, **100 measured calls/variant**, lặp **3 independent runs** | Kế hoạch minh họa, chưa đo thật |
| Nhịp đánh giá | 30 FPS | Tính logical data movement per second |
| Khác nhau giữa platform | CPU/OS/version/allocator/renderer | Báo từng platform, không so tuyệt đối |

**Dữ liệu pixel:** dùng pattern tổng hợp phụ thuộc x, y, channel và seed, không phải một buffer toàn zero. Output được so byte-by-byte theo rows hữu ích, không so padding chưa xác định. Các pipelines đều phải có **cùng output logically**; performance không được ưu tiên nếu output sai màu.

### 21.2. Phần có thể kết luận mà chưa chạy benchmark

**Số học chắc chắn**:

\[
S=1920\cdot1080\cdot4=8\,294\,400\ \text{B}
\approx7.91\ \text{MiB}.
\]

**JNI_REGION** với nguồn/đích packed:

\[
C_{\text{app}}=2,\quad
B_{\text{app}}=2S=16\,588\,800\ \text{B/frame}.
\]

Ở 30 FPS:

\[
B_{\text{app}}/\text{s}
=2\cdot8\,294\,400\cdot30
=497\,664\,000\ \text{B/s}
\approx474.61\ \text{MiB/s}.
\]

**JNI_DIRECT_READY** với buffers thực sự có sẵn: `C_{\text{app, JNI-array}}=0`. Nó vẫn ghi **8.294.400 bytes output** trong C++ và có unknown costs ở producer/consumer ngoài benchmark.

**SWIFT_DATA_READY**: bản thân `withUnsafeBytes` **không yêu cầu explicit `memcpy` của wrapper**; output được cấp phát và ghi, còn COW/flattening có thể xảy ra bên trong runtime. **SWIFT_PIXELBUFFER** không thêm `Data(bytes:)` nhưng có lock/unlock/synchronization chưa biết trước.

Đây là **dự đoán dựa trên API semantics và code**, không phải các kết quả latency, DRAM bandwidth hay số copies vật lý đã đo. Một bảng báo cáo phải giữ các ô đó là **“chưa đo”**.

### 21.3. Bảng so sánh dự kiến và dữ liệu phải thu

| Pipeline | Copy operations app chủ động trong phạm vi | Payload copy theo phân tích | Tồn tại yếu tố chưa biết? | Cần đo trên thiết bị |
| --- | ---: | ---: | --- | --- |
| NATIVE_BASE | 0 extra | 0 B | CPU cache/allocator | Core latency, peak |
| JNI_REGION | **2** | **16.588.800 B/frame** | VM/staging allocs, CPU implementation | p50/p95, allocations, GC |
| JNI_DIRECT_READY | **0 JNI array copies** | **0 B tại JNI array boundary** | Nguồn direct được tạo từ đâu, GPU | p50/p95, producer/output stages |
| JNI_DIRECT_FROM_ARRAY | **1** `put` input | **8.294.400 B** trước JNI | Copy output/renderer nếu có | End-to-end, memory |
| SWIFT_DATA_READY | **0 explicit staging** | 0 B ở các copy callsites của wrapper | Data storage/COW/materialization | p50/p95, Instruments |
| SWIFT_NSBRIDGE | 0 explicit `memcpy` trong Obj-C++ wrapper | **Không thể ấn định số copy do bridge** | NSData representation | Allocations and per-stage times |
| SWIFT_PIXELBUFFER | 0 explicit Data-copy | 0 B ở Swift Data wrapper | Lock/mapping/GPU sync | Time Profiler, VM/GPU |

**Không được tính “0 copy” cho cả frame của các biến thể có kết quả 0 ở cột adapter**, vì output ghi bắt buộc và các bước input materialization/render có thể có copies. Nếu `JNI_REGION` staging output bị cấp mới mỗi lần, allocated bytes của staging phải báo **riêng** với copied payload bytes.

### 21.4. Timeline một vòng xử lý frame

~~~mermaid
sequenceDiagram
    participant A as Kotlin or Swift
    participant B as JNI or C Bridge
    participant C as Shared C++ Core
    participant M as Metrics
    A->>M: setup source/destination, no timing
    A->>B: process frame with dimensions/strides/capacities
    alt JNI Region
        B->>B: GetByteArrayRegion copies S
    else Direct/Swift borrowed pointer
        B->>B: validate direct/borrowed storage
    end
    B->>C: image_invert_red_bgra
    C->>C: read pixels, write transformed output
    C-->>B: IMAGE_OK
    opt JNI Region output
        B->>B: SetByteArrayRegion copies S
    end
    B-->>A: return status
    A->>M: monotonic duration / correctness
    M->>M: aggregate counters and profiler metadata
~~~

### 21.5. Đầu vào padded là một nhánh **khác**, không cộng vào packed case

Thử thêm nhánh `rowBytes=8192`, nguồn và đích padded. C++ xử lý hữu ích `7680 B/row`, còn JNI Region mẫu có thể copy đến minimum reachable length:

\[
L_{\min}=1079\times8192+7680
=8\,846\,848\ \text{B}.
\]

Nếu JNI Region gọi một lần trên `n=L_min`, hai region transfers logic bằng **17.693.696 B/frame**. Nếu copy **mỗi hàng chỉ có 7680 bytes hữu ích**, tổng bytes về payload sẽ ít hơn nhưng số **region API calls** có thể tăng lên **2 × 1080**; call overhead trở thành biến. Một giải pháp là chuẩn hóa một bên packed; khi đó phải tính conversion/repack và output stride một cách tường minh.

**Không** cộng padded + packed thành một số “trung bình mẫu” khi chưa ghi tỷ lệ thực tế của các frame types.

### 21.6. Thiết kế counters và verification output

Một report record cho mỗi variant:

~~~json
{
  "run_id": "run-buffer-042",
  "platform": "android",
  "pipeline": "JNI_REGION",
  "frame_size": "1920x1080",
  "pixel_format": "BGRA8888",
  "input_row_bytes": 7680,
  "output_row_bytes": 7680,
  "explicit_copy_calls": 2,
  "explicit_copy_payload_bytes": 16588800,
  "jni_is_copy": "not_applicable_for_Region",
  "swift_cow": "not_applicable",
  "physical_dram_bytes": "not_measured",
  "latency_p50_ms": null,
  "latency_p95_ms": null,
  "output_verified": false
}
~~~

Các trường latency `null` và `output_verified=false` biểu thị **chưa chạy**, không phải test thất bại. Sau khi chạy thật, chỉ thay bằng số/boolean từ kết quả đã kiểm; không tự điền “latency=2 ms” chỉ để dashboard trông hoàn chỉnh. Report JSON dùng synthetic identifiers, không ghi raw pixels/file names có PII.

### 21.7. Thứ tự chạy thử để không đánh tráo giả thuyết

1. Kiểm phép tính bounds, stride, pixels, overlap và C ABI symbol.
2. Chạy C++ core-only trên mỗi thiết bị; xác nhận kết quả đúng.
3. Chạy JNI_REGION và JNI_DIRECT_READY trên **cùng Android input**, kiểm outputs.
4. Chạy SWIFT_DATA_READY và SWIFT_PIXELBUFFER trên **cùng iOS synthetic BGRA content**, kiểm outputs.
5. Chạy variant Swift Data shared/mutated, quan sát COW/allocations chứ không ép fixed count.
6. Đo JNI `GetByteArrayElements` với `isCopy`; không gán kết quả này cho API Region.
7. Chạy mode instrumented counters; sau đó optimized timing-only mode.
8. Thử packed trước, padded stride, camera YUV→BGRA conversion và UI rendering trong **nhánh riêng**.
9. Chạy memory safety/cancellation/device lifecycle tests ngoài timing loop.
10. Cuối cùng so kết quả end-to-end với memory/thermal/frame metrics, không chỉ JNI timings.

### 21.8. Mười sáu tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng đạt |
| --- | --- | --- |
| BRG-01 | C ABI dùng chung thật sự import được Android/iOS. | Build/link/symbol smoke test cho hai platform. |
| BRG-02 | Cùng pixel format, stride, algorithm. | BGRA8888 1920×1080, core output đúng. |
| BRG-03 | Bounds/overflow validation đúng. | Invalid dimensions/capacity/stride bị reject. |
| BRG-04 | Source/destination không alias. | Overlap test fail an toàn theo contract. |
| BRG-05 | JNI_REGION có semantics copy rõ. | 2 calls, 16.588.800 B/frame (packed) theo instrumentation. |
| BRG-06 | JNI_DIRECT_READY không âm thầm đọc heap buffer. | `isDirect`, native address/capacity hợp lệ. |
| BRG-07 | Copy heap→direct được tính khi có. | `put` ghi 1 transfer S, không khai 0 end-to-end. |
| BRG-08 | JNI Elements không bị gán fixed copy count. | `isCopy` được report đúng từng lần acquire. |
| BRG-09 | Swift Data pointer chỉ dùng trong closure. | Tests/review xác nhận không escape/dangling. |
| BRG-10 | Obj-C++ wrapper/NSData có báo uncertainty. | Copies do bridging không bị gán 0 khi chưa kiểm. |
| BRG-11 | CVPixelBuffer được lock/unlock và format check. | 32BGRA non-planar, strides, separate buffers đúng. |
| BRG-12 | Conversion YUV/RGBA và GPU không bị che. | End-to-end stages/costs được tách khỏi ABI-only. |
| BRG-13 | Correctness qua mọi variant. | Pixel-by-pixel/checksum khớp reference. |
| BRG-14 | Benchmark có điều kiện lặp lại. | Device/build/optimization/warmups/repetitions và p50/p95. |
| BRG-15 | Memory/performance và safety được đánh giá riêng. | Profilers + sanitizer suite, không trộn timing. |
| BRG-16 | Kết luận có phạm vi và artifacts an toàn. | Không leak PII, report unknown, không bịa latency/copy. |

### 21.9. Khi nghiệm thu cho kết quả trái dự đoán

**Ví dụ 1:** JNI_DIRECT_READY chậm hơn JNI_REGION. Có thể input direct buffer ở memory chậm hơn heap-pinned storage, alignment/GC/CPU cache khác, allocations hoặc critical synchronization. Kiểm stage-by-stage, không mặc định “kết quả đo sai”. Direct buffer là lựa chọn kiến trúc, không là cam kết tốc độ tốt hơn trong mọi trường hợp.

**Ví dụ 2:** Swift Data API không có `memcpy` callsite nhưng Allocations tăng ~8 MiB. Có thể output được cấp mới đúng hợp đồng, input flatten/COW hoặc Foundation bridge tạo storage; không gọi đó là một **copy dư thừa** trước khi xác định ownership/lifetime và nguồn bytes.

**Ví dụ 3:** Native core đúng nhưng camera preview sai màu. Kiểm Android Bitmap **RGBA** so với core **BGRA**, iOS NV12 vs BGRA, color range, stride, EXIF/orientation và GPU pipeline. Đây là lỗi format/correctness, không chữa bằng bớt một bản sao.

**Ví dụ 4:** Copies per second giảm 50% nhưng FPS xử lý cũng giảm 50%. Đừng gọi đây là tối ưu; có thể pipeline đã drop frames. So cả **latency p95, processed FPS, dropped frames và queue depth**.

### 21.10. Mẫu kết luận có tính khoa học

> Trong trường hợp synthetic BGRA8888 1920×1080 packed, adapter JNI_REGION dùng GetByteArrayRegion và SetByteArrayRegion nên có hai lượt chuyển payload rõ trong code, tổng 16.588.800 bytes/frame; đây là số học/callsite analysis. Adapter direct khi đã có buffers không gọi hai JNI region APIs này, nhưng các conversions trước và render sau vẫn phải đo riêng. Swift Data/NSData và CVPixelBuffer có khả năng materialize/sync bộ nhớ phụ thuộc representation/runtime nên không ấn định physical copy count khi chưa có profiler. Latency, throughput, GC/ARC và GPU traffic chỉ được công bố sau benchmark trên thiết bị, với outputs đúng và ownership an toàn.

Kết luận trên **không so sánh tốc độ hai nền tảng tuyệt đối** và không suy “Swift có 0 copy còn Android có 2” từ tên ngôn ngữ. Nó xác định rõ **điểm đo, bộ dữ liệu, quyền sở hữu và điều chưa được đo** — tiêu chí quan trọng nhất của một nghiên cứu tối ưu buffer.

## 22. Bài tập độc lập: camera 60 FPS, stride padded và ngân sách sao chép

### 22.1. Đề bài

Ứng dụng **WarehouseLens Mobile** quét mã trên thùng hàng qua camera. Android dùng CameraX/ImageProxy, iOS dùng AVFoundation/CVPixelBuffer; cả hai dùng cùng thư viện C++ để lọc ảnh trước khi nhận dạng. Đội ngũ muốn giảm số lượt sao chép **không cần thiết** giữa camera, lớp wrapper và lõi C++ nhưng vẫn bảo đảm an toàn khi camera tái sử dụng buffers.

**Bài tập này độc lập** với FieldInspection ở mục 21: không cộng frame counts, throughput, copy budget hay test run IDs giữa hai tình huống.

### 22.2. Dữ kiện bắt buộc

| Thuộc tính | Giá trị bài tập | Ý nghĩa |
| --- | --- | --- |
| Test run | `run-video-910` | Synthetic, mỗi CI worker có namespace riêng |
| Image width × height | **1280 × 720 px** | 16:9 frame |
| BGRA bytes/pixel | **4** | Packed pixel format cho C++ core |
| BGRA source row stride | **5376 bytes** | Có padding, lớn hơn width × 4 |
| BGRA destination row stride | **5376 bytes** | Output buffer riêng |
| Frame rate mục tiêu | **60 FPS** | Tương ứng khoảng 16,67 ms/frame |
| Camera native format | **NV12/YUV420** trong nhánh camera thực | Conversion sang BGRA phải đo riêng |
| Direct/core benchmark input | **BGRA đã chuẩn hóa**, hai buffers có sẵn | Không tính YUV conversion vào boundary-only |
| Extra copy throughput budget | **300 MiB/s** | Ngân sách **logic**, không phải DRAM hardware cap |
| C++ algorithm | Đảo kênh đỏ, giữ B/G/A như mục 3 | Cùng output reference |
| Repetitions | 50 warm-ups, 100 measured calls × 3 runs | Kế hoạch đo, không bịa kết quả |
| Ownership | Max **3** frames in flight | Không reuse buffer đang được consumer đọc |
| Account | `AUDITOR-C`, tenant `DEPOT-WEST` | Chỉ dùng test-safe identifiers trong logs |
| Test timestamp | `2026-12-12T14:00:00Z` | Dùng đánh dấu kịch bản, không đo latency |

Các platform có thể cung cấp YUV planes/buffers với stride khác nhau; bộ dữ kiện `BGRA rowStride=5376` là **biến thể sau format-normalization** để so core bridge, không phải lời tuyên bố camera Android/iOS đều trả BGRA trực tiếp.

### 22.3. Nhiệm vụ tính toán trước khi code

1. Tính `width × 4` (bytes mỗi hàng hữu ích).
2. Tính **padding bytes mỗi hàng** khi rowStride = 5376.
3. Tính payload BGRA packed mỗi frame bằng bytes và MiB.
4. Tính allocation size nếu cấp `height × rowBytes`.
5. Tính minimum reachable capacity theo công thức ở mục 2.
6. Giải thích vì sao minimum reachable capacity **khác** allocation size của buffer padded.
7. Tính copy traffic logic của **một extra full packed copy** ở 60 FPS (B/s và MiB/s).
8. Tính copy traffic logic của **hai extra packed copies** ở 60 FPS.
9. So cả hai với ngân sách giả định **300 MiB/s**.
10. Nếu `GetByteArrayRegion` copy minimum reachable length của padded frame, tính tổng byte của **hai Region calls/frame**.
11. Ước lượng YUV420 ideal payload bytes của frame 1280 × 720 trước khi convert (bỏ padding và metadata).
12. Giải thích conversion YUV420→BGRA tạo output bytes là **format work**, không phải JNI boundary copy.

Các câu phải ghi rõ **bytes**, **MiB** và **MiB/s**, không nhầm một con số của tệp nén với decoded pixel buffer.

### 22.4. Nhiệm vụ thiết kế Android

1. Vẽ đường `CameraX ImageProxy plane buffers → format normalization → JNI → C++ → preview/recognition`.
2. Ghi chính xác `rowStride` và `pixelStride` của từng plane; không cast trực tiếp YUV vào BGRA pointer.
3. Thiết kế `JNI_REGION` cho source đã chuyển sang `ByteArray`; ghi rõ `Get/SetByteArrayRegion`.
4. Thiết kế `JNI_DIRECT_READY` cho two preallocated direct buffers và `GetDirectBufferAddress`; không dùng `wrap` như direct.
5. Thêm phép thử `ByteArray → direct.put` để cho thấy adapter-only khác end-to-end.
6. Nêu khi nào `GetByteArrayElements/isCopy` có thể ghi **VM-reported copy** mà không làm thay đổi kết luận fixed copy của Region.
7. Thiết kế ring-buffer max 3 slots và thời điểm `ImageProxy.close()`; bảo đảm native code không giữ borrowed pointer sau frame close.
8. Test đúng pixel output và giới hạn JNI critical region.

### 22.5. Nhiệm vụ thiết kế iOS

1. Vẽ đường `AVCaptureVideoDataOutput CVPixelBuffer (NV12) → format normalization → Swift/C ABI → C++ → output`.
2. Chỉ ra khi nào phải dùng `CVPixelBufferGetBaseAddressOfPlane` thay vì `GetBaseAddress` của non-planar.
3. Tạo hai 32BGRA CVPixelBuffers có output sở hữu riêng, dùng lock/unlock đồng bộ trước/sau native.
4. Thử `Data.withUnsafeBytes` cho một nguồn BGRA đã chuẩn hóa, so với `Data(bytes:count:)` tạo ownership copy.
5. Thiết kế một case `Array` shared rồi mutate để quan sát COW bằng Instruments thay vì giả count cố định.
6. Thêm Objective-C++ wrapper nếu consumer cần `NSData/UIImage`, ghi rõ chi phí `CGContext.draw`.
7. Chỉ ra vì sao callback/Task không được giữ borrowed pointer sau `withUnsafeBytes` hoặc `CVPixelBufferUnlockBaseAddress`.
8. Đo frame age và xử lý queue backlog ở 60 FPS; không tối ưu bằng drop frame không kiểm soát.

### 22.6. Mỗi đội cần nộp bốn bằng chứng

- **Sơ đồ buffer transitions** có owner/lifetime và format/stride ở từng ranh giới.
- **Bảng copies**: extra calls, payload bytes, output writes, VM/ARC/driver unknowns.
- **Benchmark plan**: optimized builds, warm-up, repetitions, device matrix, p50/p95, profiler và correctness oracle.
- **Safety checklist**: overflow, alias, read-only, pointer escape, capture frame close, concurrency, account/PII logs.

Không cần đạt một số “0 copy” bằng mọi giá. Nếu bản copy để tách camera buffer pool đem lại latency p95 tốt hơn và tránh block producer, đó có thể là quyết định đúng nếu có measurements.

### 22.7. Tự đối chiếu số học

**Kết quả để kiểm lại sau khi tự giải:**

| Đại lượng | Phép tính | Kết quả |
| --- | --- | ---: |
| Useful row bytes | 1280 × 4 | **5120 B** |
| Padding mỗi hàng | 5376 − 5120 | **256 B** |
| Packed frame | 1280 × 720 × 4 | **3.686.400 B ≈ 3,516 MiB** |
| Padded allocation | 5376 × 720 | **3.870.720 B** |
| Minimum reachable | 719 × 5376 + 5120 | **3.870.464 B** |
| Một packed copy × 60 FPS | 3.686.400 × 60 | **221.184.000 B/s ≈ 210,94 MiB/s** |
| Hai packed copies × 60 FPS | 2 × 3.686.400 × 60 | **442.368.000 B/s ≈ 421,88 MiB/s** |
| Hai padded Region transfers/frame | 2 × 3.870.464 | **7.740.928 B/frame** |
| Hai padded Region transfers ở 60 FPS | 7.740.928 × 60 | **464.455.680 B/s ≈ 442,94 MiB/s** |
| YUV420 lý tưởng | 1280 × 720 × 1,5 | **1.382.400 B ≈ 1,318 MiB** |

Với budget **300 MiB/s**, **một extra packed copy** ở 60 FPS nằm dưới budget; **hai extra packed copies** vượt budget theo mô hình. **Không** suy pipeline một-copy chắc chắn nhanh hơn trên mọi thiết bị: timing, GPU synchronization, queue và CPU memory access mới quyết định runtime. Budget logic này cũng **không tính output write bắt buộc của thuật toán**.

### 22.8. Gợi ý thiết kế có thể đối chiếu

**Android:** nếu camera source là YUV420, cần một bước YUV→BGRA khi dùng C++ BGRA kernel, hoặc viết kernel YUV trực tiếp. Đừng ghi 0 end-to-end copies dù JNI GetDirectBufferAddress không copy. Nếu dùng heap `ByteArray` rồi `put` vào direct buffer, ghi **một extra copy input**.

**iOS:** non-planar CVPixelBuffer 32BGRA có thể cho C++ mượn pointer khi lock; còn NV12 cần xử lý planes/conversion. `Data.withUnsafeBytes` không cấp quyền giữ pointer qua async; nếu phải giữ frame độc lập, một bản copy into owned pool có thể cần thiết. Không đoán Foundation copy behavior chỉ từ mã Swift.

**Cả hai:** yêu cầu tối đa 3 buffers in flight là giới hạn **ownership/resource**, không tự nói “có 3 bản sao”. Pool allocations và copied payload là hai metric khác. Khi một buffer ở trạng thái `IN_USE`, producer không được ghi đè dù đã có frame mới.

### 22.9. Câu hỏi tự kiểm tra

1. Cùng một source BGRA, vì sao JNI Region và DirectBuffer có số explicit copies khác nhau?
2. Có thể đếm đúng copies bên trong VM nếu chỉ nhìn JNI source code không?
3. Khi nào `isCopy=false` vẫn không có nghĩa toàn pipeline zero-copy?
4. Vì sao `GetPrimitiveArrayCritical` không nên dùng để chờ network/GPU fence lâu?
5. `ByteBuffer.wrap` có direct backing memory không?
6. JNI `GetDirectBufferAddress` có tự đọc `position` không?
7. Nếu output ByteBuffer bị read-only, native C++ có thể ghi an toàn không?
8. Vì sao `Bitmap RGBA_8888` không dùng thẳng cho kernel BGRA?
9. YUV420 frame nhỏ hơn BGRA frame có nghĩa JPEG nhỏ hơn không?
10. Vì sao phải truyền rowBytes chứ không chỉ width/height?
11. Minimum capacity và allocation size của padded image khác nhau thế nào?
12. `Array` Swift có copy ngay khi gán vào biến thứ hai không?
13. `Data.withUnsafeBytes` bảo đảm điều gì về pointer lifetime?
14. `Data(bytes:count:)` khác một borrowed pointer ở chi phí/ownership?
15. `CVPixelBufferLockBaseAddress` có bảo đảm không GPU synchronization không?
16. Khi nào cần `GetBaseAddressOfPlane`?
17. Vì sao JNI và Swift gọi cùng core không nên đo bằng một số FPS từ hai máy khác nhau rồi kết luận ngôn ngữ nhanh hơn?
18. Vì sao output write không nhất thiết là extra copy?
19. Nếu không thấy `memcpy`, có thể vẫn có materialization/format conversion không?
20. Vì sao cần tách core-only, boundary-only và end-to-end?
21. Khi copies/s giảm do drop frames, kết luận performance phải đổi thế nào?
22. Có nên đo performance với ASan/TSan bật như kết quả release không?
23. Một bản copy để tách lifetime frame camera có thể là lựa chọn hợp lý không?
24. Nếu native C++ trả pointer tới buffer đã free, số copy = 0 có giá trị gì?

## 23. Checklist, quy trình nghiệm thu và tài liệu tra cứu

### 23.1. Mô hình copy và định nghĩa phạm vi

- [ ] Đã xác định **format, width/height, bytes-per-pixel, rowBytes, input/output capacity** ở từng boundary.
- [ ] Đã phân biệt encoded bytes, decoded pixel buffer, GPU texture và planar camera storage.
- [ ] Có định nghĩa rõ **extra full-frame copy**, **algorithm output writes**, **allocation** và **format-conversion pass**.
- [ ] Các counters ghi số **calls/payload bytes do app yêu cầu**, không tự gán thành physical memory traffic.
- [ ] Có cột **unknown/unobserved** cho JNI VM copies, Swift COW/Foundation flattening, CoreVideo mapping và driver copies.
- [ ] Có ba phạm vi **core-only, boundary-only, end-to-end**, không thay đổi ngầm trong báo cáo.
- [ ] Có tách **input preparation, bridge, native kernel, output publication/render**.
- [ ] Không gọi toàn pipeline “zero-copy” chỉ vì direct ByteBuffer hoặc Swift borrowed pointer không dùng `memcpy`.
- [ ] Chi phí YUV→BGRA, RGBA→BGRA, crop/orientation hoặc GPU transfer được hạch toán riêng.
- [ ] Số học MiB/MiB/s tính đúng với `2^20`, không lẫn MB decimal.

### 23.2. JNI và Android

- [ ] JNI signature Kotlin/Java khớp native symbol, ABI library được build/packaged đúng kiến trúc.
- [ ] `GetByteArrayRegion/SetByteArrayRegion` được ghi là copy semantics và có byte length phù hợp.
- [ ] `GetByteArrayElements` có kiểm `isCopy` và release mode phù hợp input/output.
- [ ] Không dùng `JNI_ABORT` cho output cần commit về Java array.
- [ ] Không giữ `GetPrimitiveArrayCritical` qua I/O/blocking/async hoặc thuật toán quá lâu.
- [ ] `ByteBuffer.wrap` không bị nhầm với `allocateDirect`.
- [ ] `GetDirectBufferAddress` và `GetDirectBufferCapacity` được kiểm null/negative; output không read-only.
- [ ] `ByteBuffer.position/limit/slice` được xử lý rõ, native bắt đầu đúng vùng.
- [ ] Các direct buffer views không alias hoặc vùng overlap được kiểm trong native core.
- [ ] Không lưu raw JNI array pointer sau release hoặc native direct pointer sau backing memory free.
- [ ] JNI local/global reference và `JNIEnv*` thread association được quản đúng.
- [ ] `Bitmap` pixel format được xác nhận trước khi map sang core BGRA; `AndroidBitmap_lockPixels/unlockPixels` cân bằng.
- [ ] Android camera `Image.Plane.rowStride/pixelStride` và lifecycle `Image.close/ImageProxy.close` được test.
- [ ] AHardwareBuffer CPU/GPU access có usage/format/fence policy riêng, không coi mapping miễn phí.
- [ ] Có CheckJNI/native memory safety suite khi toolchain hỗ trợ.

### 23.3. Swift, C ABI và Objective-C++

- [ ] `image_core.h` tương thích **C**: các include/types/extern guards không yêu cầu C++ parser.
- [ ] C++ core build được thành library/framework và Swift bridging header/module map import symbol đúng.
- [ ] Input Swift `Data/Array` được xác nhận là **BGRA raster**, không phải JPEG/HEIF bytes.
- [ ] `withUnsafeBytes/withUnsafeMutableBytes` chỉ dùng pointer trong synchronous closure scope.
- [ ] Không truyền borrowed pointer qua `await/Task.detached` hoặc queue không quản owner.
- [ ] `Data(bytes:count:)` được đếm là data-ownership/copy operation khi dùng.
- [ ] `Array/Data` shared/mutated cases có test COW, không giả một số copies cố định trên mọi Swift version.
- [ ] `Data ↔ NSData/NSMutableData` bridging có profiler evidence hoặc ghi unknown.
- [ ] Objective-C++ wrapper `.mm` không giấu `CGContext.draw`/rasterization copies trong ABI-only result.
- [ ] `CVPixelBufferGetPixelFormatType` xác nhận `kCVPixelFormatType_32BGRA` cho core BGRA.
- [ ] NV12/planar buffers được xử lý qua plane APIs và algorithm/format conversion đúng.
- [ ] `CVPixelBufferLockBaseAddress/Unlock` cân bằng ngay cả khi lỗi.
- [ ] CVPixelBuffer source/output tách allocation hoặc có owner/fence nếu thiết kế in-place đặc biệt.
- [ ] Buffer pool không tái sử dụng output khi renderer/encoder còn đọc.
- [ ] Instruments/ASan/TSan được dùng cho safety/profiling theo target hỗ trợ, không tráo kết quả timing.

### 23.4. C++ ABI, correctness và robustness

- [ ] API nhận source/destination pointers, capacities, strides và dimensions **rõ ràng**.
- [ ] Kiểm width, height, rowBytes, pixel format, capacity **trước** dereference.
- [ ] Dùng checked arithmetic và giới hạn kích thước nguồn theo resource policy.
- [ ] Vùng source/destination chồng lấn một phần được reject hoặc thuật toán in-place có test chứng minh an toàn.
- [ ] Code xử lý từng pixel theo **row stride**, không đọc padding như pixel.
- [ ] Input chỉ đọc, output được owner cấp trước; không ghi tràn vùng cho phép.
- [ ] C++ không giữ pointer borrowed sau call trả về.
- [ ] Mã lỗi phân biệt bad argument, buffer too small, unsupported overlap/format và resource failures.
- [ ] Có reference pixel test B=1,G=2,R=3,A=4 → R'=252, giữ ba kênh còn lại.
- [ ] Có tests 1×1, odd/even dimensions, padded stride, huge dimensions, null, short buffer và cross-platform output parity.
- [ ] Có lifecycle tests: cancellation, frame reuse, app background/process death và queue backpressure.

### 23.5. Benchmark và profiling

- [ ] Platform/device/OS/build/ABI/toolchain/optimization flags được ghi đầy đủ.
- [ ] Core algorithm, pixel format, image dimensions và output validation tương đương giữa variants.
- [ ] Warm-up trước khi đo; số repetitions và phương pháp tổng hợp được công bố.
- [ ] Time source monotonic, không dùng network/server timestamp để tính nanoseconds per call.
- [ ] Có p50/p95 (và p99 khi samples đủ), không chọn một best run.
- [ ] Có native baseline và timed-mode tách khỏi instrumented counters để giảm probe effect.
- [ ] Input/output được preallocate khi **boundary-only**; có báo allocation cost trong **end-to-end**.
- [ ] Có anti-optimization output guard, không tính checksum vào benchmark nếu không cần.
- [ ] Có profiler dữ liệu CPU, allocations/native/graphics, GC/ARC và GPU sync khi phù hợp.
- [ ] Chạy ít nhất một thiết bị thật/platform nếu quyết định phát hành ảnh hưởng người dùng.
- [ ] Không lấy số đo từ sanitized build làm thông lượng release.
- [ ] Có processed FPS, frame drops, in-flight count và frame-age p95 cho live camera flow.
- [ ] Báo “không đo được” khi hardware counters/OS copies không thể quan sát đáng tin cậy.

### 23.6. Tài nguyên, bảo mật và quyền riêng tư

- [ ] Camera buffers/Java arrays/Swift Data/CVPixelBuffer có owner/lifetime explicit.
- [ ] Native-owned allocations có release/close contract, không double-free/dangling pointer.
- [ ] Cross-thread use và buffer reuse có đồng bộ thích hợp.
- [ ] Không đặt raw frame bytes, khách hàng, GPS/EXIF, access token hay signed URL vào logs/CI artifacts.
- [ ] Heap dump, Instruments trace và crash reports có quyền truy cập/retention thích hợp nếu chứa memory nhạy cảm.
- [ ] Test dùng ảnh synthetic, account-scope test IDs và không export real camera frames ngoài ý định.
- [ ] Một lỗi bridge không làm xóa tệp ảnh nguồn hoặc outbox đang chờ upload ngoại tuyến.
- [ ] Khi mobile app chọn xử lý nền, lịch OS không bị suy từ một JNI/Swift function call.
- [ ] Giảm copies không được làm đổi pixel format sai, blur hoặc giảm chất lượng kết quả nghiệp vụ.

### 23.7. Quy tắc quyết định tối ưu dựa trên số liệu

| Quan sát | Quyết định cần xem xét |
| --- | --- |
| JNI_REGION chiếm phần lớn latency và copies rõ | Thử direct buffer **đã tồn tại**, không chỉ copy array sang direct để có tên API đẹp |
| JNI_DIRECT_READY nhanh nhưng end-to-end không đổi | Tìm copy/format conversion trước JNI hoặc render/texture upload sau JNI |
| JNI array `isCopy=false` nhưng GC p95 tăng | Đo pinning/GC, cân nhắc owned buffer/copy-once |
| Swift Data path allocations cao | Xem output Data allocation, COW, Data↔NSData bridge và format materialization |
| CVPixelBuffer path lock tốn thời gian | Xem CPU/GPU sync, pool/format/capture output, không giả lock bằng 0 |
| Camera nghẽn khi giảm copies | Buffer lifetime quá dài; bounded copy để tách producer/consumer có thể tốt hơn |
| CPU→GPU transfer lớn | Thử GPU compute/shared allocation theo device capabilities |
| Kết quả pixel sai nhưng latency tốt | **Không chấp nhận tối ưu**; sửa format/stride/ownership trước |
| Native UAF/race khi dùng borrowed pointer | Ưu tiên an toàn/owned lifetime; số copies thấp không bù được crash |
| Copy counts/s giảm vì frames bị drop | Kiểm processed FPS và frame age, không công bố đây là lợi ích performance |

### 23.8. Một báo cáo đo hợp lệ nên kết thúc thế nào?

~~~text
STATUS: measurement completed / partial / blocked
RUN: synthetic run ID, device/OS/build/toolchain
PIPELINES: native baseline, JNI Region/Direct, Swift Data/CVPixelBuffer
FORMAT: BGRA8888, dimensions, source/dst row strides
CORRECTNESS: reference pixels matched or failure reason
APP-EXPLICIT COPIES: measured callsites + requested payload bytes
RUNTIME OBSERVATIONS: JNI isCopy, Swift allocations/COW indicators
UNKNOWN: runtime/driver copies not proven
LATENCY: p50, p95, repetitions, warm-ups
MEMORY: peak process/native/GPU and caveats
FRAME FLOW: processed FPS/dropped frames if camera
SAFETY: pointer ownership / concurrency validation results
DECISION: keep / change / investigate, with reason
~~~

Không ghi `STATUS=measurement completed` nếu chỉ làm **phân tích code**; khi đó nói rõ **“code-path count/theoretical bytes, device benchmark chưa chạy”**.

### 23.9. Tài liệu chính thức cần kiểm theo toolchain

Các APIs và kỹ thuật sử dụng JNI, C interop, Swift concurrency, CoreVideo và hardware buffers có khác biệt theo Android API level, ART, Swift/Xcode version và thiết bị. Trước khi triển khai/benchmark, kiểm tài liệu của đúng phiên bản:

- [Android Developers — JNI Tips](https://developer.android.com/training/articles/perf-jni)
- [Android Developers — NDK JNI reference](https://developer.android.com/ndk/guides/jni)
- [Oracle — JNI Specification, function reference](https://docs.oracle.com/javase/8/docs/technotes/guides/jni/spec/functions.html)
- [Android Developers — ByteBuffer](https://developer.android.com/reference/java/nio/ByteBuffer)
- [Android Developers — NDK Bitmap functions](https://developer.android.com/ndk/reference/group/bitmap)
- [Android Developers — AHardwareBuffer](https://developer.android.com/ndk/reference/group/a-hardware-buffer)
- [Android Developers — Image.Plane](https://developer.android.com/reference/android/media/Image.Plane)
- [Android Developers — Android Studio Profiler](https://developer.android.com/studio/profile)
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing)
- [Swift.org — C++ interoperability](https://www.swift.org/documentation/cxx-interop/)
- [Apple Developer — Data](https://developer.apple.com/documentation/foundation/data)
- [Apple Developer — CVPixelBuffer](https://developer.apple.com/documentation/corevideo/cvpixelbuffer)
- [Apple Developer — Core Video](https://developer.apple.com/documentation/corevideo)
- [Apple Developer — Instruments](https://developer.apple.com/tutorials/instruments)
- [Apple Developer — AVCaptureVideoDataOutput](https://developer.apple.com/documentation/avfoundation/avcapturevideodataoutput)
- [Apple Developer — Memory safety and diagnostics](https://developer.apple.com/documentation/xcode/diagnosing-memory-thread-and-crash-issues-early)

Những đường dẫn trên là **mục tiêu tra cứu cho người học**, không phải lời khẳng định tất cả API behavior/OS guarantees đều giống nhau trên mọi bản phát hành. Khi một ví dụ trong bài cần chỉnh theo toolchain, luôn giữ nguyên **nguyên tắc bounds, ownership, format và phân biệt copy/convert/alloc**.

### 23.10. Kết luận bài học

**Ghi nhớ:** Muốn đo số lần sao chép bộ đệm ảnh qua **JNI** và **Swift wrapper**, trước tiên phải chuẩn hóa **pixel format, width, height, row stride, input/output ownership** và xác định **đang đo đoạn nào**. `GetByteArrayRegion/SetByteArrayRegion` có copy semantics rõ; `GetByteArrayElements` có thể pin hoặc copy; `DirectByteBuffer/GetDirectBufferAddress` có thể tránh JNI array transfers nếu backing memory đã sẵn. Trên iOS, `Array/Data.withUnsafeBytes` cho mượn con trỏ trong closure, còn **COW, Data↔NSData bridge và CVPixelBuffer mapping** phải được đánh giá theo representation/runtime thật. Một frame BGRA 1920 × 1080 có **8.294.400 bytes**, nên hai full-frame transfers dư ở 30 FPS tương đương khoảng **474,61 MiB/s payload logic** — nhưng **không phải** số DRAM traffic vật lý đã đo. Hãy tách **copies, allocations, format conversions, mandatory output writes, CPU/GPU synchronization**; đối chiếu bằng counters, profiler, cùng C++ kernel và tests pixel correctness. **Zero-copy chỉ có giá trị khi buffer vẫn an toàn, kết quả đúng, latency/FPS thực tốt và vòng đời được quản rõ.**
