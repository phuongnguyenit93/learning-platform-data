# Truyền bộ đệm, sao chép dữ liệu và quyền sở hữu tài nguyên

Khi Java gọi mã native qua JNI, hai phía cần thống nhất dữ liệu nằm ở đâu, ai được phép đọc/ghi, vùng nhớ tồn tại bao lâu và ai chịu trách nhiệm giải phóng. Một lời gọi JNI có thể truyền `byte[]`, sao chép một vùng dữ liệu sang native buffer, truy cập một `DirectByteBuffer` hoặc bọc một vùng native allocation thành Java `ByteBuffer`. Các lựa chọn này khác nhau về chi phí copy, khả năng di chuyển bộ nhớ, vòng đời và quyền sở hữu.

Lỗi thường gặp không chỉ là copy quá nhiều. Một native pointer có thể được dùng sau khi Java array đã được release; native code có thể giữ địa chỉ của direct buffer sau khi object đã không còn reachable; Java có thể gọi `close()` trong khi native code vẫn đang dùng vùng nhớ; hoặc cả Java và C cùng giải phóng một allocation. Những lỗi này dẫn đến use-after-free, double-free, data corruption, crash ngoài heap hoặc memory leak khó truy vết.

Bài học thuộc chương **JNI và mã native** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ thực thi, mô hình bộ nhớ, GC đến luồng và quản lý tài nguyên; bài này tập trung vào cách truyền buffer an toàn, hiểu khi nào JNI copy dữ liệu, quản lý native allocation và thiết kế ownership rõ ràng.

Sau bài học, bạn có thể:

- Chọn giữa `Get/ReleaseByteArrayElements`, `Get/SetByteArrayRegion` và direct buffers.
- Giải thích vì sao `GetByteArrayElements` có thể pin hoặc copy và phải release đúng cách.
- Phân biệt các release modes `0`, `JNI_COMMIT` và `JNI_ABORT`.
- Dùng `GetPrimitiveArrayCritical` đúng giới hạn và tránh giữ critical section lâu.
- Truy cập `ByteBuffer.allocateDirect()` qua `GetDirectBufferAddress` và `GetDirectBufferCapacity`.
- Hiểu `NewDirectByteBuffer` chỉ tạo Java view, không tự chuyển quyền sở hữu native memory.
- Thiết kế ownership, lifetime, close/release và xử lý native pointer an toàn.
- Tránh use-after-free, double-free, leak, stale pointer và race khi Java/native cùng truy cập buffer.
- Chọn copy, zero-copy hoặc pooling dựa trên workload và đo đạc thực tế.
- Kiểm thử và chẩn đoán lỗi JNI bằng JFR, NMT, sanitizers và native debugging tools.

## 1. Bốn câu hỏi phải trả lời khi truyền buffer qua JNI

Trước khi chọn JNI API, hãy xác định:

1. **Memory location:** dữ liệu nằm trong Java heap hay native memory?
2. **Copy semantics:** JNI có thể tạo bản sao không, hay native code truy cập cùng vùng nhớ?
3. **Lifetime:** pointer/reference hợp lệ đến thời điểm nào?
4. **Ownership:** thành phần nào chịu trách nhiệm giải phóng allocation?

Một thiết kế tốt ghi rõ các quy tắc này trong API. Không nên để người gọi phải đoán pointer còn hợp lệ sau khi method trả về hay ai cần gọi `free()`.

### 1.1. Các kiểu truyền dữ liệu thường gặp

| Cách truyền | Memory chính | Có copy không? | Ai quản lý lifetime? |
|---|---|---|---|
| `byte[]` + `GetByteArrayElements` | Java heap hoặc temporary native copy | JVM có thể pin hoặc copy | JNI caller phải gọi `ReleaseByteArrayElements` trước khi kết thúc vùng dùng pointer. |
| `byte[]` + `Get/SetByteArrayRegion` | Java heap và native scratch buffer | Copy rõ ràng theo vùng | Native code quản lý scratch buffer; Java array do GC quản lý. |
| `ByteBuffer.allocateDirect()` | Native/direct memory do JVM quản lý | Có thể truy cập trực tiếp qua JNI | Java/JVM quản lý buffer; native chỉ mượn pointer trong lifetime được bảo đảm. |
| `NewDirectByteBuffer()` | Native memory do native code cấp phát | Không copy payload khi tạo view | Native owner phải giữ memory sống và giải phóng đúng lúc. |

“Zero-copy” thường là mô tả đường truyền dữ liệu không tạo thêm bản sao payload ở một ranh giới cụ thể. Nó không có nghĩa không có metadata, wrapper, synchronization, cache effects hoặc copy ở tầng I/O khác.

## 2. Truyền Java primitive array bằng `GetByteArrayElements`

JNI cung cấp `GetByteArrayElements()` để lấy pointer đến phần tử của Java `byte[]`. JVM có thể trả về địa chỉ trực tiếp của array sau khi pin nó, hoặc tạo một native copy rồi trả pointer tới bản sao. Ứng dụng không được giả định JVM luôn chọn một cách cụ thể.

Ví dụ Java:

```java
public final class ArrayOps {
    static {
        System.loadLibrary("arrayops");
    }

    public static native void xorInPlace(byte[] data, byte key);
}
```

Native C:

```c
#include <jni.h>

JNIEXPORT void JNICALL
Java_ArrayOps_xorInPlace(JNIEnv *env, jclass type,
                         jbyteArray data, jbyte key) {
    if (data == NULL) {
        return; /* Java caller nên xác thực null trước khi gọi. */
    }

    jboolean is_copy = JNI_FALSE;
    jbyte *elements = (*env)->GetByteArrayElements(env, data, &is_copy);
    if (elements == NULL) {
        return; /* Thường có pending exception, ví dụ OutOfMemoryError. */
    }

    jsize length = (*env)->GetArrayLength(env, data);
    for (jsize i = 0; i < length; i++) {
        elements[i] = (jbyte) (elements[i] ^ key);
    }

    (*env)->ReleaseByteArrayElements(env, data, elements, 0);
}
```

