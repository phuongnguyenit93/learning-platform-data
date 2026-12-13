# Lưu trữ ngoài heap không tự loại bỏ mọi chi phí sao chép

Một dịch vụ xử lý hàng triệu bản ghi cảm biến, một engine game lưu component trong các vùng nhớ liên tiếp, hoặc một hệ thống mạng gửi dữ liệu theo lô có thể gặp vấn đề **nhiều object Java, chi phí GC, chuyển đổi định dạng và băng thông bộ nhớ**. Một lựa chọn thường được nhắc đến là **lưu trữ ngoài heap** (*off-heap storage*): dùng `ByteBuffer.allocateDirect`, vùng nhớ native hoặc memory-mapped file thay vì giữ mọi byte trong các object/array thông thường của Java heap.

Nhưng có một ngộ nhận nguy hiểm: **“Đã dùng off-heap thì dữ liệu đi thẳng đến thiết bị, không cần copy nữa.”** Trên thực tế, một pipeline có thể phải mã hóa object thành bytes, copy từ array Java vào direct buffer, thực hiện các bản sao trong kernel, giải mã ở phía nhận, hoặc tạo object mới cho API tiêu thụ. Ngay cả `ByteBuffer` direct cũng có thể bị copy khi nối buffer, gom lô, nén, mã hóa, đổi endian hoặc snapshot.

**Vị trí lưu dữ liệu không đồng nghĩa với số lần sao chép.** Muốn biết hiệu quả thực tế, phải vẽ đường đi của byte và xác định các ranh giới sở hữu, biểu diễn, API và thiết bị. Khi đó mới quyết định nên dùng heap array, direct buffer, view dùng chung, memory mapping, SoA hay cách tối ưu khác.

Bài thuộc chương **Quản lý bộ nhớ** của module **DATA_ORIENTED_PROGRAMMING**. Theo định hướng Data Oriented Programming (DOP), chúng ta sẽ mô tả hợp đồng dữ liệu rõ ràng, giảm trạng thái mutable chia sẻ, tách xử lý khỏi biểu diễn, rồi cân nhắc memory layout, locality, ECS, batch và SIMD bằng số đo chứ không bằng khẩu hiệu “zero-copy”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Java heap**, **direct/off-heap memory**, **memory-mapped file** và **vùng nhớ mà hệ điều hành hoặc thiết bị quản lý**.
2. Giải thích vì sao direct buffer có thể giảm một số bản sao nhưng không tự bảo đảm **zero-copy end-to-end**.
3. Phân loại chi phí **serialize/encode, copy, chuyển đổi layout, kiểm tra dữ liệu, kernel/user boundary, DMA và decode/materialize**.
4. Nêu khác biệt giữa `slice()`/`duplicate()` tạo **view dùng chung** và `put(...)`/`get(byte[])` thực sự **chuyển byte**.
5. Thiết kế định dạng nhị phân có **endianness, length, stride, bounds và version** rõ ràng.
6. Viết ví dụ Java 17 dùng `ByteBuffer.allocateDirect`, đọc/ghi theo offset, tạo view và kiểm chứng các điểm copy.
7. Hiểu vòng đời và quyền sở hữu direct buffer, giới hạn native memory, vấn đề GC/cleaner và dữ liệu chia sẻ giữa thread.
8. Phân biệt heap allocation/GC pressure với allocation/copy/pressure ở native memory.
9. Chọn kích thước batch, compute tile, SoA hoặc ECS theo workload và điều kiện an toàn.
10. Thiết kế benchmark đo **toàn pipeline**, bao gồm bytes copied, allocation, peak memory, throughput, P95/P99 và chi phí encode/decode.

## 2. Bắt đầu từ đường đi của dữ liệu

Giả sử một ứng dụng nhận dữ liệu dưới dạng Java records, gửi sang service khác, rồi ghi xuống tệp:

```text
Java records (heap)
       |
       |  encode / serialize
       v
byte[] hoặc heap ByteBuffer
       |
       |  copy nếu tạo direct buffer riêng
       v
Direct ByteBuffer (off-heap payload)
       |
       |  write qua API I/O
       v
OS / kernel / socket buffers
       |
       |  thiết bị và giao thức truyền
       v
Đầu nhận
       |
       |  parse / decode / materialize
       v
Java objects / arrays (heap)
```

**Không phải mọi pipeline đều có đầy đủ mọi mũi tên trên.** Một số API có thể ghi từ heap buffer hoặc từ direct buffer bằng đường đi tối ưu khác nhau. Một số I/O path dùng memory mapping hay cơ chế kiểu `sendfile`. Nhưng bản thân từ khóa **off-heap** không chứng minh mũi tên nào đã bị xóa.

### 2.1. Ba câu hỏi khác nhau

- **Dữ liệu nằm ở đâu?** Heap, native allocation, mapped pages hay thiết bị?
- **Dữ liệu có biểu diễn gì?** Object graph, primitive arrays, interleaved structs, SoA columns hay wire-format bytes?
- **Dữ liệu đi từ producer đến consumer bằng cách nào?** Copy, move, encode, borrow/view, DMA, kernel mediation hay tạo object mới?

Một lựa chọn tốt có thể thay đổi cả ba, nhưng chúng vẫn là **ba chiều thiết kế độc lập**.

### 2.2. Định nghĩa ranh giới trước khi tối ưu

Ví dụ producer tạo `List<Event>`, consumer lại cần `Map<ID,Event>`. Dù payload ở native memory, caller vẫn có thể phải dựng `Event` objects và map để dùng API hiện tại.

Nếu mục tiêu là giảm object trong hot loop, đôi khi chỉ cần đổi **API xử lý** sang một vòng đọc theo cột, không nhất thiết chuyển toàn bộ dữ liệu ra ngoài heap.

## 3. Java heap và off-heap là gì?

### 3.1. Java heap

Với Java 17:

```java
byte[] bytes = new byte[4096];
ByteBuffer heapBuffer = ByteBuffer.allocate(4096);
```

`byte[]` và payload của `ByteBuffer.allocate` được quản lý trong Java heap. Garbage collector theo dõi vòng đời những object liên quan.

Ưu điểm:

- Hệ sinh thái API và GC quen thuộc.
- Bounds checking/kiểm tra kiểu do JVM cung cấp.
- Dễ kết hợp với object/record và mã Java thông thường.
- Không cần tự tạo giao thức cấp phát/thu hồi native memory cho từng array.

Đánh đổi:

- Nhiều object và array có thể tạo áp lực GC.
- Layout của object graph khác layout các mảng primitive.
- Một số API native/I/O có thể cần chuẩn bị hoặc copy dữ liệu trước khi làm việc với device, tùy implementation.

### 3.2. Direct ByteBuffer

```java
ByteBuffer direct = ByteBuffer.allocateDirect(4096);
System.out.println(direct.isDirect()); // true
```

Một direct buffer cho phép Java truy cập **vùng dữ liệu bên ngoài Java heap thông thường**, thông qua object `ByteBuffer` nằm trong thế giới Java. Payload native không được GC quét giống các object thông thường.

Tuy nhiên:

- **Object `ByteBuffer` wrapper vẫn tồn tại** và có thể được GC quản lý.
- Native allocation có **chi phí cấp phát/thu hồi và giới hạn riêng**.
- Việc thu hồi của direct buffer được cấp qua API thông thường gắn với vòng đời/reachability, không phải lời hứa “giải phóng ngay khi ra khỏi scope”.
- Các API truy cập buffer vẫn cần kiểm tra position, limit, bounds, byte order và ownership.
- **Direct buffer không mặc nhiên tạo đường I/O zero-copy**.

### 3.3. Memory-mapped file

Một tệp có thể được ánh xạ vào không gian địa chỉ của process thông qua cơ chế memory mapping. Trong Java, một hình thức quen thuộc là `FileChannel.map(...)` trả về `MappedByteBuffer`.

```text
File on storage
      |
      v
OS page cache / mapped virtual pages
      |
      v
Process virtual address space
      |
      v
MappedByteBuffer view
```

Memory mapping có thể tránh một số bước copy giữa user buffer và file I/O truyền thống. Nhưng hệ điều hành vẫn cần **đưa dữ liệu từ thiết bị vào bộ nhớ**, quản lý page fault, flush các trang bị sửa và đồng bộ trạng thái. Không có nghĩa “mọi byte không bao giờ được copy”.

### 3.4. Native memory qua FFM/JNI

JNI hoặc Foreign Function & Memory API (FFM) có thể cho phép tương tác với vùng nhớ và thư viện native theo hợp đồng riêng.

**Lưu ý phiên bản:** FFM API ổn định xuất hiện trong **JDK 22**; với **Java 17**, những API foreign-memory liên quan còn ở giai đoạn incubator và không có cùng contract/lời gọi như API ổn định. Vì vậy ví dụ chạy độc lập của bài này dùng **Java 17 `ByteBuffer`**, không giả định mọi dự án Java 17 có FFM ổn định.

Dùng native memory cấp thấp mở rộng khả năng tối ưu, nhưng cũng mở rộng trách nhiệm an toàn, vòng đời và kiểm chứng.

## 4. Off-heap không phải cùng nghĩa với “zero-copy”

Có ba mức tuyên bố:

**“Không copy tại bước A.”** Ví dụ tạo `slice()` của cùng một direct buffer mà không copy payload.

**“Giảm copy so với baseline trên đường I/O B.”** Ví dụ một API/channel cụ thể có thể tránh copy từ heap sang vùng native tạm khi được đưa direct buffer phù hợp.

**“Zero-copy end-to-end.”** Một khẳng định rất mạnh: không có bản copy dữ liệu payload ở toàn bộ chuỗi từ producer đến consumer theo một mô hình đã định nghĩa.

Trong thực tế, thuật ngữ **zero-copy** thường được dùng theo phạm vi cụ thể: *không copy payload qua user-space buffer ở một bước*, chứ không bảo đảm không có thao tác di chuyển dữ liệu ở kernel, cache, thiết bị hoặc memory controller.

### 4.1. Copy nào có thể còn tồn tại?