`ReleaseByteArrayElements(..., 0)` yêu cầu copy nội dung về Java array nếu JVM đã tạo copy, rồi giải phóng copy hoặc bỏ pin theo implementation. Vì code sửa dữ liệu, mode `0` là lựa chọn phù hợp.

### 2.1. Vì sao phải release?

Pointer trả về chỉ hợp lệ theo hợp đồng của JNI trong khoảng từ `GetByteArrayElements` đến `ReleaseByteArrayElements`. Sau release:

- Không dereference pointer nữa.
- Không lưu pointer vào global/static state để dùng ở lần gọi sau.
- Không truyền pointer cho background thread rồi trả JNI method trước khi background work kết thúc.
- Không gọi release lần thứ hai cho cùng một pointer.

Nếu JVM pin array, không release có thể giữ object khỏi di chuyển và gây ảnh hưởng GC. Nếu JVM copy array, không release sẽ làm native buffer leak.

### 2.2. `isCopy` có ý nghĩa gì?

Tham số `isCopy` có thể báo JNI đã trả một bản copy hay không. Nó hữu ích cho chẩn đoán, nhưng không nên dùng để tạo logic correctness phụ thuộc vào việc JVM pin hay copy. Code phải đúng trong cả hai trường hợp.

### 2.3. Đọc dữ liệu mà không sửa array

Nếu native code chỉ đọc, có thể release với `JNI_ABORT`:

```c
jbyte *elements = (*env)->GetByteArrayElements(env, data, NULL);
if (elements == NULL) {
    return;
}

long checksum = 0;
jsize length = (*env)->GetArrayLength(env, data);
for (jsize i = 0; i < length; i++) {
    checksum += (unsigned char) elements[i];
}

(*env)->ReleaseByteArrayElements(env, data, elements, JNI_ABORT);
```

Với bản copy, `JNI_ABORT` bỏ thay đổi trên bản sao và giải phóng nó mà không copy back. Nếu JVM đã pin array trực tiếp, thay đổi đã ghi trực tiếp vào Java array thì không thể “undo” bằng `JNI_ABORT`. Vì vậy, chỉ dùng mode này khi native code thực sự không ghi dữ liệu cần loại bỏ.

## 3. Release modes: `0`, `JNI_COMMIT`, `JNI_ABORT`

`ReleaseByteArrayElements` và các hàm tương ứng cho primitive arrays nhận một mode:

| Mode | Nếu JNI đã copy array | Nếu JNI đã pin array |
|---|---|---|
| `0` | Copy dữ liệu về Java array rồi giải phóng bản copy. | Bỏ pin và hoàn tất truy cập. |
| `JNI_COMMIT` | Copy dữ liệu về Java array nhưng chưa giải phóng bản copy; vẫn cần release cuối cùng. | Không tạo tác dụng copy riêng; pointer vẫn phải được release sau đó. |
| `JNI_ABORT` | Bỏ thay đổi trên bản copy và giải phóng bản copy. | Bỏ pin; thay đổi đã ghi trực tiếp không được rollback. |

### 3.1. Dùng `JNI_COMMIT` đúng cách

`JNI_COMMIT` không phải mode release cuối cùng cho bản copy. Nếu đã commit mà vẫn giữ pointer, cần gọi `ReleaseByteArrayElements` lần nữa với mode thích hợp để kết thúc vùng truy cập.

Ví dụ khái niệm:

```c
jbyte *elements = (*env)->GetByteArrayElements(env, data, NULL);
if (elements == NULL) {
    return;
}

/* Cập nhật một phần dữ liệu. */
elements[0] = 42;
(*env)->ReleaseByteArrayElements(env, data, elements, JNI_COMMIT);

/* Có thể tiếp tục dùng pointer nếu JNI_COMMIT chưa giải phóng copy. */
/* ... */

(*env)->ReleaseByteArrayElements(env, data, elements, 0);
```

Không dùng `JNI_COMMIT` chỉ vì muốn “an toàn hơn”. Nếu chỉ cần một lần đọc hoặc ghi, mode `0`/`JNI_ABORT` đơn giản hơn và ít nguy cơ quên release cuối cùng.

## 4. Copy rõ ràng bằng `Get/SetByteArrayRegion`

Nếu cần một native buffer riêng hoặc chỉ xử lý một phần array, region APIs làm rõ copy semantics:

- `GetByteArrayRegion`: copy một vùng từ Java array sang native memory do caller cung cấp.
- `SetByteArrayRegion`: copy một vùng từ native memory về Java array.

Ví dụ:

```c
#include <jni.h>
#include <stdlib.h>

JNIEXPORT void JNICALL
Java_ArrayOps_invertRegion(JNIEnv *env, jclass type,
                           jbyteArray data, jint offset, jint count) {
    if (data == NULL || offset < 0 || count < 0) {
        return;
    }

    jsize length = (*env)->GetArrayLength(env, data);
    if (offset > length || count > length - offset) {
        jclass ex = (*env)->FindClass(env, "java/lang/IndexOutOfBoundsException");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "Invalid array range");
        }
        return;
    }

    if (count == 0) {
        return;
    }

    jbyte *scratch = (jbyte *) malloc((size_t) count);
    if (scratch == NULL) {
        jclass ex = (*env)->FindClass(env, "java/lang/OutOfMemoryError");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "Native scratch allocation failed");
        }
        return;
    }

    (*env)->GetByteArrayRegion(env, data, offset, count, scratch);
    if (!(*env)->ExceptionCheck(env)) {
        for (jint i = 0; i < count; i++) {
            scratch[i] = (jbyte) ~scratch[i];
        }
        (*env)->SetByteArrayRegion(env, data, offset, count, scratch);
    }

    free(scratch);
}
```