| Hoạt động | Đã dùng direct buffer thì sao? |
| --- | --- |
| Biến Java object thành bytes | Vẫn cần encode hoặc chuyển cách biểu diễn |
| `byte[]` → direct buffer | Cần chuyển/copy dữ liệu nếu cả hai biểu diễn đều được giữ |
| Direct buffer → `byte[]` | Cần copy nếu consumer yêu cầu array riêng |
| Direct buffer → direct buffer khác | Thường vẫn có thao tác sao chép payload |
| Tạo `slice()`/`duplicate()` | **Không copy payload**; tạo view cùng backing memory |
| `asReadOnlyBuffer()` | Không copy payload; chỉ thay quyền truy cập của view |
| Gửi qua socket | Phụ thuộc API, JVM, OS, driver và giao thức |
| Ghi file | Phụ thuộc buffered I/O, mapping và đường I/O được dùng |
| Nén/mã hóa | Phải tính toán và thường tạo representation đầu ra khác |
| Deserialize thành Java objects | Có chi phí parse và materialization |
| Truy cập qua SIMD | SIMD tăng khả năng tính toán song song; không tự bỏ copy |

Không thể suy “không copy” từ việc chỉ thấy `isDirect()==true`.

### 4.2. Vẽ đường đi của byte trên **đúng runtime**

Một bản phân tích tốt có dạng:

```text
Source of truth:
  Java object graph

Boundary A:
  Encode object fields -> direct buffer

Boundary B:
  Direct buffer -> I/O API

Boundary C:
  Kernel -> remote endpoint

Boundary D:
  Parse bytes -> destination representation

Target:
  SoA columns used by hot consumer
```

Với mỗi boundary, hỏi:

1. Cần chuyển đổi định dạng không?
2. Có bắt buộc tạo một bản dữ liệu độc lập về lifetime không?
3. API có nhận **view/borrowed buffer** thay vì owned copy không?
4. Thread nào được ghi và đọc?
5. Có thể gộp hai phép chuyển đổi thành một không?
6. Mỗi byte đi qua RAM/cache bao nhiêu lần?
7. Có số liệu đo được hay mới là giả định?

## 5. Sao chép byte khác mã hóa dữ liệu

**Copy thuần** thường có cùng biểu diễn nguồn và đích:

```java
byte[] destination = source.clone();
```

Đích có bytes giống nguồn, nhưng ở vùng lưu trữ khác.

**Encoding/serialization** chuyển từ một biểu diễn logic sang representation khác:

```text
Event(id=101, x=1.5, y=-2.25)
      |
      v
00...65 00... bytes theo protocol đã định
```

Encoding cần xác định:

- Trường và thứ tự trường.
- Chiều dài của header và record.
- Endianness.
- Định dạng số nguyên/số thực.
- Chính sách null/optional.
- Version/schema.
- Checksums/compression nếu có.
- Hợp đồng tương thích giữa producer và consumer.

Ngay cả khi encode **trực tiếp vào off-heap** và không tạo `byte[]` trung gian, CPU vẫn phải **đọc giá trị nguồn và ghi bytes vào buffer đích**. Đây là công việc di chuyển/biến đổi dữ liệu có chi phí thực.

### 5.1. Hai chiến lược khác nhau

**Hai bước:**

```text
List<Event>
   -> serialize vào byte[]
   -> copy vào direct ByteBuffer
```

**Một bước:**

```text
List<Event>
   -> serialize trực tiếp vào direct ByteBuffer
```

Chiến lược một bước có thể loại bỏ **bản trung gian**. Nó không loại bỏ chi phí đọc Event, mã hóa trường và ghi bytes.

**Một bước có thể là tối ưu đáng giá hơn việc chỉ thay vị trí buffer ở bước cuối.**

## 6. `ByteBuffer`: position, limit, capacity và byte order

Một buffer chứa ba trạng thái định vị:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `capacity` | Sức chứa cố định của buffer |
| `limit` | Ranh giới đọc/ghi hợp lệ hiện hành |
| `position` | Vị trí của lần đọc/ghi tương đối tiếp theo |

Ví dụ:

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(16);

buffer.putInt(42);
buffer.putLong(7L);
buffer.flip(); // position=0, limit=12

int a = buffer.getInt();
long b = buffer.getLong();
```

`flip()` chuyển từ pha ghi sang pha đọc bằng cách đặt `limit` theo position cũ rồi đưa position về 0. Nếu quên `flip()`, consumer có thể đọc sai vùng, hoặc nghĩ rằng buffer không còn dữ liệu.

### 6.1. `clear()` không xóa bytes

```java
buffer.clear();
```

`clear()` **chỉ đặt lại position/limit/mark để ghi tiếp**. Nó không làm mọi byte thành 0. Nếu buffer chứa dữ liệu nhạy cảm và được tái sử dụng, phải có chính sách ghi đè/xóa nội dung phù hợp, không dựa vào tên method `clear`.

### 6.2. `slice()` và `duplicate()` có position riêng

Hai view có thể dùng cùng backing memory, nhưng sở hữu **position, limit, mark riêng**. Điều này giúp nhiều consumer theo dõi cursor độc lập, nhưng **không làm payload bất biến** và **không bảo đảm thread safety** khi ít nhất một phía còn ghi.

### 6.3. Byte order là một phần của hợp đồng

```java
buffer.order(ByteOrder.LITTLE_ENDIAN);
buffer.putLong(0x0102030405060708L);
```

Nếu consumer dùng order khác, nó sẽ diễn giải cùng bytes thành giá trị khác. Không nên dựa vào **native byte order** của CPU để định nghĩa wire format dùng giữa những hệ thống khác nhau.

**Chọn endian theo protocol, ghi rõ và kiểm thử.** Một `ByteBuffer` view mới nên được thiết lập byte order tường minh nếu chương trình đọc/ghi các kiểu nhiều byte.

## 7. Java 17 hoàn chỉnh: copy thật và view không copy

Ví dụ gồm một định dạng binary đơn giản:

```text
Header:
  count      int32 (4 bytes)

Mỗi record:
  id         int64 (8 bytes)
  x          float64 (8 bytes)
  y          float64 (8 bytes)

Record size: 24 bytes
Byte order: LITTLE_ENDIAN
Total: 4 + count * 24 bytes
```

Ứng dụng:

- **Encode thẳng** từ danh sách `Sample` sang direct buffer.
- Đọc trực tiếp các số từ buffer mà **không dựng `Sample` object** trong hot scan.
- Decode khi consumer thật sự cần `List<Sample>`; lúc đó có **materialization**.
- Tạo view bản ghi đầu tiên bằng `duplicate()+slice()`: **không copy payload**.
- Chứng minh view ghi vào backing memory chung bằng cách đọc lại giá trị từ buffer gốc.
- Dùng `get(byte[])` để **copy direct → heap**.
- Dùng `put(byte[])` để **copy heap → direct**.
- Dùng `put(ByteBuffer)` để **copy nội dung sang một direct buffer mới**.

**Phạm vi:** ví dụ là chương trình đơn luồng, dùng các buffer còn sống trong suốt `main`. Nó không phải bộ quản lý pool, protocol mạng hoặc giao thức thread-safe. Những điều kiện đó được bàn ở các phần tiếp theo.

Lưu vào `OffHeapCopyDemo.java`; chạy bằng **Java 17 trở lên**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OffHeapCopyDemo {
    private OffHeapCopyDemo() {}

    private static final ByteOrder ORDER =
            ByteOrder.LITTLE_ENDIAN;

    private static final int RECORD_BYTES =
            Long.BYTES + 2 * Double.BYTES;

    public record Sample(long id, double x, double y) {
        public Sample {
            if (id <= 0
                    || !Double.isFinite(x)
                    || !Double.isFinite(y)) {
                throw new IllegalArgumentException(
                        "Sample không hợp lệ"
                );
            }
        }
    }

    // Encode trực tiếp vào một vùng off-heap.
    public static ByteBuffer encodeDirect(
            List<Sample> samples
    ) {
        Objects.requireNonNull(samples, "samples");

        int payloadBytes = Math.multiplyExact(
                samples.size(), RECORD_BYTES
        );
        int totalBytes = Math.addExact(
                Integer.BYTES, payloadBytes
        );

        ByteBuffer output =
                ByteBuffer.allocateDirect(totalBytes)
                        .order(ORDER);

        output.putInt(samples.size());

        for (Sample sample : samples) {
            Objects.requireNonNull(sample, "sample");

            output.putLong(sample.id());
            output.putDouble(sample.x());
            output.putDouble(sample.y());
        }

        output.flip();
        return output;
    }

    // Bất biến giao thức: buffer bắt đầu tại byte 0,
    // limit đánh dấu đúng số byte trong frame.
    private static int checkedCount(ByteBuffer reader) {
        if (reader.remaining() < Integer.BYTES) {
            throw new IllegalArgumentException(
                    "Thiếu header"
            );
        }

        int count = reader.getInt();

        if (count < 0
                || (long) count * RECORD_BYTES
                        != reader.remaining()) {
            throw new IllegalArgumentException(
                    "Length hoặc count không hợp lệ"
            );
        }

        return count;
    }

    private static ByteBuffer reader(
            ByteBuffer source
    ) {
        Objects.requireNonNull(source, "source");

        ByteBuffer view = source.asReadOnlyBuffer();
        view.order(ORDER);
        view.position(0);
        return view;
    }

    // Không tạo object Sample cho từng phần tử.
    public static double sumXDirect(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        int count = checkedCount(input);
        double sum = 0.0;

        for (int i = 0; i < count; i++) {
            input.getLong(); // Bỏ qua id.
            double x = input.getDouble();
            input.getDouble(); // Bỏ qua y.
            sum += x;
        }

        return sum;
    }

    // Chuyển từ bytes sang các Java record mới.
    public static List<Sample> decode(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        int count = checkedCount(input);
        List<Sample> result = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            result.add(
                    new Sample(
                            input.getLong(),
                            input.getDouble(),
                            input.getDouble()
                    )
            );
        }

        return List.copyOf(result);
    }

    // View của record đầu tiên: không copy payload.
    public static ByteBuffer firstRecordView(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        int count = checkedCount(input);

        if (count == 0) {
            throw new IllegalArgumentException(
                    "Không có record nào"
            );
        }

        input.position(Integer.BYTES);
        input.limit(Integer.BYTES + RECORD_BYTES);

        ByteBuffer view = input.slice();
        view.order(ORDER);

        // reader() là read-only, nên view cũng read-only.
        return view;
    }

    // Copy tất cả bytes từ direct buffer vào byte[].
    public static byte[] copyToHeap(ByteBuffer packet) {
        ByteBuffer input = reader(packet);

        byte[] result = new byte[input.remaining()];
        input.get(result); // Copy payload thực sự.
        return result;
    }

    // Copy byte[] heap vào direct buffer mới.
    public static ByteBuffer copyToDirect(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes");

        ByteBuffer output =
                ByteBuffer.allocateDirect(bytes.length)
                        .order(ORDER);

        output.put(bytes); // Copy payload thực sự.
        output.flip();
        return output;
    }

    // Copy từ direct buffer này sang buffer khác.
    public static ByteBuffer copyDirectToDirect(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        ByteBuffer output =
                ByteBuffer.allocateDirect(input.remaining())
                        .order(ORDER);

        output.put(input); // Copy bytes, không tạo view.
        output.flip();
        return output;
    }

    public static void main(String[] args) {
        List<Sample> originals = List.of(
                new Sample(101L, 1.5, -2.25),
                new Sample(202L, 3.0, 4.5)
        );

        ByteBuffer direct = encodeDirect(originals);

        int expectedLength = Integer.BYTES
                + 2 * RECORD_BYTES;

        if (!direct.isDirect()
                || direct.remaining() != expectedLength) {
            throw new AssertionError(
                    "Sai buffer hoặc frame size"
            );
        }

        // Scan off-heap, không dựng Sample mới.
        double totalX = sumXDirect(direct);
        if (totalX != 4.5) {
            throw new AssertionError("Sai tổng x");
        }

        // Ba đường copy payload.
        byte[] heapCopy = copyToHeap(direct);
        ByteBuffer directCopy = copyToDirect(heapCopy);
        ByteBuffer secondDirectCopy =
                copyDirectToDirect(direct);

        if (!decode(directCopy).equals(originals)
                || !decode(secondDirectCopy).equals(originals)) {
            throw new AssertionError(
                    "Copy thay đổi dữ liệu"
            );
        }

        // Chứng minh view không cần copy payload.
        // Tạo một view ghi được từ buffer gốc.
        ByteBuffer writable = direct.duplicate();
        writable.order(ORDER);
        writable.position(Integer.BYTES);
        writable.limit(Integer.BYTES + RECORD_BYTES);

        ByteBuffer first = writable.slice();
        first.order(ORDER);

        if (!first.isDirect()
                || first.getLong(0) != 101L) {
            throw new AssertionError("Sai view");
        }

        first.putDouble(Long.BYTES, 9.25);

        // Buffer gốc nhìn thấy thay đổi qua cùng memory.
        List<Sample> afterChange = decode(direct);

        if (afterChange.get(0).x() != 9.25
                || decode(directCopy).get(0).x() != 1.5
                || decode(secondDirectCopy).get(0).x() != 1.5) {
            throw new AssertionError(
                    "View và copy bị nhầm lẫn"
            );
        }

        // Read-only view không cho ghi bằng API view.
        ByteBuffer readOnly = firstRecordView(direct);
        if (!readOnly.isReadOnly()
                || readOnly.getDouble(Long.BYTES) != 9.25) {
            throw new AssertionError(
                    "Sai read-only view"
            );
        }

        System.out.println(
                "Direct packet bytes: " + direct.limit()
        ); // 52

        System.out.println(
                "Total x before edit: " + totalX
        ); // 4.5

        System.out.println(
                "View sees new x: "
                        + afterChange.get(0).x()
        ); // 9.25

        System.out.println(
                "Copied buffer keeps old x: "
                        + decode(directCopy).get(0).x()
        ); // 1.5
    }
}
```

Cách chạy:

```bash
javac OffHeapCopyDemo.java
java OffHeapCopyDemo
```

Đầu ra chính dự kiến:

```text
Direct packet bytes: 52
Total x before edit: 4.5
View sees new x: 9.25
Copied buffer keeps old x: 1.5
```

### 7.1. Giải thích từng điểm dữ liệu được di chuyển

| Phương thức | Cấp phát ở đâu? | Có copy payload? | Vì sao? |
| --- | --- | --- | --- |
| `encodeDirect` | Direct payload, Java wrapper | **Có ghi bytes từ dữ liệu nguồn** | Serialization trực tiếp |
| `sumXDirect` | View nhỏ ở heap | **Không tạo bản sao payload** | Đọc scalar từ vùng nguồn |
| `decode` | `Sample` và list ở heap | **Có materialization** | API đích cần Java objects |
| `firstRecordView` | Một view wrapper | **Không** | Cùng backing memory |
| `copyToHeap` | `byte[]` mới | **Có** | Yêu cầu snapshot bytes độc lập |
| `copyToDirect` | Direct payload mới | **Có** | Yêu cầu vùng bytes riêng |
| `copyDirectToDirect` | Direct payload mới | **Có** | Sao chép bytes giữa hai vùng |

Từ “copy” ở `encodeDirect` không nhất thiết là một `memcpy` thuần: CPU đang **mã hóa từng field thành biểu diễn nhị phân**. Điều cần đo là **công việc di chuyển/ghi dữ liệu** và các bản sao trung gian có thể tránh được.

### 7.2. Tại sao dùng `Math.multiplyExact`?

Một frame lớn tính byte count theo:

```text
totalBytes = 4 + count * 24
```

Nếu `count` quá lớn, phép nhân `int` thông thường có thể overflow tạo số âm hoặc nhỏ bất thường. `Math.multiplyExact` và `Math.addExact` giúp phát hiện trước khi cấp phát. Trong production cần thêm **giới hạn kích thước frame** theo hợp đồng, không chỉ dựa vào giới hạn `int`.

### 7.3. Vì sao đọc `checkedCount` cần validate?

Một packet có header giả:

```text
count = 1_000_000_000
payload thực tế = 24 bytes
```

Nếu tin count rồi lặp không kiểm tra, code có thể đọc vượt giới hạn hoặc dùng sai dữ liệu. Bản demo kiểm tra `count >= 0` và số byte còn lại **khớp chính xác** với `count * RECORD_BYTES`.

**Một `ByteBuffer` không tự xác thực protocol nghiệp vụ.** Bounds check của API chỉ bảo vệ phạm vi truy cập, không bảo vệ mọi invariant hoặc quyền truy cập logic.

### 7.4. View đọc-only không có nghĩa backing bytes bất biến

`firstRecordView` tạo view read-only, nên chính view ấy không thể gọi `put`. Nhưng **buffer gốc** vẫn có quyền ghi; một writer khác có thể thay backing memory và reader read-only sẽ thấy dữ liệu mới.

Muốn có **snapshot bất biến**, phải có quyền sở hữu/phân pha, hoặc tạo bản sao độc lập và ngăn sửa dữ liệu trong vòng đời snapshot. “Read-only view” là hạn chế quyền ghi của **một handle**, không phải đóng băng dữ liệu.

### 7.5. Vì sao copy giữ giá trị cũ?

`directCopy` và `secondDirectCopy` là **vùng bộ nhớ mới**; sau khi copy, việc ghi qua view của buffer gốc không làm thay đổi hai vùng đích.

Đây là ví dụ cho một tình huống **copy có chủ đích và có ích**: consumer cần snapshot ổn định, không muốn bị producer sửa dữ liệu khi đang dùng.

## 8. View, borrow và copy: chọn theo vòng đời

Có ba chiến lược phổ biến.

**View/borrow:**

```text
Owner giữ backing buffer
Consumer chỉ mượn slice
Không copy payload
```

Thích hợp khi consumer được bảo đảm chỉ đọc trong thời gian owner còn sống, không có writer cùng lúc và không cần giữ dữ liệu lâu hơn nguồn.

**Copy-on-boundary:**

```text
Owner có mutable buffer
Consumer cần snapshot riêng
-> copy bytes vào vùng của consumer
```

Thích hợp khi vòng đời độc lập, yêu cầu retry, publish bất biến hoặc nhiều thành phần không thể đồng bộ ownership an toàn.

**Ownership transfer:**

```text
Producer hoàn thành ghi
        |
        v
Chuyển độc quyền buffer cho consumer
        |
        v
Consumer hoàn thành
        |
        v
Release/recycle
```

Có thể tránh copy nhưng phải có giao thức rõ: sau khi chuyển, producer **không được sửa** buffer cho đến khi được trả lại theo hợp đồng.

### 8.1. Lỗi reuse quá sớm

```text
Producer ghi frame A vào buffer
Producer gửi view tới async consumer
Producer clear() rồi ghi frame B
Consumer đọc view -> thấy A/B bị trộn
```

Đây là lỗi vòng đời buffer, **không phải lỗi do tính toán số thực**. Direct memory không giúp tránh dữ liệu bị sửa dở.

### 8.2. Slice nhỏ có thể giữ cả vùng lớn sống lâu

Một `slice` chỉ dài 100 byte nhưng dùng chung backing memory với direct allocation 100 MiB. Nếu consumer giữ slice lâu dài, vùng nguồn có thể chưa được thu hồi dù 99,999% bytes không được dùng nữa.

Đây là một đánh đổi quan trọng của “không copy”: tiết kiệm 100 byte copy có thể đổi lấy **retained native memory rất lớn**. Trong trường hợp ấy, copy 100 byte sang vùng nhỏ độc lập có thể **giảm peak memory** đáng kể.

## 9. I/O: direct buffer giúp ở ranh giới nào?

Nhiều API Java I/O như `FileChannel` hoặc `SocketChannel` có thể làm việc với `ByteBuffer`, gồm heap và direct buffer. Direct buffer có thể phù hợp với một số native I/O path và giảm nhu cầu staging buffer trong những điều kiện nhất định.

Nhưng cần phân biệt **ba việc**:

1. Chuẩn bị dữ liệu thành một frame có bytes hợp lệ.
2. Gửi bytes từ application tới OS/API.
3. Di chuyển dữ liệu từ OS tới thiết bị hoặc phía nhận.

Direct buffer chủ yếu thay đổi **vị trí vùng dữ liệu** dùng cho bước 2. Nó không tự loại bỏ bước 1, cũng không chứng minh mọi chuyển động dữ liệu ở bước 3 biến mất.

### 9.1. `write` có thể ghi ít hơn số byte còn lại

Một channel có thể chỉ xử lý **một phần** buffer:

```java
int bytesWritten = channel.write(buffer);
```

Vì vậy phải theo dõi `buffer.hasRemaining()` cho đến khi hoàn tất hoặc theo hợp đồng bất đồng bộ.