Các region calls kiểm tra phạm vi theo JNI contract và có thể để lại pending exception. Code cần kiểm tra exception trước khi tiếp tục dùng kết quả. Scratch buffer do native code cấp phát phải được `free()` trên mọi đường thoát sau khi cấp phát thành công.

### 4.1. Khi region APIs phù hợp?

- Chỉ cần xử lý một đoạn nhỏ của array.
- Muốn copy semantics rõ ràng, không phụ thuộc pin/copy do JVM chọn.
- Muốn native code giữ scratch buffer riêng trong thời gian xử lý đồng bộ.
- Không muốn giữ Java array pin trong một đoạn xử lý dài.

Trade-off là copy có chi phí CPU và memory bandwidth. Với payload nhỏ hoặc cần xử lý một vùng, sự rõ ràng và thời gian pin ngắn có thể quan trọng hơn việc tránh copy.

## 5. `GetPrimitiveArrayCritical`: critical access có giới hạn

JNI có `GetPrimitiveArrayCritical` và `ReleasePrimitiveArrayCritical` cho một số đường truy cập primitive arrays. JVM có thể cung cấp pointer trực tiếp hoặc copy tùy implementation. API này được thiết kế cho một vùng critical rất ngắn, nơi JVM có thể hạn chế một số hoạt động GC hoặc pin object.

Ví dụ:

```c
/* Giả sử data là jbyteArray hợp lệ; lấy length trước critical region. */
jsize length = (*env)->GetArrayLength(env, data);
if ((*env)->ExceptionCheck(env)) {
    return;
}

jboolean is_copy = JNI_FALSE;
jbyte *bytes = (jbyte *) (*env)->GetPrimitiveArrayCritical(
        env, data, &is_copy);
if (bytes == NULL) {
    return;
}

/* Chỉ làm phép tính ngắn, không block và không gọi JNI API khác. */
for (jsize i = 0; i < length; i++) {
    bytes[i] = (jbyte) (bytes[i] + 1);
}

(*env)->ReleasePrimitiveArrayCritical(env, data, bytes, 0);
```

Trong critical region:

- Không gọi JNI functions khác, trừ những trường hợp được JNI specification cho phép.
- Không gọi code có thể block, chờ I/O, lấy lock lâu hoặc chờ thread khác.
- Không thực hiện công việc dài hoặc không xác định thời gian.
- Luôn gọi `ReleasePrimitiveArrayCritical` càng sớm càng tốt.
- Không giữ pointer sau release.

Critical access có thể ảnh hưởng khả năng GC tiến triển. Không dùng nó như một cách tổng quát để có “zero-copy array” trong suốt một tác vụ dài.

## 6. Java-owned direct buffer

`ByteBuffer.allocateDirect()` tạo một direct buffer có backing memory ngoài Java heap theo implementation. Java vẫn quản lý object `ByteBuffer` và lifecycle backing memory. JNI có thể lấy địa chỉ vùng nhớ bằng `GetDirectBufferAddress` và capacity bằng `GetDirectBufferCapacity`.

Java:

```java
import java.nio.ByteBuffer;

public final class DirectOps {
    static {
        System.loadLibrary("directops");
    }

    private static native void invert(ByteBuffer buffer, int offset, int length);

    public static void run() {
        ByteBuffer buffer = ByteBuffer.allocateDirect(4096);
        buffer.position(128);
        buffer.limit(1024);

        int offset = buffer.position();
        int length = buffer.remaining();
        invert(buffer, offset, length);
    }
}
```

Native C:

```c
#include <jni.h>

JNIEXPORT void JNICALL
Java_DirectOps_invert(JNIEnv *env, jclass type,
                      jobject buffer, jint offset, jint length) {
    void *base = (*env)->GetDirectBufferAddress(env, buffer);
    jlong capacity = (*env)->GetDirectBufferCapacity(env, buffer);

    if (base == NULL || capacity < 0) {
        jclass ex = (*env)->FindClass(env, "java/lang/IllegalArgumentException");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "A supported direct ByteBuffer is required");
        }
        return;
    }

    if (offset < 0 || length < 0 || (jlong) offset > capacity
            || (jlong) length > capacity - (jlong) offset) {
        jclass ex = (*env)->FindClass(env, "java/lang/IndexOutOfBoundsException");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "Invalid direct buffer range");
        }
        return;
    }

    jbyte *bytes = (jbyte *) base + offset;
    for (jint i = 0; i < length; i++) {
        bytes[i] = (jbyte) ~bytes[i];
    }
}
```

`GetDirectBufferAddress` trả địa chỉ vùng nhớ của direct buffer; JNI không tự áp dụng Java `position()` hoặc `limit()` vào pointer. Vì vậy, code truyền offset/length rõ ràng và kiểm tra với capacity. Một lựa chọn khác là tạo `slice()` ở Java để view có vùng bắt đầu riêng, nhưng native code vẫn phải kiểm tra capacity và length.

### 6.1. Lifetime của Java-owned direct buffer

Trong lời gọi JNI đồng bộ, tham số `buffer` giữ Java object reachable trong thời gian native method đang chạy. Native code chỉ nên mượn pointer trong lời gọi đó và không giữ lại sau khi trả về.

Nếu native code cần dùng pointer sau khi JNI method kết thúc, nó phải có một hợp đồng lifetime khác: giữ global reference tới Java buffer hoặc dùng owner/lease rõ ràng, phối hợp close và đảm bảo backing memory không được giải phóng trong khi native worker còn truy cập. Chỉ lưu `void *` không giữ object Java sống.

Không gọi `free()` trên pointer lấy từ `GetDirectBufferAddress` của buffer được tạo bằng `ByteBuffer.allocateDirect()`. JVM quản lý backing memory đó.

### 6.2. Direct buffer không tự động nhanh hơn

Direct buffers hữu ích khi native I/O hoặc native library có thể truy cập trực tiếp vùng nhớ. Nhưng chúng có chi phí allocation, native memory pressure, lifecycle và có thể cần copy ở tầng khác. Với payload nhỏ hoặc chỉ dùng một lần, `byte[]` có thể đơn giản và nhanh hơn.

## 7. `position`, `limit`, `capacity` và vùng nhớ native

Java `ByteBuffer` có ba thuộc tính quan trọng:

- `capacity`: tổng dung lượng của buffer.
- `position`: vị trí bắt đầu đọc/ghi hiện tại.
- `limit`: ranh giới cuối của vùng đang đọc/ghi.

JNI direct-buffer functions cung cấp địa chỉ và capacity; chúng không tự chuyển `position`/`limit` thành offset và length cho native code.

Ví dụ, nếu `position=128`, `limit=1024`, thì vùng dữ liệu còn lại có offset 128 và length 896. Native code cần nhận hai giá trị đó hoặc Java tạo view:

```java
ByteBuffer window = buffer.slice();
nativeProcess(window, window.remaining());
```

`slice()` tạo một view chia sẻ backing memory với buffer gốc, bắt đầu tại position hiện tại và có capacity bằng số byte còn lại. Nó không copy payload. Khi native code truy cập view, pointer/capacity tương ứng view được truyền vào.

`duplicate()` cũng chia sẻ nội dung nhưng có position/limit riêng. `asReadOnlyBuffer()` tạo view chỉ đọc ở Java API; native pointer không tự bị giới hạn thành read-only bởi việc Java view là read-only. Nếu native code có quyền ghi pointer, nó có thể sửa backing memory; cần enforce quyền truy cập ở API native.

## 8. `NewDirectByteBuffer`: bọc native memory thành Java view

`NewDirectByteBuffer()` tạo một Java direct `ByteBuffer` view trên vùng memory đã có. Nó không copy payload và cũng không tự chuyển quyền sở hữu vùng native allocation sang Java.

Native C:

```c
#include <jni.h>
#include <stdint.h>
#include <stdlib.h>

JNIEXPORT jobject JNICALL
Java_NativeRegion_wrap(JNIEnv *env, jclass type,
                       jlong address, jlong capacity) {
    if (address == 0 || capacity < 0) {
        return NULL;
    }

    void *memory = (void *) (intptr_t) address;
    return (*env)->NewDirectByteBuffer(env, memory, capacity);
}
```

Java có thể dùng buffer như một direct `ByteBuffer`, nhưng native owner vẫn phải giữ vùng memory sống cho đến khi không còn Java view hoặc native consumer nào sử dụng nó.

### 8.1. Ai giải phóng vùng nhớ?

Nếu native code cấp phát bằng `malloc()`, native owner thường phải giải phóng bằng `free()` đúng một lần. Việc tạo `ByteBuffer` view không làm `free()` tự động và cũng không làm Java GC biết cách giải phóng allocation tùy ý.

Nếu memory được cấp phát bởi một API native khác, phải dùng đúng cặp release của API đó; không thay bằng `free()` trừ khi contract cho phép.

### 8.2. Không free khi Java view còn được dùng

Nếu native owner gọi `free()` trong khi Java `ByteBuffer` vẫn được đọc/ghi, Java có thể truy cập vùng nhớ đã giải phóng. Kết quả là memory corruption hoặc process crash; GC không thể sửa lỗi này.

Ngược lại, nếu native owner không bao giờ release allocation, vùng memory có thể leak dù Java wrapper đã unreachable.

## 9. Mô hình ownership cho native memory

Mọi API chia sẻ native buffer cần xác định rõ một trong các mô hình:

| Mô hình | Owner | Bên còn lại được làm gì? | Quy tắc release |
|---|---|---|---|
| Java-owned | JVM/Java direct buffer | Native mượn pointer trong call hoặc lease được bảo vệ. | Không `free()` từ native code. |
| Native-owned | Native component | Java giữ view/handle để truy cập. | Native owner release đúng một lần sau khi mọi consumer kết thúc. |
| Caller-owned | Bên gọi cấp phát | API nhận buffer để xử lý đồng bộ hoặc theo lease. | Caller release sau khi API hoàn tất. |
| Transferred ownership | Bên nhận sau thời điểm transfer | Bên gửi không dùng hoặc release nữa. | Bên nhận chịu trách nhiệm release theo contract. |
| Shared reference-counted | Một owner/manager theo dõi nhiều consumer | Các consumer acquire/release lease. | Free khi reference/lease count về 0 và không còn operation đang chạy. |

Tránh mô hình “cả hai bên đều có thể free”. Nếu ownership được chuyển, thời điểm transfer phải rõ ràng và không còn alias nào được sử dụng theo contract cũ.

### 9.1. Ownership và lifetime là hai khái niệm liên quan nhưng khác nhau

Owner là thành phần có trách nhiệm release. Lifetime là khoảng thời gian vùng memory còn hợp lệ. Một Java object có thể vẫn reachable trong khi native allocation đã bị free; ngược lại native allocation có thể còn tồn tại dù Java wrapper đã unreachable.

Vì vậy, chỉ nhìn GC reachability là không đủ để xác định native pointer hợp lệ. Cần explicit lifetime protocol.

## 10. Ví dụ wrapper `AutoCloseable` cho native-owned memory

Ví dụ sau minh họa một native allocation được bọc bằng direct `ByteBuffer`. Wrapper giữ view private, cung cấp các thao tác đồng bộ và release qua `close()`. `Cleaner` chỉ là fallback nếu caller quên close; đường chính vẫn là explicit close.

Java (class đặt trong package mặc định để tên JNI symbol trong ví dụ C ngắn gọn):