Với **channel blocking phù hợp**, pseudocode:

```java
while (buffer.hasRemaining()) {
    int written = channel.write(buffer);

    if (written < 0) {
        throw new IOException("Channel đã đóng");
    }

    if (written == 0) {
        // Không busy-spin không giới hạn.
        // Điều tra trạng thái channel hoặc đợi readiness.
        break;
    }
}
```

Các tên `channel`, `buffer` và import `IOException` là ngữ cảnh minh họa, **không phải một chương trình `main` độc lập**.

Với **nonblocking SocketChannel**, `write` có thể trả 0 thường xuyên. Cần đăng ký sự kiện ghi được hoặc lịch tiếp tục phù hợp; không xoay vòng CPU liên tục. Nếu chỉ ghi một phần, **phải giữ cursor còn lại và ownership của buffer**, không thể tự gửi lại toàn frame từ offset 0 mà không xem xét duplication/contract.

### 9.2. Bằng chứng nằm ở I/O path cụ thể

Không nên nói:

> “`allocateDirect` bảo đảm socket không copy.”

Cách phát biểu hợp lý hơn:

> “Với runtime/API/OS đang triển khai, direct buffer **có thể** giảm một số staging copies so với heap buffer. Phải đo số byte copy và throughput ở đường I/O cụ thể.”

Một kết quả benchmark từ `FileChannel` không tự áp dụng cho socket, TLS, HTTP client hoặc native library khác.

## 10. TLS, nén và chuyển đổi giao thức vẫn có chi phí

Một pipeline gửi dữ liệu mã hóa có thể trông như:

```text
Java business records
       |
       v
Encode protocol frame
       |
       v
Compress (nếu có)
       |
       v
Encrypt / TLS
       |
       v
Socket I/O
```

Nén và mã hóa thường cần đọc nguồn, chạy thuật toán, tạo hoặc điền **buffer đầu ra**. Có thể có in-place implementation với điều kiện chặt, nhưng không phải mọi phương pháp đều hỗ trợ.

Nếu thay `byte[]` bằng direct buffer ở cuối pipeline, các bước:

- Dựng JSON/Protobuf/format khác.
- Chuyển văn bản thành UTF-8.
- Tính checksum.
- Nén.
- Mã hóa.
- Ghép header và payload.
- Parse/validate ở phía nhận.

vẫn có chi phí CPU/memory riêng.

### 10.1. “Không copy” không có nghĩa “không phải đọc/ghi bộ nhớ”

Ngay cả một phép mã hóa in-place hoặc transform theo view cũng phải đọc bytes, thực hiện phép toán và ghi kết quả. Nó có thể tránh **một bản sao độc lập**, nhưng **memory traffic** vẫn tồn tại.

Với workload bị giới hạn bởi bandwidth, điều quan trọng là tổng bytes chuyển qua memory hierarchy, không chỉ số lần gọi `System.arraycopy`.

### 10.2. Đường TLS có thể che lợi ích direct I/O

Một socket direct buffer có thể thuận lợi ở I/O thô nhưng lớp TLS vẫn phải mã hóa record vào buffer thích hợp. Nếu bottleneck là mã hóa hoặc handshake, chuyển một buffer heap sang direct mà không sửa cấu trúc pipeline có thể ít tác dụng.

**Benchmark ở tầng thấp nhất chưa chắc phản ánh tốc độ của API cuối.**

## 11. Memory mapping không phải “RAM miễn phí”

`FileChannel.map(...)` ánh xạ vùng tệp vào không gian địa chỉ tiến trình. Lợi ích có thể gồm truy cập ngẫu nhiên thuận tiện và giảm nhu cầu gọi `read` rồi copy vào một array riêng.

Nhưng các chi phí vẫn có:

- **Page faults:** lần truy cập đầu cần ánh xạ/truy xuất trang.
- **Page cache:** dữ liệu phải đi qua hệ thống bộ nhớ và có thể cạnh tranh cache.
- **Dirty pages:** ghi lên mapped region có thể cần flush xuống thiết bị.
- **I/O latency:** truy cập trang chưa resident có thể chặn.
- **Quản lý vòng đời:** mapping và channel không đồng nghĩa với mọi page được giải phóng tức thời.
- **Thay đổi kích thước tệp:** mapping trên vùng không còn hợp lệ cần được thiết kế cẩn thận.
- **Tính nhất quán:** nhiều process cùng ánh xạ cần giao thức đồng bộ nếu có ghi.

### 11.1. Không coi page cache là một “bản copy” giống application buffer

Hệ điều hành có thể giữ dữ liệu file trong page cache để phục vụ mmap và file I/O. Đây là cơ chế khác với việc ứng dụng `clone()` một `byte[]`.

Khi đánh giá zero-copy, cần nói rõ **đếm copy ở cấp nào**: user buffers, kernel buffers, device transfers hay bytes đi qua memory bus. Một đường chỉ tránh user-space copy vẫn có thể tạo disk I/O hoặc DMA.

### 11.2. `transferTo` / `sendfile` cũng có giới hạn

Các API như `FileChannel.transferTo(...)` có thể tận dụng đường I/O được hệ điều hành tối ưu, trong một số trường hợp tránh copy dữ liệu file vào buffer Java trung gian.

Tuy nhiên:

- Hỗ trợ tùy OS, file system, driver và kiểu channel.
- Kết quả mỗi lần gọi có thể chỉ chuyển **một phần** dữ liệu.
- Đường TLS/encryption hoặc transform có thể làm phương án khác hiệu quả hơn.
- Kernel hoặc thiết bị vẫn thực hiện di chuyển dữ liệu cần thiết.
- Không thay thế kiểm tra kết quả, offset, length và vòng đời resource.

Do đó “zero-copy sendfile” thường là **tên một kiểu đường đi I/O**, không phải khẳng định không còn bất kỳ thao tác copy nào.

## 12. Native memory vẫn có giới hạn và cần quản lý

Direct buffer tránh việc đặt toàn bộ payload dưới dạng Java heap array, nhưng native memory không vô hạn.

Một ứng dụng có thể gặp:

```text
Java heap gần như ổn định
Direct/native memory tăng liên tục
RSS tăng
Cuối cùng không cấp phát thêm được direct buffer
```

Việc cấu hình `-Xmx` cho heap **không đại diện cho toàn bộ bộ nhớ của process**. Ngoài heap còn có:

- Direct/native buffer payload.
- Metaspace và metadata JVM.
- Thread stacks.
- JIT code cache.
- JNI/native allocations.
- OS page mappings.
- Native libraries và các cấu trúc runtime khác.

### 12.1. Giới hạn direct memory

Trên HotSpot, tùy phiên bản/cấu hình có thể dùng tham số liên quan `-XX:MaxDirectMemorySize` để giới hạn một phần dung lượng direct buffer được JVM quản lý.

**Không được suy** từ giới hạn này rằng toàn bộ RSS của process đã được kiểm soát: JNI/native libraries, thread stacks, mappings và các phần native memory khác có thể thuộc các cơ chế accounting riêng.

Khi bị thiếu native memory, ứng dụng có thể gặp `OutOfMemoryError` liên quan đến direct buffer hoặc lỗi từ OS/native code. Cần theo dõi **RSS/native allocation**, không chỉ heap usage.

### 12.2. Vòng đời direct buffer không như `try-with-resources` của file

`ByteBuffer.allocateDirect` trả một `ByteBuffer`, không trả một tài nguyên `AutoCloseable` mà bạn luôn có thể `close()` để giải phóng ngay. Cơ chế giải phóng có liên hệ với reachability/cleaner trong runtime điển hình.

Không nên dùng `System.gc()` như chiến lược quản lý vòng đời direct memory. Nó không phải lời hứa giải phóng lập tức, còn có thể làm hiệu năng/latency xấu đi.

Nếu cần vòng đời native memory **xác định hơn**, một API quản lý vùng nhớ có scope/arena phù hợp ở JDK hiện đại, hoặc một thư viện chuyên biệt, có thể phù hợp hơn. Khi dùng chúng phải tôn trọng đúng phiên bản và điều kiện an toàn.

### 12.3. Retained view giữ tài nguyên sống

Một parent buffer không còn được tham chiếu trực tiếp nhưng một slice/view vẫn đang tồn tại thường khiến backing storage cần được giữ, nếu không view sẽ trở thành vùng nhớ không hợp lệ.

Nên xem vòng đời của **toàn bộ các view**, không chỉ biến `parent` ban đầu.

## 13. FFM API và ownership ở JDK hiện đại

Java có hướng tiếp cận quản lý vùng nhớ ngoài heap theo **Foreign Function & Memory API**, với những khái niệm như `MemorySegment` và `Arena` ở các JDK có API ổn định.

Ý tưởng kiến trúc:

```text
Arena / scope owner
       |
       +-- allocated memory segment
       |       |
       |       +-- slice / structured access
       |
       +-- lifetime rule
               |
               v
      close owner theo contract
```

Khác với direct buffer tạo bằng `allocateDirect`, việc dùng scope/arena có thể làm trách nhiệm vòng đời rõ ràng hơn. Nhưng nó **không tự làm serialization, native call hoặc sao chép biến mất**.

### 13.1. Điều cần xác minh trước khi dùng

- Dự án đang chạy **JDK nào**?
- API ở phiên bản ấy có ổn định/preview/incubator không?
- Memory segment có ranh giới thread-confinement hoặc shared access nào?
- Ai đóng arena và khi nào?
- View có còn được dùng sau lúc owner đã đóng không?
- Có kiểm tra bounds, alignment, endianness và quyền truy cập không?
- Có cần tương tác với JNI hoặc native library không?

Bài Java 17 này chủ ý **không đưa mã FFM mới vào ví dụ `javac`**, tránh trộn API của những JDK có hợp đồng khác nhau.

### 13.2. Vòng đời rõ không tự giải quyết concurrency

Ngay cả khi memory segment có scope hợp lệ, hai worker cùng ghi vào cùng byte hoặc struct vẫn có thể race. Cần ownership, synchronization hoặc partition như với mảng Java.

**Kiểm soát lifetime và kiểm soát đồng thời là hai bài toán khác nhau.**

## 14. Copy để bảo đảm bất biến có khi là cần thiết

Trong DOP, giảm trạng thái biến đổi không có nghĩa **cấm mọi bản copy**. Một bản copy có thể cung cấp tính chất nghiệp vụ rất quan trọng:

- Snapshot bất biến cho reader.
- Dữ liệu an toàn khi producer dùng lại buffer.
- Retry payload không bị sửa giữa các attempt.
- Cách ly tenant hoặc ranh giới tin cậy.
- Tránh chia sẻ dữ liệu nhạy cảm qua một view không kiểm soát.
- Chuyển định dạng chuẩn trước khi lưu lâu dài.

Ví dụ:

```text
Producer mutable buffer
       |
       | copy-on-publish
       v
Immutable snapshot buffer
       |
       +-- Reader A
       +-- Reader B
       +-- Audit/replay
```

Copy ở đây là **chi phí mua lấy quyền sở hữu độc lập**. Nó không phải một “lỗi tối ưu” chỉ vì có thêm memory traffic.

### 14.1. Read-only view không thay thế immutable snapshot

```java
ByteBuffer readOnly = direct.asReadOnlyBuffer();
```

`readOnly` không cho ghi qua chính handle đó, nhưng buffer gốc hoặc view khác có thể sửa backing memory. Nếu cần snapshot bất biến **bất kể writer khác làm gì**, phải:

- Ngăn writer sửa vùng nhớ trong suốt vòng đời reader.
- Chuyển giao ownership.
- Hoặc copy sang vùng độc lập có chính sách bảo vệ đúng.

Một read-only view còn **không đồng nghĩa với synchronized publication** giữa threads.

### 14.2. Copy một vùng nhỏ để giải phóng vùng lớn

Giả sử đang giữ một direct buffer 64 MiB, chỉ cần lưu lại header 96 byte để audit.

**Giữ slice:** tránh copy 96 byte nhưng có thể giữ cả allocation 64 MiB sống.

**Copy header riêng:** trả giá 96 byte copy nhưng cho phép vùng lớn được thu hồi khi không còn consumer khác.

Với memory budget hạn chế, **copy nhỏ có thể tốt hơn zero-copy view giữ tài nguyên quá lâu**.

## 15. Chi phí sao chép theo dung lượng và số lô

Một mô hình sơ bộ:

\[
T_{\text{copy}}(N)
\approx T_{\text{setup}}
+\frac{N}{B_{\text{effective}}}
\]

Trong đó:

- \(N\): số byte chuyển.
- \(T_{\text{setup}}\): chi phí cố định của lời gọi/copy setup.
- \(B_{\text{effective}}\): băng thông hiệu dụng, phụ thuộc CPU/cache/bộ nhớ và tải hệ thống.

Đây là **mô hình định hướng**, không phải công thức chính xác cho mọi copy. Dữ liệu nằm trong cache và dữ liệu lớn vượt cache có thể có đường cong rất khác; copy có thể bị giới hạn CPU, NUMA hoặc cạnh tranh từ nhiều worker.

### 15.1. Ví dụ ước lượng

Giả sử một đường copy có băng thông hiệu dụng **10 GiB/s** trong thí nghiệm giả định, bỏ qua setup:

```text
N = 100 MiB
T ~= 100 MiB / 10 GiB/s
T ~= 9,77 ms
```

Nếu cùng dữ liệu bị copy **ba lần** trên critical path, phần memory traffic có thể tăng đáng kể. Nhưng không thể lấy chính xác ba lần thời gian nếu các bước có overlap, caching hoặc đường copy khác nhau.

**Đừng xem số 10 GiB/s là thông số mặc định của máy người học.** Phải đo ở phần cứng thực tế.

### 15.2. Băng thông là tài nguyên chia sẻ

Nhiều worker cùng copy buffer lớn có thể cùng tranh chấp memory bandwidth. Tăng số thread không bảo đảm tổng throughput tăng tuyến tính.

Một hệ có CPU rảnh nhưng băng thông RAM bị bão hòa có thể hưởng lợi từ việc **giảm một lần copy**, trong khi một hệ nghẽn database hoặc mã hóa có thể không nhìn thấy khác biệt.

## 16. Peak memory: off-heap có thể làm tổng bộ nhớ tăng

Giả sử một lô có:

```text
Source Java objects      20 MiB
Serialized heap byte[]   12 MiB
Direct staging buffer    12 MiB
Compression output       10 MiB
```

Trong một thời điểm các vùng có thể cùng tồn tại. Khi đó **peak live data** của riêng các nhóm trên khoảng 54 MiB, chưa tính wrapper, metadata, GC overhead, thread stacks, các lô khác và hệ điều hành.

Nếu dùng encode trực tiếp vào direct buffer và không tạo heap `byte[]` trung gian, có thể tiết kiệm **một vùng trung gian khoảng 12 MiB** trong ví dụ này.

Nhưng nếu chuyển sang direct buffer mà **vẫn giữ heap array gốc**, peak memory có thể **tăng**, không giảm.

### 16.1. Số lô in-flight

Một mô hình:

\[
M_{\text{pipeline}}
\approx M_{\text{fixed}}
+I(M_{\text{input}}+M_{\text{staging}}+M_{\text{output}})
\]

với \(I\) là số lô in-flight. Nếu thêm số lô đồng thời mà mỗi lô giữ nhiều bản sao payload, peak memory có thể tăng theo \(I\).

Ví dụ:

```text
4 in-flight batches
Mỗi batch giữ:
  8 MiB heap input
  8 MiB direct staging
  8 MiB output

Chỉ ba vùng trên:
  4 * 24 MiB = 96 MiB
```

Các con số là giả định học tập. Với workload thực, phải đo live allocations và các giai đoạn overlap thay vì chỉ cộng capacity lý thuyết.

### 16.2. Giới hạn theo **byte**, không chỉ record count

Một batch 100 item, mỗi item 100 byte, rất khác một batch 100 item, mỗi item 10 MiB.

Cần:

- `maxItems`.
- `maxPayloadBytes`.
- `maxInFlightBytes`.
- Giới hạn một item quá lớn.
- Queue bounded theo byte.
- Backpressure khi consumer chậm.

Off-heap không làm một queue không giới hạn trở nên an toàn.

## 17. Batch transport khác compute tile

Một tối ưu pipeline có thể:

- Gửi **1.000 record mỗi I/O call** để giảm fixed overhead.
- Xử lý CPU theo **tile 128 record** để giữ working set vừa cache.
- Ghi dữ liệu số vào **SoA arrays** để các kernel chỉ quét cột cần thiết.

```text
Transport batch: 1.000 records
          |
          +--> tile 0..127 -> compute
          +--> tile 128..255 -> compute
          +--> ...
          |
          v
       I/O sink
```

Không cần một tham số `batchSize` cho tất cả các tầng. Direct buffer có thể phù hợp cho transport, còn primitive arrays trên heap hoặc native SoA hợp lý hơn cho compute, tùy target API và cấu trúc dữ liệu.

### 17.1. Ghép batch có thể phát sinh copy

Nếu producer tạo 100 buffer nhỏ, rồi backend chỉ nhận một buffer lớn liên tiếp, bước **coalescing** có thể cần copy các fragment vào một vùng mới.

Có thể cân nhắc:

- Gathering writes nếu API hỗ trợ nhiều buffer.
- Trực tiếp encode từng item vào một batch buffer có capacity định trước.
- Rope/segmented layout hoặc danh sách views.
- Hợp tác với API scatter/gather.
- Chấp nhận một copy nếu nó giảm rất nhiều syscall hoặc đơn giản hóa ownership.

Không thể kết luận gathering writes luôn tốt hơn một buffer lớn: giới hạn số vector, overhead kernel, số fragment và downstream có thể làm kết quả khác.

### 17.2. Copy ít hơn không đồng nghĩa latency thấp hơn

Gom nhiều fragment thành batch lớn giảm số call, nhưng item đầu phải chờ gom, và một batch lớn có thể gây **head-of-line blocking**.

Phải đo cả:

```text
end-to-end latency =
  queue wait
  + batch fill wait
  + encode/transform
  + I/O service
  + decode/consume
```

Các giai đoạn có thể overlap trong pipeline bất đồng bộ. Chỉ đo tốc độ `ByteBuffer.put()` không trả lời được SLA của người dùng.

## 18. SoA, AoS và dữ liệu ngoài heap

Một tập entity có thể biểu diễn theo **Array of Structures (AoS)**:

```text
Entity(id, x, y, vx, vy)
Entity(id, x, y, vx, vy)
...
```

hoặc **Structure of Arrays (SoA)**:

```text
ids[]  xs[]  ys[]  vxs[]  vys[]
```

SoA giúp các vòng quét chỉ dùng một vài cột, nhưng **không bắt buộc** phải lưu cột ngoài heap:

```java
double[] xs = new double[count];
double[] vxs = new double[count];
```

đã là các mảng primitive liên tiếp trong Java heap.

### 18.1. Off-heap AoS vẫn có thể đọc dư dữ liệu

Nếu direct buffer lưu:

```text
[id,x,y,vx,vy,descriptionOffset] * N
```

và hot loop chỉ cần `x` cùng `vx`, nó vẫn phải đi qua các record có nhiều trường. Dù dữ liệu off-heap, working set logic có thể kém hơn SoA.

### 18.2. On-heap SoA có thể đã đủ

Một `double[]` trên heap:

- Không có Java object riêng cho mỗi phần tử.
- Có truy cập theo index liên tiếp.
- JIT có cơ hội tối ưu vòng lặp.
- Không cần vòng đời native buffer riêng.
- Có thể phù hợp với workload CPU-bound hoặc hot scans.

Nếu không có I/O native cụ thể, chuyển nó sang direct buffer còn có thể **tăng overhead** do truy cập qua API `ByteBuffer`, kiểm tra offset hoặc các lớp view.

**Chọn layout trước, chọn vị trí lưu sau — và đo cả hai chiều.**

### 18.3. Ví dụ tính working set

Bốn cột `double` cho 500.000 entity:

```text
x, y, vx, vy:
500.000 * 4 * 8 = 16.000.000 bytes
```

Đây là phần **giá trị nguyên thủy**, chưa tính header mảng, index, metadata hoặc vùng buffer khác. Nếu dùng AoS object graph, phải đo thực tế kích thước và độ phân bố trước khi kết luận tiết kiệm bao nhiêu.

## 19. ECS và quyền sở hữu component buffer