```java
import java.lang.ref.Cleaner;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.atomic.AtomicLong;

public final class NativeRegion implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    static {
        System.loadLibrary("nativeregion");
    }

    private static final class Releaser implements Runnable {
        private final AtomicLong address;

        Releaser(long address) {
            this.address = new AtomicLong(address);
        }

        long address() {
            return address.get();
        }

        @Override
        public void run() {
            long value = address.getAndSet(0L);
            if (value != 0L) {
                free0(value);
            }
        }
    }

    private final Releaser releaser;
    private final Cleaner.Cleanable cleanable;
    private final ByteBuffer view;
    private final int capacity;

    public NativeRegion(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        long address = allocate0(capacity);
        if (address == 0L) {
            throw new OutOfMemoryError("Native allocation failed");
        }

        ByteBuffer buffer = wrap0(address, capacity);
        if (buffer == null) {
            /* wrap0 tự giải phóng allocation nếu không tạo được view. */
            throw new IllegalStateException("Cannot create direct ByteBuffer view");
        }

        this.releaser = new Releaser(address);
        this.cleanable = CLEANER.register(this, releaser);
        this.view = buffer.order(ByteOrder.nativeOrder());
        this.capacity = capacity;
    }

    private void ensureOpen() {
        if (releaser.address() == 0L) {
            throw new IllegalStateException("NativeRegion is closed");
        }
    }

    public synchronized void fill(byte value) {
        ensureOpen();
        fill0(releaser.address(), capacity, value);
    }

    public synchronized byte get(int index) {
        ensureOpen();
        return view.get(index);
    }

    public synchronized void put(int index, byte value) {
        ensureOpen();
        view.put(index, value);
    }

    @Override
    public synchronized void close() {
        cleanable.clean();
    }

    private static native long allocate0(long bytes);
    private static native ByteBuffer wrap0(long address, long bytes);
    private static native void fill0(long address, long bytes, byte value);
    private static native void free0(long address);
}
```

Native C (các JNI symbol tương ứng class ở package mặc định):

```c
#include <jni.h>
#include <stdint.h>
#include <stdlib.h>

JNIEXPORT jlong JNICALL
Java_NativeRegion_allocate0(JNIEnv *env, jclass type, jlong bytes) {
    if (bytes <= 0 || (uint64_t) bytes > (uint64_t) SIZE_MAX) {
        return 0;
    }

    void *memory = malloc((size_t) bytes);
    return (jlong) (intptr_t) memory;
}

JNIEXPORT jobject JNICALL
Java_NativeRegion_wrap0(JNIEnv *env, jclass type,
                        jlong address, jlong bytes) {
    if (address == 0 || bytes <= 0) {
        return NULL;
    }
    void *memory = (void *) (intptr_t) address;
    jobject buffer = (*env)->NewDirectByteBuffer(env, memory, bytes);
    if (buffer == NULL) {
        /* Ownership chuyển vào wrap0; failure path phải free đúng một lần. */
        free(memory);
    }
    return buffer;
}

JNIEXPORT void JNICALL
Java_NativeRegion_fill0(JNIEnv *env, jclass type,
                        jlong address, jlong bytes, jbyte value) {
    if (address == 0 || bytes < 0) {
        return;
    }

    jbyte *memory = (jbyte *) (intptr_t) address;
    for (jlong i = 0; i < bytes; i++) {
        memory[i] = value;
    }
}

JNIEXPORT void JNICALL
Java_NativeRegion_free0(JNIEnv *env, jclass type, jlong address) {
    if (address != 0) {
        free((void *) (intptr_t) address);
    }
}
```

Trong wrapper này, `wrap0` nhận trách nhiệm cleanup nếu không tạo được Java view. Vì vậy constructor không gọi `free0()` lần nữa khi nhận `null`, tránh double-free. Nếu `NewDirectByteBuffer` để lại pending exception, native allocation vẫn được giải phóng trước khi exception quay về Java.

### 10.1. Vì sao wrapper không trả view ra ngoài?

Nếu public method trả về `ByteBuffer`, caller có thể giữ buffer sau khi wrapper đóng. Khi đó `close()` giải phóng native memory nhưng buffer vẫn tồn tại và có thể bị đọc/ghi. Wrapper trên giữ view private và chỉ cung cấp các thao tác được đồng bộ với `close()`.

Trong API thực tế, có thể cung cấp lease hoặc scoped callback để native/Java consumer dùng buffer trong khoảng lifetime được bảo vệ. Không nên trả raw pointer hoặc buffer view tùy tiện nếu không thể kiểm soát việc nó bị giữ lại.

### 10.2. Vai trò của `Cleaner`

Cleaner là fallback để giải phóng native memory nếu wrapper bị bỏ quên. Cleanup action không được giữ strong reference tới `NativeRegion`, nếu không object sẽ không thể trở nên unreachable. `Releaser` chỉ giữ `AtomicLong` chứa address và gọi `free0()` đúng một lần bằng `getAndSet(0)`.

Cleaner chạy không xác định thời điểm; nó không thay thế `try-with-resources` hoặc explicit `close()`. Ứng dụng cần quản lý native memory có giới hạn nên đóng rõ ràng:

```java
try (NativeRegion region = new NativeRegion(4096)) {
    region.fill((byte) 7);
    region.put(0, (byte) 42);
    System.out.println(region.get(0));
}
```

### 10.3. Giới hạn của ví dụ pointer-as-`long`

Ví dụ chuyển native pointer qua `jlong` nhằm minh họa ownership. Đây là kỹ thuật low-level, cần kiểm soát chặt ABI, pointer width, validation và quyền truy cập. Không expose address cho input không tin cậy hoặc để Java tự tạo địa chỉ tùy ý. API production thường an toàn hơn nếu dùng opaque handle do native library quản lý và tra cứu qua bảng handle.

## 11. Native asynchronous work và lease

Nếu native code khởi chạy worker thread và tiếp tục dùng buffer sau khi JNI method trả về, lifetime không còn được bảo vệ chỉ bởi local reference hoặc Java method call.

Ví dụ nguy hiểm:

```c
JNIEXPORT void JNICALL
Java_NativeOps_startAsync(JNIEnv *env, jclass type, jobject buffer) {
    void *address = (*env)->GetDirectBufferAddress(env, buffer);
    start_native_worker(address); /* Worker giữ pointer sau khi hàm return. */
}
```