Trong **Entity–Component–System (ECS)**, các component có thể được lưu trong chunk/archetype để xử lý theo lô. Off-heap có thể hấp dẫn khi cần tương tác với native engine hoặc thiết bị, nhưng không tự giải quyết:

- Đồng bộ **entity ID ↔ chunk/slot**.
- Thay đổi archetype khi thêm/xóa component.
- Lifetime của view vào chunk.
- Concurrent writers.
- Thứ tự system cập nhật dữ liệu.
- Kiểm soát buffer khi truyền sang network/GPU.

### 19.1. Cached slot có thể lỗi thời

Giả sử view của entity 101 đang trỏ vào offset số 240. Một system khác dùng swap-remove và ghi dữ liệu entity 202 vào offset đó. Reader tiếp tục đọc offset 240 sẽ thấy **nhầm entity**.

Không có lỗi copy nào ở đây; dữ liệu nằm đúng một vùng off-heap nhưng **hợp đồng ánh xạ đã thay đổi**.

Cần giữ stable logical ID, layout version, phase boundary hoặc handle có generation phù hợp. Không để caller giữ offset/slot qua một đợt layout mutation không có kiểm soát.

### 19.2. ECS với GPU

Một GPU buffer có thể yêu cầu:

```text
CPU representation
       |
       v
Staging/upload buffer
       |
       v
Device memory
       |
       v
Compute
```

Ngay cả khi CPU-side data là off-heap, việc **upload tới device memory** vẫn có thể tốn băng thông/chuyển dữ liệu. Một số nền tảng hỗ trợ shared/unified memory hoặc mapping đặc biệt, nhưng không nên từ đó suy ra mọi GPU path đều không copy.

Để tối ưu, có thể cần giảm số lần upload, giữ dữ liệu ở GPU qua nhiều kernel, hoặc thiết kế buffer để truy cập cùng kiểu; đây là bài toán ownership và locality, không chỉ nơi cấp phát `ByteBuffer`.

## 20. SIMD không xóa chi phí di chuyển dữ liệu

SIMD giúp thực hiện phép toán trên nhiều phần tử cùng kiểu nếu phần cứng/JIT/API hỗ trợ. Ví dụ:

```java
for (int i = 0; i < count; i++) {
    xs[i] += vxs[i] * dt;
}
```

Đây là phép tính **theo từng phần tử** trên mảng primitive có thể thuận lợi cho vectorization. Nhưng:

- SIMD không tự loại bỏ copy khi encode dữ liệu cho network.
- Copy từ heap array sang direct buffer vẫn di chuyển bytes.
- Chuyển từ AoS sang SoA có thể là một **repack/copy** ban đầu.
- Truy cập native buffer chưa chắc được JIT vector hóa giống heap array.
- Compute throughput cao hơn có thể khiến **memory bandwidth** trở thành bottleneck.

Nếu cùng dữ liệu được xử lý nhiều lượt, chi phí chuyển AoS → SoA một lần có thể được bù bởi lợi ích các lượt sau. Nếu chỉ xử lý một lần rồi gửi đi, chi phí repack có thể lớn hơn phần tiết kiệm.

### 20.1. Tính điểm hòa vốn

Một mô hình:

```text
CostConvertThenCompute =
    layoutConversionCost
  + K * optimizedScanCost

CostDirect =
    K * originalScanCost
```

Giả sử:

```text
Chuyển layout:      12 ms
Mỗi scan cũ:         4 ms
Mỗi scan mới:        2 ms
```

Cần:

```text
12 + 2K < 4K
=> K > 6
```

Tức ít nhất **7 lượt scan** để tổng chi phí thấp hơn, nếu chỉ xét những khoản trên. Trong thực tế còn GC, allocation, cache, cập nhật layout và độ trễ consumer khác.

## 21. Byte order, alignment và bounds

Off-heap đưa ra thêm trách nhiệm về **định dạng và truy cập**.

### 21.1. Byte order

Một trường 64-bit có thứ tự bytes khác nhau giữa little-endian và big-endian. Producer và consumer phải tuân thủ cùng contract.

**Không dùng `ByteOrder.nativeOrder()` làm protocol đa nền tảng** nếu protocol chưa chỉ định. Chọn endian tường minh và kiểm thử bằng những giá trị có byte pattern dễ nhận ra.

### 21.2. Alignment

Một số native library hoặc API thiết bị có yêu cầu về alignment. Layout interleaved với stride không phù hợp có thể làm truy cập chậm hoặc không hợp lệ theo API.

Java `ByteBuffer.getLong` cung cấp kiểm tra bounds theo API Java, nhưng khi chuyển sang native/JNI hoặc FFM, cần xét yêu cầu alignment cụ thể của vùng/kiểu truy cập.

### 21.3. Index và offset overflow

Khi tính:

```text
offset = headerBytes + index * strideBytes
```

không nên để phép nhân/trừ `int` overflow âm rồi dùng như offset.

Một sketch:

```java
static int checkedOffset(
        int index,
        int count,
        int headerBytes,
        int strideBytes
) {
    if (index < 0 || index >= count
            || headerBytes < 0 || strideBytes <= 0) {
        throw new IllegalArgumentException("Index/layout sai");
    }

    return Math.addExact(
            headerBytes,
            Math.multiplyExact(index, strideBytes)
    );
}
```

Ngoài tính toán, cần xác nhận `offset + fieldSize <= buffer.limit()`. Những buffer lớn hoặc memory segments dùng index kiểu `long` có contract khác; đừng tự ép xuống `int` không kiểm tra.

### 21.4. Schema evolution

Một record format đổi từ:

```text
v1: id, x, y
v2: id, x, y, timestamp
```

Nếu reader vẫn giả định stride 24 byte trong khi producer gửi 32 byte, việc parse sẽ sai. Off-heap không tự giúp version compatibility.

Nên có header version/length, validate giới hạn và quy tắc xử lý trường mới theo hợp đồng.

## 22. Đồng thời: direct memory không an toàn hơn heap theo mặc định

Hai worker có thể cùng đọc/ghi một direct buffer.

```text
Writer A: ghi id mới
Writer B: ghi x mới
Reader C: đọc id cũ + x mới
```

Đó là vấn đề consistency/race, không được giải quyết chỉ bằng vị trí ngoài heap.

Trong Java, **direct ByteBuffer không mặc nhiên bảo đảm một chuỗi nhiều trường được publish nguyên tử**. Tùy API, có thể có các phép truy cập có semantics khác nhau; không được giả định mọi `putDouble`/`getLong` đều đủ thay cho giao thức thread-safe.

### 22.1. Ba mô hình thiết kế

**Single owner:** một thread sở hữu buffer mutable; các worker khác gửi command hoặc nhận snapshot.

**Partitioned ownership:** mỗi worker ghi vào vùng/chunk **không chồng lấn**, với barrier khi publish kết quả.

**Immutable snapshot:** xây buffer mới hoặc chuyển giao quyền sở hữu rồi công bố một handle snapshot theo giao thức đồng bộ.

Với dữ liệu nhiều cột, phải đảm bảo reader không thấy một phần cột từ version N và cột khác từ version N+1 nếu hợp đồng yêu cầu một trạng thái nhất quán.

### 22.2. Read-only view không phải lock

```java
ByteBuffer readOnly = direct.asReadOnlyBuffer();
```

Reader bị chặn khi tự gọi `put` qua readOnly, nhưng writer vẫn có thể sửa `direct`. Cần phân biệt **quyền của handle**, **vòng đời backing storage** và **ngữ nghĩa đồng thời**.

### 22.3. Publish reference không có nghĩa content immutable

Ngay cả khi dùng `AtomicReference<ByteBuffer>` để công bố một handle, nếu writer sửa vùng nhớ bên dưới sau publication, reader vẫn thấy thay đổi. Một snapshot đúng nghĩa phải có **quy tắc không mutate backing bytes** sau khi publish, hoặc cơ chế đồng bộ phù hợp.

## 23. Object pooling và buffer reuse

Cấp phát direct buffer lớn cho từng message nhỏ có thể đắt. Một pool các buffer được cấp phát sẵn có thể giảm overhead native allocation, nhưng thêm trách nhiệm:

- Ai được mượn và trả buffer?
- Consumer async đã xử lý xong chưa?
- Có cần xóa dữ liệu cũ của tenant khác không?
- Khi nào buffer đủ lớn/đúng alignment?
- Có giới hạn tổng capacity không?
- Buffer bị giữ lâu có làm hết pool không?
- Một slice còn tồn tại sau khi parent được release không?

### 23.1. Pool không phải “không copy”

Ngay cả khi tái sử dụng cùng một direct allocation, producer vẫn phải **ghi dữ liệu mới vào đó**. Nếu nguồn dữ liệu nằm ở heap array, bước `put(byte[])` vẫn là copy.

Pool chủ yếu có thể giảm **chi phí cấp phát/thu hồi**, không tự giảm số byte cần di chuyển.

### 23.2. Rủi ro use-after-release ở cấp giao thức

Một pool có thể cho ra lại buffer sau `release`, trong khi một consumer khác vẫn giữ view. Kết quả là consumer đọc dữ liệu được ghi cho request mới.

Ở Java, direct `ByteBuffer` thường còn bounds check, nhưng **bounds check không phát hiện nhầm ownership của pool**. Nếu dùng native memory cấp thấp hơn, vi phạm vòng đời có thể dẫn đến rủi ro nặng hơn.

Cần lease/reference counting/epoch hoặc quy tắc completion rõ ràng trước khi recycle.

### 23.3. Pool vs cấp phát thường: phải đo

Cấp phát nhiều buffer nhỏ từ `ByteBuffer.allocateDirect` và pooling một số buffer lớn có thể cho hiệu năng rất khác. Tuy nhiên, pool quá lớn cũng tăng RSS và giữ bộ nhớ khi tải giảm.

Đừng pool mọi buffer chỉ vì muốn “zero-copy”. Hãy đo allocation latency, fragmentation, retained capacity và P99 trong giờ cao điểm.

## 24. So sánh các lựa chọn kiến trúc