Sau khi JNI method return:

- Local reference `buffer` hết scope.
- Java object có thể trở nên unreachable.
- JVM có thể thu hồi backing memory theo lifecycle của direct buffer.
- Native worker có thể dereference pointer đã hết lifetime.

### 11.1. Giữ global reference chưa đủ nếu vẫn cho phép close

Native code có thể gọi `NewGlobalRef` để giữ Java buffer object reachable và phải gọi `DeleteGlobalRef` khi worker hoàn tất. Điều này giúp giữ object sống, nhưng không ngăn application gọi một native `close()` khác để giải phóng native-owned memory hoặc không ngăn một API khác mutate cùng buffer.

Global reference giải quyết reachability; nó không tự định nghĩa ownership, exclusivity hoặc synchronization.

### 11.2. Thiết kế lease

Một lease giữ quyền truy cập vùng nhớ trong khoảng operation đang chạy. Owner chỉ release allocation khi:

1. Không nhận thêm lease mới.
2. Mọi operation đang chạy đã hoàn tất hoặc bị hủy an toàn.
3. Không còn Java/native consumer nào có thể dereference pointer.
4. Native allocation được release đúng một lần.

Một mô hình phổ biến là reference count hoặc state machine `OPEN → CLOSING → CLOSED`. `close()` chuyển sang CLOSING, ngăn lease mới; khi active leases về 0 thì giải phóng. Nếu cancellation không thể dừng native operation ngay, owner phải chờ completion trước khi free.

### 11.3. Không free khi native worker còn chạy

Một native worker có thể đang đọc buffer ngay cả khi Java task đã timeout. Timeout phía Java không tự bảo đảm native work đã dừng. Cần API cancellation/completion của native library và chờ xác nhận không còn truy cập trước khi giải phóng.

## 12. Copy, pin hay direct access: chọn theo workload

Không có một cách truyền buffer tốt nhất cho mọi payload.

| Workload | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Payload nhỏ, gọi JNI một lần | `byte[]` với region APIs hoặc elements | Đơn giản, copy cost có thể nhỏ hơn chi phí quản lý native buffer. |
| Chỉ đọc/ghi một đoạn array | `Get/SetByteArrayRegion` | Copy rõ ràng, giới hạn vùng dữ liệu. |
| Native xử lý đồng bộ toàn bộ primitive array | `Get/ReleaseByteArrayElements` | JVM chọn pin/copy; code cần release đúng. |
| Critical loop rất ngắn, không block | `GetPrimitiveArrayCritical` nếu thực sự cần và đo được lợi ích | Có thể giảm copy nhưng ảnh hưởng GC; dùng thận trọng. |
| I/O/native processing lớn hoặc lặp lại | Direct `ByteBuffer` | Có thể tránh copy tại ranh giới Java/native cụ thể. |
| Native library cấp phát và quản lý buffer lâu dài | Native-owned memory + explicit owner/lease | Ownership/lifecycle được mô tả rõ. |

### 12.1. Chi phí cần đo

- Số byte copy và số lần copy trên mỗi request.
- Allocation rate của heap và native memory.
- Thời gian JNI transition và native processing.
- GC pauses hoặc pinning/critical-section effects.
- Direct memory pressure và cleanup latency.
- Throughput, p95/p99 latency và CPU utilization.
- Contention khi nhiều thread cùng truy cập buffer.

Zero-copy có thể giảm memory bandwidth nhưng tăng độ phức tạp ownership và lifetime. Nếu buffer nhỏ hoặc thời gian xử lý ngắn, copy có thể là lựa chọn tốt hơn.

## 13. Thread safety và chia sẻ buffer

Java `ByteBuffer` không thread-safe. `duplicate()` và `slice()` tạo view có position/limit riêng nhưng chia sẻ backing memory. Native pointer cũng truy cập cùng vùng dữ liệu nếu được lấy từ view đó.

Nếu Java thread A ghi trong khi native thread B đọc, cần một synchronization protocol rõ ràng:

- Một bên ghi, bên kia đọc theo handoff có happens-before.
- Dùng lock hoặc atomic state để điều phối quyền truy cập.
- Dùng ring buffer với producer/consumer indices và memory ordering đã được chứng minh.
- Không free/reuse buffer khi consumer vẫn còn xử lý.

Không giả định JNI call tự động serialize mọi truy cập từ các thread khác. JNI transition không phải khóa cho buffer được chia sẻ.

### 13.1. Reuse và pool

Direct/native buffer pool có thể giảm chi phí allocation, nhưng pool phải có capacity hữu hạn và lifecycle rõ ràng:

- Buffer chỉ được trả pool khi mọi consumer hoàn tất.
- Không trả buffer vào pool khi native worker còn giữ pointer.
- Xóa hoặc reset dữ liệu nhạy cảm trước khi tái sử dụng nếu cần.
- Giới hạn tổng pooled bytes, không chỉ số lượng buffer.
- Có timeout/eviction và metrics cho leased, free, pending buffers.

Pool không đúng có thể biến allocation pressure thành use-after-reuse hoặc memory retention lâu dài.

## 14. Exception handling và cleanup trong JNI

JNI functions có thể để lại pending exception. Khi exception đang pending, native code phải tuân thủ các giới hạn JNI; không tiếp tục gọi các API tùy ý như thể không có lỗi.

Nguyên tắc:

- Kiểm tra kết quả allocation và JNI calls có thể thất bại.
- Kiểm tra `ExceptionCheck()` sau các thao tác có thể ném exception khi cần.
- Cleanup native allocations trước khi return.
- Không ghi đè pending exception bằng exception khác trừ khi có lý do rõ ràng.
- Không gọi `Release...` với pointer chưa được acquire thành công.
- Bảo đảm mọi đường return sau acquire đều release.

Một mẫu cleanup dùng một nhãn trong C:

```c
jbyte *elements = NULL;
void *scratch = NULL;

elements = (*env)->GetByteArrayElements(env, data, NULL);
if (elements == NULL) {
    goto cleanup;
}

scratch = malloc(1024);
if (scratch == NULL) {
    /* Có thể ném OutOfMemoryError tại đây. */
    goto cleanup;
}

/* Xử lý dữ liệu. */

cleanup:
    free(scratch);
    if (elements != NULL) {
        (*env)->ReleaseByteArrayElements(env, data, elements, 0);
    }
```

Ví dụ minh họa cleanup tập trung; code production phải chọn release mode phù hợp với việc có sửa array hay không và tránh thực hiện thao tác JNI không hợp lệ khi exception đang pending.

## 15. Các lỗi ownership thường gặp

| Lỗi | Nguyên nhân | Hậu quả | Cách phòng tránh |
|---|---|---|---|
| Quên `ReleaseByteArrayElements` | Không kết thúc vùng acquire. | Native copy leak hoặc array bị pin lâu. | Dùng cleanup path đảm bảo release. |
| Dùng pointer sau release | Pointer đã hết lifetime theo JNI contract. | Use-after-release/corruption. | Không lưu pointer qua ranh giới release. |
| Dùng `JNI_ABORT` sau khi đã pin và ghi dữ liệu với kỳ vọng rollback | Thay đổi đã ghi trực tiếp vào array. | Java thấy dữ liệu đã đổi. | Chỉ dùng abort khi không cần commit; không dựa vào pin/copy choice. |
| Giữ `GetPrimitiveArrayCritical` lâu | Critical region làm hạn chế GC/runtime progress. | GC pause/latency và starvation. | Giữ cực ngắn, không block hoặc gọi JNI API khác. |
| `free()` pointer từ `allocateDirect()` | Java/JVM sở hữu backing memory. | Double-free hoặc crash. | Không free pointer Java-owned. |
| Không free pointer bọc bằng `NewDirectByteBuffer` | Nhầm Java view tự sở hữu memory. | Native memory leak. | Native owner explicit close/release. |
| Free native memory khi ByteBuffer còn dùng | Lifetime không được đồng bộ. | Use-after-free. | Lease/close protocol và chờ consumer hoàn tất. |
| Java và native cùng free | Ownership mơ hồ. | Double-free. | Chỉ một owner chịu trách nhiệm release. |
| Native async giữ pointer sau JNI return | Local reference/lifetime đã hết. | Pointer stale. | Global ref + lease/completion protocol; giữ allocation sống. |
| Hai thread ghi/đọc buffer không đồng bộ | Không có ownership handoff. | Race/data corruption. | Lock, atomic protocol hoặc single-owner design. |
| Pool reuse buffer quá sớm | Consumer chưa hoàn tất. | Dữ liệu request khác ghi đè. | Trả pool sau khi lease cuối kết thúc. |

## 16. Công cụ chẩn đoán và kiểm thử

### 16.1. NMT

Native Memory Tracking có thể giúp theo dõi các allocation native do HotSpot instrument. Tuy nhiên, JNI library tự gọi `malloc()` hoặc dùng allocator riêng có thể không xuất hiện đầy đủ trong NMT. So sánh NMT với RSS/container memory và dùng native allocator profiler khi có chênh lệch.

### 16.2. JFR

JFR có thể ghi allocation, GC, thread, native method sampling hoặc các event runtime tùy JDK/profile. JFR không thay thế ownership audit và không đảm bảo nhìn thấy mọi native allocation.

### 16.3. Sanitizers và native debuggers

Trong môi trường build/test phù hợp:

- **AddressSanitizer (ASan):** tìm out-of-bounds, use-after-free và một số memory errors.
- **UndefinedBehaviorSanitizer (UBSan):** tìm một số hành vi undefined trong C/C++.
- **Valgrind/Memcheck:** phát hiện invalid access và một số leak trên nền tảng hỗ trợ.
- **Native debugger:** xem stack, pointer, allocation/free path khi process crash.

Các công cụ có yêu cầu build/runtime và overhead riêng; không phải mọi môi trường production đều có thể chạy chúng.

### 16.4. Kiểm thử lifecycle

Thiết kế test cho các tình huống:

1. Native call thành công.
2. Native allocation thất bại.
3. JNI call ném exception sau khi đã acquire buffer.
4. Caller đóng wrapper hai lần.
5. Hai thread cùng gọi close và access.
6. Native operation đang chạy khi caller yêu cầu close.
7. Cancellation/timeout xảy ra giữa native work.
8. Buffer được tái sử dụng từ pool.
9. Buffer lớn và số lần gọi lớn.
10. Stress test dưới GC pressure.

## 17. Quy trình chọn API truyền buffer

1. Xác định payload size, số lần truyền và tần suất gọi JNI.
2. Xác định native code cần đọc, ghi hay giữ buffer sau khi method trả về.
3. Nếu dữ liệu nhỏ hoặc chỉ xử lý một lần, thử `byte[]` với region APIs trước.
4. Nếu cần pointer tới primitive array, dùng `Get/Release...` và release đúng mode.
5. Chỉ dùng critical APIs cho đoạn rất ngắn, không block và có benchmark chứng minh lợi ích.
6. Nếu cần direct access cho I/O hoặc xử lý lớn, cân nhắc Java-owned direct buffer.
7. Nếu native code cấp phát memory, bọc bằng owner có `close()` và cleanup fallback.
8. Nếu operation bất đồng bộ, thiết kế lease/completion và không free trước khi consumer kết thúc.
9. Định nghĩa thread safety, offset/length, byte order và quyền đọc/ghi.
10. Đo copy bytes, native memory, throughput, latency và GC effects.
11. Kiểm thử exception, cancellation, double close, use-after-free và concurrent access.

## 18. Bài thực hành: so sánh array copy và direct buffer