| Giải pháp | Ưu điểm chính | Chi phí/rủi ro | Khi nên cân nhắc |
| --- | --- | --- | --- |
| `byte[]` heap | Đơn giản, GC quản lý | Có thể cần staging copy ở API cụ thể | Payload vừa/nhỏ, xử lý Java |
| Heap `ByteBuffer` | Cursor/byte-order API | Payload vẫn ở heap | Encode/parse, code đơn giản |
| Direct `ByteBuffer` | Hợp với một số native I/O paths | Native allocation/lifetime, API access | I/O lớn/lặp lại, measured gains |
| Direct slice/view | Không copy payload | Shared lifetime/mutation, retained parent | Consumer dùng ngắn hạn, ownership chặt |
| Copy sang buffer độc lập | Snapshot ổn định | Memory bandwidth và peak memory | Retry/async/isolation |
| Mapped file | Truy cập file qua memory mapping | Page faults, flush/lifetime | Random access/file-backed data |
| Native/FFM memory | Layout/vòng đời linh hoạt hơn | API version, lifetime/thread safety | Native integration, chuyên sâu |
| On-heap SoA | Primitive locality, ít object/item | Cần giữ row alignment | CPU batch loops |
| Off-heap SoA | Native layout và contiguous columns | Phức tạp hơn, chưa chắc nhanh | Native/GPU/I/O boundary, benchmark |

**Không có hàng nào luôn tốt nhất.** Một thiết kế có thể dùng record trong API, on-heap SoA cho compute và direct buffer cho transport — với một lần encode có chủ đích tại ranh giới.

## 25. Benchmark: đo cả pipeline thay vì chỉ `put`

Một microbenchmark chỉ đo:

```java
direct.put(bytes);
```

không trả lời:

- Bytes ban đầu đến từ đâu?
- `bytes` có cần tạo/serialize trước không?
- Direct buffer đã được cấp phát hay mỗi lần phải tạo mới?
- Sau đó có copy tiếp vào kernel hoặc vùng mã hóa không?
- Consumer có phải decode thành object không?
- Có bao nhiêu batch cùng giữ memory?
- Tỷ lệ lỗi/retry có làm giữ buffer lâu hơn không?

### 25.1. Các thí nghiệm cần phân biệt

**A. Chỉ encode:**

```text
Java records -> heap byte[]
Java records -> direct ByteBuffer
```

**B. Chỉ copy:**

```text
heap byte[] -> heap byte[]
heap byte[] -> direct ByteBuffer
direct ByteBuffer -> heap byte[]
direct ByteBuffer -> direct ByteBuffer
```

**C. Chỉ đọc/compute:**

```text
heap primitive arrays -> sum/filter
direct AoS frame -> sum/filter
direct SoA columns -> sum/filter
```

**D. End-to-end:**

```text
source -> encode -> queue -> I/O -> parse -> consume
```

Giữ cùng tập dữ liệu và cùng ngữ nghĩa kết quả. **Không trộn phép đo A với lời kết luận về D.**

### 25.2. Cách dùng JMH

JMH giúp đo các kernel Java với warmup, fork và số vòng đo có kiểm soát. Khi chuẩn bị benchmark:

- Tạo input đại diện, không chỉ chuỗi số 0.
- Đảm bảo kết quả được tiêu thụ, tránh dead-code elimination.
- Đo direct allocation riêng với reuse buffer, vì hai câu hỏi khác nhau.
- Thử kích thước như 1 KiB, 64 KiB, 1 MiB, 16 MiB nếu phù hợp memory budget.
- Đo nhiều lần, không lấy một lần `System.nanoTime` làm kết luận.
- Theo dõi allocation rate và GC cho on-heap paths.
- Không giả định `gc.alloc.rate.norm` phản ánh **toàn bộ native memory allocation**.

**JMH là thư viện ngoài JDK**, không phải một phần của `javac` tiêu chuẩn. Bài ví dụ Java 17 ở mục 7 có thể chạy không cần JMH; phép đo chuyên sâu có thể thiết lập trong môi trường thử nghiệm riêng.

### 25.3. JFR và Native Memory Tracking

**JDK Flight Recorder (JFR)** có thể giúp quan sát allocation, GC, CPU và các sự kiện khác của JVM, tùy cấu hình recording.

**Native Memory Tracking (NMT)** của HotSpot có thể giúp phân tích một số nhóm native memory được JVM theo dõi. Nhưng không nên coi NMT là **bộ đếm hoàn chỉnh cho mọi allocation của mọi native library/thiết bị**; phạm vi coverage và accounting tùy runtime.

Có thể theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| Java heap used/committed | Áp lực heap/GC |
| Direct buffer capacity/count | Lượng direct buffers theo cơ chế quan sát của JVM |
| Process RSS/virtual memory | Dấu hiệu tổng mức sử dụng memory, cần diễn giải theo OS |
| Native memory categories | Vị trí tăng native memory nếu công cụ hỗ trợ |
| Allocation rate và GC pauses | Chi phí object/GC |
| Copy/encode throughput | Khả năng xử lý byte |
| I/O throughput và syscalls | Chi phí đường truyền |
| CPU usage/cache misses | Bottleneck CPU/memory hierarchy |
| P50/P95/P99 latency | Trải nghiệm end-to-end |
| Buffer lifetime/in-flight bytes | Retained capacity và backpressure |

Không suy ra “không có native allocation” chỉ từ việc Java heap ổn định.

### 25.4. Copy count không phải chỉ số duy nhất

Cần đo:

```text
TimeTotal =
    SourceRead
  + Encode
  + Copy/Transform
  + Queue
  + I/O
  + Decode
  + Consume
```

Các giai đoạn có thể overlap; tổng thời gian quan sát không nhất thiết bằng tổng từng số đo riêng. Tuy vậy việc tách các giai đoạn giúp tìm **bottleneck thật**, rồi tối ưu đúng chỗ.

## 26. Các sai lầm thường gặp

**1 — “Off-heap là zero-copy.”** Vị trí lưu trữ không quyết định toàn bộ đường đi của byte.

**2 — “Direct buffer không bao giờ bị copy khi I/O.”** Phụ thuộc API/JVM/OS/driver và transformation layer.

**3 — “Chuyển `byte[]` sang direct buffer là loại bỏ copy.”** Bản chuyển đổi ấy thường **chính là một copy**.

**4 — “`slice()` là một snapshot bất biến.”** Slice chia sẻ backing bytes và vòng đời với nguồn.

**5 — “`asReadOnlyBuffer()` đóng băng dữ liệu.”** Writer với handle khác vẫn có thể sửa dữ liệu.

**6 — “`clear()` xóa thông tin cũ.”** Chỉ reset cursor/limit, không overwrite bytes.

**7 — “Heap giảm nên tổng RAM chắc chắn giảm.”** Direct memory, copies và RSS có thể tăng.

**8 — “`-Xmx` giới hạn toàn bộ process memory.”** Heap chỉ là một phần.

**9 — “GC không liên quan direct buffer.”** Wrapper reachability và cơ chế reclamation vẫn có quan hệ với GC/runtime.

**10 — “Off-heap allocation rẻ hơn mọi allocation heap.”** Native allocation và cleanup có thể tốn kém, nhất là buffer nhỏ.

**11 — “Một slice 100 byte chỉ giữ 100 byte RAM.”** Nó có thể giữ cả parent allocation lớn.

**12 — “ByteBuffer tự kiểm tra schema hợp lệ.”** API bounds checks không kiểm tra mọi business constraint.

**13 — “Native byte order là wire format hợp lý cho mọi hệ.”** Protocol phải chọn endian rõ.

**14 — “Buffer pool loại bỏ việc copy dữ liệu mới.”** Pool giảm allocation, không tự giảm bytes phải ghi.

**15 — “Copy luôn xấu.”** Một copy có thể cần thiết cho isolation, snapshot, retry hoặc giải phóng parent lớn.

**16 — “Memory mapping không gây I/O hoặc page fault.”** OS vẫn quản lý pages, cache và flush.

**17 — “`transferTo` luôn chuyển toàn bộ bytes ngay.”** Phải kiểm tra số byte đã chuyển và khả năng partial transfer.

**18 — “SIMD không cần di chuyển dữ liệu.”** Compute vector vẫn cần memory traffic; repack/encode có thể tạo copy.

**19 — “Hai worker dùng view khác nhau thì thread-safe.”** Nếu cùng backing bytes, vẫn có race khi có writer.

**20 — “SoA bắt buộc off-heap.”** `int[]`/`double[]` trên heap đã có layout primitive liên tiếp.

**21 — “Chỉ benchmark tốc độ copy riêng.”** End-to-end latency và encode/decode có thể quyết định.

**22 — “JFR không thấy object có nghĩa native memory ổn.”** Heap allocation report không thay thế native memory accounting.

**23 — “FFM API có cùng contract trên mọi JDK.”** Java 17 và JDK mới khác trạng thái API.

**24 — “Không cần giải phóng view khi release parent pool.”** View có thể còn được dùng; ownership phải chặt.

**25 — “Tăng batch size vô hạn để giảm số call.”** Memory peak và độ trễ chờ gom tăng.

## 27. Bài tập thực hành

### 27.1. Bài 1 — Vẽ đường đi của dữ liệu

Cho pipeline:

```text
List<Measurement>
    -> JSON String
    -> UTF-8 byte[]
    -> direct ByteBuffer
    -> TLS socket
    -> server parse JSON
    -> List<Measurement>
```

Hãy:

1. Đánh dấu bước encode/decode.
2. Đánh dấu những bước tạo buffer mới/có thể copy.
3. Chỉ ra bước nào **không thể chứng minh** zero-copy nếu thiếu thông tin implementation.
4. Đề xuất một cách giảm bản trung gian.
5. Giải thích vì sao giảm bản trung gian chưa chắc làm biến mất chi phí parse JSON.

### 27.2. Bài 2 — Phân biệt view và copy

Cho:

```java
ByteBuffer source = ByteBuffer.allocateDirect(16);
source.putInt(0, 10);

ByteBuffer view = source.duplicate();
ByteBuffer copy = ByteBuffer.allocateDirect(16);
copy.put(source.duplicate().clear());
```

Hãy phân tích:

1. Dữ liệu của `view` và `source` có cùng backing memory không?
2. `copy` có chứa payload độc lập không?
3. Nếu `source.putInt(0,20)`, `view.getInt(0)` và `copy.getInt(0)` trả gì?
4. `clear()` trong đoạn code có xóa bytes không?
5. Vì sao cần để ý `ByteBuffer` position/limit và order trong mọi phép đọc?

**Gợi ý:** trong Java 17, `clear()` trả về buffer để ghi/chaining nhưng không overwrite nội dung. Khi copy, dùng nguồn có position/limit đúng chiều dài dữ liệu mong muốn.

### 27.3. Bài 3 — Chạy và sửa ví dụ Java 17

Từ `OffHeapCopyDemo`:

1. Biên dịch/chạy và xác minh output.
2. Thêm 100 `Sample` có ID duy nhất.
3. Kiểm tra `totalBytes = 4 + 100*24`.
4. Dùng `firstRecordView` đọc ID/x/y.
5. Ghi vào view writable của buffer gốc rồi chứng minh buffer copy giữ dữ liệu cũ.
6. Thử packet bị cắt mất một byte và kiểm tra validation.
7. Thử header count âm, count quá lớn và record có ID không hợp lệ.

### 27.4. Bài 4 — Tính peak memory

Một batch có:

```text
Java objects:          40 MiB
Serialized byte[]:     16 MiB
Direct staging:        16 MiB
Compression output:    12 MiB
```

Giả sử bốn vùng cùng sống.

1. Tổng dung lượng phần dữ liệu đã liệt kê là bao nhiêu?
2. Nếu bỏ heap byte[] và encode trực tiếp vào direct, tiết kiệm tối đa bao nhiêu trong mô hình?
3. Nếu có ba batch in-flight, tổng các vùng trên có thể thành bao nhiêu?
4. Vì sao không thể suy RSS chính xác chỉ bằng cộng các số này?
5. Metric nào cho biết direct capacity, heap, RSS và bộ nhớ native tăng?

**Gợi ý:** một batch là 84 MiB; ba batch có thể có tổng các vùng liệt kê khoảng 252 MiB trước các overhead khác.

### 27.5. Bài 5 — Zero-copy view có thực sự tốt?

Một direct buffer 128 MiB được dùng để parse một frame. Consumer cần giữ 64 byte metadata trong 20 phút, trong khi payload còn lại có thể bỏ ngay.

1. Nếu consumer giữ `slice()` 64 byte, chuyện gì xảy ra với lifetime của backing storage?
2. Nếu copy 64 byte sang một vùng nhỏ độc lập, chi phí là gì?
3. Lựa chọn nào có thể giảm retained memory?
4. Khi nào view sẽ có lợi hơn copy?
5. Làm sao kiểm chứng bằng memory metrics thay vì suy đoán?

### 27.6. Bài 6 — Socket với partial write

Một nonblocking socket cần gửi 1 MiB nhưng lần `write()` đầu chỉ xử lý 64 KiB, lần sau trả 0.

1. Buffer còn bao nhiêu bytes?
2. Có được `rewind()` và gửi lại từ byte 0 không?
3. Khi nào nên đợi readiness thay vì busy-spin?
4. Ai giữ ownership buffer khi request đang gửi dở?
5. Nếu producer dùng lại buffer, loại lỗi nào có thể xảy ra?

**Gợi ý:** còn 960 KiB; không reset cursor rồi gửi trùng trừ khi protocol có lý do đặc biệt.

### 27.7. Bài 7 — Heap SoA vs direct AoS

Có một triệu entity, mỗi entity có `id`, `x`, `y`, `vx`, `vy`, `descriptionRef`. Kernel chỉ quét `x` và `vx`.

1. So sánh `List<Entity>`, heap SoA và direct AoS.
2. Hướng nào có khả năng giảm dữ liệu không liên quan được truy cập trong hot loop?
3. Off-heap có tự giải quyết pointer chasing trong direct AoS không?
4. Nếu chọn SoA trên heap, có cần direct memory không?
5. Đề xuất benchmark hai layout, giữ nguyên công thức và đầu ra.

### 27.8. Bài 8 — ECS và ownership

Một physics worker đọc direct Position view; entity-manager worker muốn swap-remove entity trong cùng chunk.

1. Rủi ro của cached slot là gì?
2. Tại sao `ByteBuffer.isReadOnly()` không bảo vệ view khỏi swap-remove phía khác?
3. Chọn single-owner phase, immutable snapshot hoặc ownership transfer.
4. Khi đổi slot, ánh xạ `entityId -> slot` phải làm gì?
5. Nếu cùng chunk được upload GPU, quản lý vòng đời buffer thế nào?

### 27.9. Bài 9 — Thiết kế thử nghiệm copy

Đo bốn đường:

```text
heap byte[] -> heap byte[]
heap byte[] -> direct
direct -> heap byte[]
direct -> direct
```

Yêu cầu:

1. Đo các kích thước 1 KiB, 64 KiB, 1 MiB.
2. Tách thời gian **allocation** khỏi thời gian **copy**.
3. Kiểm tra nội dung sau copy.
4. Ghi throughput, P95 latency, heap allocation và RSS/native memory.
5. Giải thích vì sao một benchmark vòng lặp copy trong cache chưa chứng minh network I/O đã nhanh hơn.

### 27.10. Bài 10 — Quyết định khi nào giữ copy

Một API cần gửi snapshot từ mutable state cho ba consumer:

```text
Consumer A: đọc ngay, không giữ
Consumer B: đọc sau 5 giây
Consumer C: dùng để retry trong 24 giờ
```

Hãy quyết định:

- Consumer nào có thể dùng borrowed view?
- Consumer nào cần snapshot độc lập hoặc ownership transfer?
- Làm sao tránh giữ một direct parent 500 MiB chỉ vì một metadata view nhỏ?
- Cần chính sách sửa/xóa dữ liệu nhạy cảm nào?
- Làm sao đo chi phí memory của từng phương án?

### 27.11. Bài 11 — Tính điểm hòa vốn chuyển layout

Một hệ có:

```text
Convert AoS -> SoA: 18 ms
Scan AoS:           5 ms / lần
Scan SoA:           2 ms / lần
```

1. Cần ít nhất bao nhiêu lượt scan để conversion đáng giá?
2. Nếu consumer cần dựng AoS lại với chi phí 9 ms, điểm hòa vốn mới là gì?
3. Nếu 1.000 entity đổi slot mỗi frame, cần tính thêm chi phí nào?
4. Off-heap có bắt buộc trong phép tối ưu này không?
5. Khi nào nên giữ cả hai biểu diễn và trả giá đồng bộ dữ liệu?

**Gợi ý:** không tính chuyển ngược, cần `18 + 2K < 5K`, tức ít nhất 7 lượt. Nếu thêm 9 ms, cần ít nhất 10 lượt.

## 28. Câu hỏi tự kiểm tra

1. Off-heap memory khác Java heap ở điểm nào?
2. Direct `ByteBuffer` có nghĩa payload không chịu GC scanning giống object heap không?
3. Wrapper của direct buffer nằm ở đâu và có vòng đời thế nào?
4. Vì sao off-heap không đồng nghĩa zero-copy?
5. Serialize từ Java objects sang direct bytes có còn memory traffic không?
6. `slice()` khác `put(ByteBuffer)` về copy payload thế nào?
7. `asReadOnlyBuffer()` có làm backing memory bất biến không?
8. Vì sao `clear()` không xóa dữ liệu nhạy cảm?
9. Tại sao phải gọi `flip()` khi chuyển từ ghi sang đọc?
10. Byte order ảnh hưởng giá trị `long`/`double` được parse thế nào?
11. Vì sao cần kiểm tra `count * stride` chống overflow?
12. Direct buffer có làm dữ liệu trong TLS tự nhiên không cần copy không?
13. Memory mapping có còn page fault và disk I/O không?
14. `FileChannel.transferTo` có luôn xử lý hết toàn bộ bytes không?
15. Vì sao slice nhỏ có thể giữ allocation native lớn?
16. Khi nào copy nhỏ có thể giảm peak memory?
17. `-Xmx` có giới hạn toàn bộ native memory không?
18. FFM API ổn định xuất hiện ở JDK nào?
19. Dùng direct buffer có tự làm hai writer thread-safe không?
20. Ownership transfer cần quy tắc gì trước khi buffer được recycle?
21. Pool direct buffer giảm allocation hay giảm mọi payload copy?
22. SoA trên heap có thể giúp locality mà không cần off-heap không?
23. Vì sao direct AoS có thể chậm với kernel chỉ đọc vài cột?
24. ECS cần giữ bất biến nào khi swap-remove entity?
25. SIMD có loại bỏ encode/decode và memory bandwidth không?
26. Vì sao phải tách transport batch size và compute tile size?
27. `gc.alloc.rate.norm` có đo mọi native memory allocation không?
28. Vì sao chỉ nhìn heap giảm chưa chứng minh tối ưu thành công?
29. Khi nào một bản copy cần thiết cho snapshot/retry/isolation?
30. Metric nào quyết định lựa chọn tốt nhất cho workload của bạn?

## 29. Tổng kết

**Lưu trữ ngoài heap không tự loại bỏ mọi chi phí sao chép**. Nó chỉ thay đổi nơi đặt một phần dữ liệu và có thể tối ưu **một số ranh giới I/O/native** trong những điều kiện cụ thể. Các bước encode, copy giữa những vùng có quyền sở hữu độc lập, TLS/compression, kernel/device I/O, decode, schema conversion và snapshot vẫn phải được đánh giá riêng.

`ByteBuffer.allocateDirect` cho phép làm việc với payload ở native memory; `slice()`/`duplicate()` tạo view mà không copy payload nhưng chia sẻ backing storage và vòng đời; `get(byte[])`, `put(byte[])` hoặc `put(ByteBuffer)` có thể thực hiện **copy thật**. Một view dùng chung không thay thế immutable snapshot và có thể giữ cả allocation lớn sống lâu. Direct memory cũng cần được tính vào **native memory/RSS** và quản lý bằng ownership, backpressure, giới hạn capacity và kiểm thử lifetime.

Theo tinh thần **Data Oriented Programming**, hãy ưu tiên hợp đồng dữ liệu, ID/layout nhất quán và mutation có chủ sở hữu. Dùng **SoA, ECS, batch, SIMD và off-heap** khi chúng giải quyết đúng bottleneck được đo. Bắt đầu bằng việc **vẽ đầy đủ đường đi của byte**, tách chi phí encode/copy/I/O/decode, rồi benchmark cả throughput, P95/P99, peak heap/native memory và tính đúng đắn. **Giảm một bản copy chỉ có giá trị khi tổng pipeline hiệu quả hơn mà vẫn giữ đúng hợp đồng và vòng đời dữ liệu.**