Mục tiêu là hiểu khác biệt API và lifetime, không phải tạo benchmark tổng quát cho mọi JVM.

### 18.1. Thử array elements

Tạo native method `xorInPlace(byte[] data, byte key)` như ví dụ ở phần 2. Gọi nhiều lần với các payload kích thước khác nhau. Đảm bảo release mode `0` sau khi sửa dữ liệu.

### 18.2. Thử region copy

Viết method xử lý một đoạn `byte[]` bằng `GetByteArrayRegion` và `SetByteArrayRegion`. So sánh với `GetByteArrayElements` trên payload nhỏ và lớn. Ghi lại bytes được copy và thời gian thực tế.

### 18.3. Thử Java-owned direct buffer

Tạo `ByteBuffer.allocateDirect(size)`, gọi native method dùng `GetDirectBufferAddress`, truyền offset/length rõ ràng. Không free pointer native và không giữ pointer sau khi JNI method return.

### 18.4. Thử native-owned buffer

Dùng wrapper `NativeRegion` ở phần 10. Thử `try-with-resources`, close hai lần và truy cập sau close. Kỳ vọng close idempotent; access sau close ném `IllegalStateException` từ wrapper.

### 18.5. Quan sát

- Heap allocation và direct/native memory growth.
- Throughput và p95/p99 latency.
- Số bytes copy theo từng API.
- GC activity và native memory usage.
- Hành vi khi payload tăng từ KB lên MB.
- Hành vi khi số thread gọi JNI tăng.

Không kết luận direct buffer luôn nhanh hơn chỉ từ một lần chạy. Kiểm soát JIT warm-up, payload, concurrency, CPU, allocator và I/O path.

## 19. Checklist review API JNI có buffer

- API có nói rõ buffer Java-owned hay native-owned không?
- Nếu dùng `GetByteArrayElements`, mọi đường thoát có release đúng pointer không?
- Release mode có phù hợp với việc native code sửa dữ liệu không?
- Code có tránh phụ thuộc vào `isCopy` để correctness không?
- Critical region có cực ngắn và không block không?
- Region API có kiểm tra offset/length và exception không?
- Direct buffer có được xác thực là direct/supported không?
- Native code có kiểm tra capacity và offset/length chống overflow không?
- Code có nhớ `position`/`limit` không được JNI tự áp dụng không?
- Pointer có bị giữ sau JNI return không? Nếu có, lifetime protocol ở đâu?
- `NewDirectByteBuffer` có bị hiểu nhầm là chuyển ownership không?
- Có một owner duy nhất chịu trách nhiệm free không?
- `close()` có idempotent và đồng bộ với active operations không?
- Async native work có completion/cancellation và lease không?
- Buffer pool có capacity hữu hạn và chỉ reuse sau khi lease kết thúc không?
- Có test cho allocation failure, exception, timeout, double close và use-after-free không?

## 20. Tự kiểm tra

**Tình huống 1:** `GetByteArrayElements()` có luôn trả pointer trực tiếp tới Java heap không?

**Gợi ý:** Không. JVM có thể pin array hoặc trả một native copy. Code phải release đúng cách và không phụ thuộc vào lựa chọn đó.

**Tình huống 2:** Native code chỉ đọc array. Vì sao có thể release với `JNI_ABORT`?

**Gợi ý:** Nếu JVM copy, abort bỏ thay đổi trên copy và giải phóng nó. Nếu JVM pin, mọi ghi trực tiếp đã xảy ra thì không thể rollback; do đó chỉ dùng khi không cần commit.

**Tình huống 3:** `JNI_COMMIT` có kết thúc hoàn toàn vùng acquire không?

**Gợi ý:** Không nhất thiết. Với bản copy, commit copy back nhưng giữ copy; cần một release cuối cùng.

**Tình huống 4:** JNI lấy pointer từ `ByteBuffer.allocateDirect()`. Có được gọi `free(pointer)` không?

**Gợi ý:** Không. Java/JVM sở hữu backing memory của buffer đó.

**Tình huống 5:** Native code dùng `NewDirectByteBuffer()` trên vùng `malloc`. Java GC có tự gọi `free()` không?

**Gợi ý:** Không. NewDirectByteBuffer tạo view; native owner vẫn chịu trách nhiệm release allocation.

**Tình huống 6:** Java gọi native async method, native worker giữ pointer sau khi method return. Local reference có giữ buffer sống không?

**Gợi ý:** Không. Local reference hết scope khi JNI call return; cần global reference/lease và ownership protocol giữ backing memory sống đến completion.

**Tình huống 7:** `ByteBuffer.position()` là 128. `GetDirectBufferAddress()` có tự cộng 128 byte không?

**Gợi ý:** Không. Truyền offset/length rõ ràng hoặc dùng slice làm view có base phù hợp.

**Tình huống 8:** Wrapper `close()` free native memory trong khi một native operation khác vẫn dùng pointer. Lỗi gì có thể xảy ra?

**Gợi ý:** Use-after-free. Close phải ngăn lease mới và chờ mọi active operation hoàn tất trước khi release.

## Kết luận

Truyền buffer qua JNI là bài toán về copy semantics, lifetime và ownership. `Get/ReleaseByteArrayElements` cho phép JVM pin hoặc copy primitive arrays và bắt buộc release đúng mode; region APIs copy một vùng dữ liệu rõ ràng; critical APIs chỉ phù hợp với đoạn rất ngắn, không block; direct buffers cho phép native code truy cập backing memory nhưng cần giữ Java owner sống; `NewDirectByteBuffer` chỉ tạo view trên native allocation và không tự chuyển quyền sở hữu. Thiết kế an toàn cần một owner duy nhất, explicit close/release, lease cho công việc bất đồng bộ, kiểm tra offset/length, synchronization cho shared buffers và test use-after-free/double-free. Chỉ chọn zero-copy khi đo đạc cho thấy lợi ích đáng kể so với độ phức tạp lifecycle và chi phí native memory.
