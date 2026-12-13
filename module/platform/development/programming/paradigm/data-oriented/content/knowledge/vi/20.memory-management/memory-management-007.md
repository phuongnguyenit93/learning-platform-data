# Bộ nhớ trong heap và ngoài heap: quyền sở hữu và trách nhiệm giải phóng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **on-heap**, **off-heap/native memory**, **non-heap memory của JVM** và bộ nhớ ánh xạ tệp mà không nhầm chúng thành cùng một loại.
- Giải thích Java garbage collector (GC) quản lý đối tượng trên heap, nhưng không phải cơ chế giải phóng tức thời mọi tài nguyên mà đối tượng Java tham chiếu.
- So sánh **byte[]**, **ByteBuffer.allocateDirect**, **Foreign Function & Memory (FFM) Arena**, memory mapping, bộ nhớ JNI/native và buffer pool.
- Xác định **ai cấp phát, ai được đọc/ghi, ai giải phóng, khi nào giải phóng** và những view hoặc handle nào không còn hợp lệ sau đó.
- Nhận biết các lỗi memory leak, use-after-free, double free, use-after-return, dangling view và trạng thái ghi dở khi xử lý đồng thời.
- Lựa chọn bố trí và vòng đời phù hợp với **AoS, SoA, ECS, xử lý theo khối/lô và SIMD**, dựa trên mẫu truy cập thực tế.
- Đo **Java heap, direct-buffer usage, native memory, RSS, GC** và hiệu năng đầu-cuối trước khi quyết định tối ưu.

Bài thuộc chương **Quản lý bộ nhớ** của module **DATA_ORIENTED_PROGRAMMING**. Tư duy lấy dữ liệu làm trung tâm đề cao hợp đồng dễ kiểm chứng, giảm trạng thái biến đổi không có chủ sở hữu, tách phép xử lý khỏi biểu diễn dữ liệu và cân bằng tính cục bộ với chi phí quản lý. **Đưa dữ liệu ra ngoài heap không tự làm chương trình nhanh hơn hoặc an toàn hơn**; trách nhiệm giải phóng càng cần được diễn đạt chính xác.

## 1. Một tình huống: Java heap thấp nhưng tiến trình vẫn hết bộ nhớ

Một dịch vụ Java tiếp nhận hàng triệu bản ghi cảm biến. Nhóm phát triển chuyển payload từ **byte[]** sang **ByteBuffer.allocateDirect(...)** để giảm áp lực heap. Sau thay đổi:

- Biểu đồ **Java heap used** thấp và ổn định hơn.
- **RSS** hoặc chỉ số bộ nhớ của tiến trình vẫn tăng.
- Có lúc cấp phát direct buffer thất bại dù heap chưa đạt giới hạn **-Xmx**.
- Một batch kết thúc nhưng vùng native có thể vẫn bị giữ bởi slice, queue hoặc buffer pool.

Điều này không mâu thuẫn: **native/off-heap memory vẫn tiêu thụ tài nguyên hệ thống**, nhưng phần payload ấy không được tính giống đối tượng nằm trong Java heap. Thêm nữa, nhiều API dùng cơ chế giải phóng không đồng nhất.

Khi gặp một vùng nhớ, đừng chỉ hỏi “nó có ở heap không?”. Hãy hỏi:

1. Vùng byte được cấp phát bởi API nào?
2. Ai là **chủ sở hữu**?
3. Những ai giữ reference, view, pointer hoặc handle?
4. Bên nào được sửa và sửa trong pha nào?
5. Bên nào có quyền giải phóng; giải phóng theo GC hay close/free?
6. Tác vụ bất đồng bộ đã dùng xong vùng nhớ chưa?
7. Khi lỗi/timeout/hủy tác vụ, ai thu hồi?
8. Dung lượng thực tế được đo ở chỉ số nào?

Đây là những câu hỏi trung tâm của bài.

## 2. Bản đồ bộ nhớ nhìn từ JVM

~~~text
                     Tiến trình JVM
  +-------------------------------------------------+
  | Java heap (GC quản lý)                         |
  |   object, primitive array, byte[], wrapper     |
  |   các đối tượng ByteBuffer/MemorySegment       |
  +-------------------------------------------------+
  | Vùng JVM ngoài Java heap                       |
  |   metaspace, code cache, thread stacks, ...    |
  +-------------------------------------------------+
  | Native/off-heap payload                        |
  |   direct ByteBuffer backing storage            |
  |   FFM native MemorySegment                     |
  |   malloc của thư viện native                   |
  |   memory-mapped regions                        |
  +-------------------------------------------------+
                       |
                       v
            OS virtual memory / physical pages
~~~

Đây là sơ đồ **theo loại sử dụng và cách quản lý**, không phải ảnh chụp cấu trúc vật lý của một tiến trình cụ thể.

### 2.1. Java heap

~~~java
int[] scores = new int[1_000_000];
byte[] payload = new byte[4096];
Student student = new Student("S-01");
~~~

Đối tượng và mảng Java thông thường được **GC quản lý**. Khi không còn reachable từ các GC root, chúng có thể được thu gom. Điều này không có nghĩa object được thu gom ngay khi một hàm trả về; JVM cũng không bắt buộc trả mọi vùng heap đã dùng về OS ngay lập tức.

Một **int[]** chứa giá trị nguyên thủy trong payload của mảng, còn **Integer[]** chứa các tham chiếu tới wrapper. Sự khác biệt này có thể ảnh hưởng tới dung lượng, cache và GC.

### 2.2. Off-heap/native memory

Trong bối cảnh Java, **off-heap** thường chỉ payload nằm **ngoài Java heap được GC quản lý**, ví dụ vùng nhớ cấp cho direct ByteBuffer, FFM Arena hoặc thư viện native.

Một **ByteBuffer** vẫn là đối tượng Java, nhưng backing storage của một **direct ByteBuffer** có thể nằm ngoài Java heap. **Đối tượng mô tả vùng nhớ** và **các byte được mô tả** không nhất thiết cùng một vùng.

Không phải off-heap nào cũng do ứng dụng gọi free trực tiếp. Direct ByteBuffer có vòng đời gắn với GC/cleanup của runtime, trong khi arena close hoặc native free là các cơ chế khác.

### 2.3. Non-heap JVM khác off-heap payload

Các công cụ quản lý JVM có thể báo **heap** và **non-heap memory usage**. Phần non-heap của JVM như metaspace, code cache **không** tương đương tổng mọi vùng native mà ứng dụng, thư viện, thiết bị và OS đang dùng.

Vì vậy, không nên kết luận:

> “Heap used + JVM non-heap used = đúng bằng bộ nhớ tiến trình.”

Chỉ số RSS, memory mapping, stack, vùng được dự trữ và vùng được commit có ý nghĩa riêng.

### 2.4. Đừng đồng nhất off-heap với stack

Biến primitive cục bộ không có hợp đồng bắt buộc luôn được đặt trên stack: JVM/JIT có thể dùng thanh ghi hoặc cách lưu khác. Đối tượng có thể được tối ưu nếu không cần tồn tại độc lập. **Câu hỏi ownership** hữu ích hơn quy tắc học thuộc “primitive ở stack, object ở heap”.

## 3. Ai chịu trách nhiệm giải phóng?

| Cách cấp phát | Vùng payload | Chủ sở hữu/vòng đời | Cách thu hồi |
|---|---|---|---|
| **new byte[n]** | Java heap | Java object và GC | GC khi không còn reachable |
| **ByteBuffer.allocate(n)** | Java heap | ByteBuffer và backing byte[] | GC |
| **ByteBuffer.allocateDirect(n)** | Native/direct | Runtime gắn backing storage với buffer | GC/cleanup, không có ByteBuffer.close công khai chuẩn ở JDK 17 |
| **Arena.ofConfined().allocate(...)** | Native trong ví dụ FFM | Arena và scope | Arena.close, thường qua try-with-resources |
| **malloc(n)** trong C/JNI | Native | Bên được chỉ định bởi API native | free hoặc release tương ứng |
| **FileChannel.map(...)** | Mapping của OS | Mapping và view do runtime quản lý | Không có unmap/close chuẩn trực tiếp của MappedByteBuffer trong JDK 17 |
| Buffer từ **pool** | Heap hoặc native tùy pool | Pool sở hữu block; client mượn | Client return, pool giải phóng khi cần |

Các ví dụ ByteBuffer bên dưới sử dụng API Java 17 thông dụng. Ví dụ FFM dùng **java.lang.foreign** của **JDK 22**, khi FFM API được hoàn thiện. Những bản incubator/preview của JDK cũ có thể có package, cờ và chữ ký API khác; phải xác nhận JDK thực tế.

### 3.1. Tại sao GC không thay được mọi close?

Với đối tượng heap, ứng dụng thường không tự free. Nhưng một object Java có thể giữ **file descriptor, socket, native address, memory mapping** hoặc tài nguyên khác. Vòng đời những tài nguyên ấy có thể cần quyết định tại một ranh giới nghiệp vụ cụ thể.

Đối tượng Java không còn reachable mới là điều kiện có thể dẫn đến thu gom, **không phải thời hạn bảo đảm** một tài nguyên ngoài heap được giải phóng.

### 3.2. Owner, borrower và lease

Các khái niệm nên xuất hiện trong hợp đồng:

- **Owner:** bên chịu trách nhiệm cuối cùng đối với tài nguyên.
- **Borrower:** bên được dùng tạm, không tự gọi release nếu không được trao quyền.
- **Reader:** bên được đọc trong pha dữ liệu ổn định.
- **Writer:** bên được sửa một vùng/pha được cho phép.
- **Lease/scope:** thời hạn quyền truy cập có hiệu lực.
- **Release/return:** hành động kết thúc quyền sử dụng hoặc trả tài nguyên.

~~~text
BatchOwner có Block X
    |
    +--> Parser đọc tạm
    +--> Validator đọc tạm
    +--> Worker A ghi [0, B/2)
    +--> Worker B ghi [B/2, B)
    |
    v
Workers hoàn tất, không còn view đang được dùng
    |
    v
Owner return Block X / close arena
~~~

Một vùng có thể có nhiều reader, nhưng **trách nhiệm release phải được xác định rõ**. Nếu ownership được chuyển sang consumer, producer không được trả lại hoặc giải phóng tài nguyên trước khi consumer kết thúc.

### 3.3. Những câu hỏi trong chữ ký process(data)

Một chữ ký **process(data)** chưa đủ để biểu diễn vòng đời:

1. Hàm có được giữ data sau khi trả về không?
2. Data được truyền bằng bản sao hay một view cùng backing?
3. Có quyền ghi hay chỉ đọc?
4. Công việc hoàn tất đồng bộ hay được đưa vào queue bất đồng bộ?
5. Exception có khiến data tự release không?
6. Khi caller return buffer về pool, còn borrower đang chạy không?

Thành phần DOP nên làm rõ hợp đồng này thay vì để các lớp tự đoán.

## 4. On-heap ByteBuffer và direct ByteBuffer trong Java 17

Java NIO có hai cách cấp phát phổ biến:

~~~java
ByteBuffer heapBuffer = ByteBuffer.allocate(4096);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(4096);
~~~

Với heap buffer, payload nằm trong mảng backing trên Java heap. Với direct buffer, payload được tổ chức như bộ nhớ direct/native theo runtime; object ByteBuffer vẫn tồn tại dưới dạng tham chiếu Java.

### 4.1. Ví dụ chạy được

Tệp **HeapAndDirectDemo.java**:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

public final class HeapAndDirectDemo {
    static void writeFloats(ByteBuffer buffer, float[] values) {
        int bytes = Math.multiplyExact(values.length, Float.BYTES);
        if (buffer.capacity() < bytes) {
            throw new IllegalArgumentException("Buffer không đủ chỗ");
        }
        for (int i = 0; i < values.length; i++) {
            int byteOffset = Math.multiplyExact(i, Float.BYTES);
            buffer.putFloat(byteOffset, values[i]);
        }
    }

    static float sumFloats(ByteBuffer buffer, int count) {
        if (count < 0 ||
                Math.multiplyExact(count, Float.BYTES) > buffer.capacity()) {
            throw new IllegalArgumentException("Số phần tử không hợp lệ");
        }
        float total = 0.0f;
        for (int i = 0; i < count; i++) {
            int byteOffset = Math.multiplyExact(i, Float.BYTES);
            total += buffer.getFloat(byteOffset);
        }
        return total;
    }

    public static void main(String[] args) {
        float[] source = {1.0f, 2.5f, 3.75f, 4.25f};
        int bytes = Math.multiplyExact(source.length, Float.BYTES);

        ByteBuffer heap = ByteBuffer.allocate(bytes)
            .order(ByteOrder.nativeOrder());
        ByteBuffer direct = ByteBuffer.allocateDirect(bytes)
            .order(ByteOrder.nativeOrder());

        writeFloats(heap, source);
        writeFloats(direct, source);

        if (heap.isDirect() || !direct.isDirect()) {
            throw new AssertionError("Phân loại không đúng");
        }
        float heapSum = sumFloats(heap, source.length);
        float directSum = sumFloats(direct, source.length);
        if (Float.compare(heapSum, directSum) != 0) {
            throw new AssertionError("Kết quả không khớp");
        }

        System.out.println("Dữ liệu: " + Arrays.toString(source));
        System.out.println("Tổng: " + directSum);
    }
}
~~~

Với JDK 17:

~~~text
javac HeapAndDirectDemo.java
java HeapAndDirectDemo
~~~

Đoạn mã dùng để **minh họa và kiểm tra tính đúng đắn**, không phải benchmark rằng direct luôn nhanh hơn heap.

### 4.2. Byte order là một phần hợp đồng dữ liệu

Khi ghi **float, int, long**, thứ tự byte ảnh hưởng kết quả. ByteBuffer mặc định **BIG_ENDIAN**; ví dụ chọn **ByteOrder.nativeOrder()** để dùng thứ tự tự nhiên của máy.

Nếu ghi tệp hay trao đổi dữ liệu giữa các hệ thống, **nativeOrder không phải định dạng lưu trữ liên nền tảng ổn định**. Phải quy định BIG_ENDIAN hoặc LITTLE_ENDIAN, phiên bản schema và kích thước trường theo hợp đồng.

### 4.3. Offset byte khác chỉ số phần tử

Với float32 có kích thước **4 byte**:

\[
\operatorname{offset}(i)=i\times4.
\]

**putFloat(int index, float value)** dùng byte index, không phải chỉ số phần tử float. Một sai lầm là gọi **putFloat(i, value)** thay vì **putFloat(i * Float.BYTES, value)**.

**Math.multiplyExact** trong ví dụ giúp phát hiện tràn số nguyên khi tính độ dài/offset. Với buffer rất lớn, còn phải xét giới hạn **int capacity** của ByteBuffer trong API này.

### 4.4. clear() không xóa dữ liệu và không free

ByteBuffer có **position, limit, mark**. **clear()** đặt lại trạng thái để chuẩn bị ghi lại, không xóa payload và không giải phóng native memory.

**flip()** đặt lại ranh giới cho việc đọc những byte đã ghi bằng relative put. **rewind()** thay position/mark để đọc lại; nó cũng không giải phóng bộ nhớ.

Trong ví dụ, **getFloat(offset)** và **putFloat(offset)** là thao tác tuyệt đối, không phụ thuộc position hiện tại.

### 4.5. Giải phóng direct buffer trong Java 17

**ByteBuffer.allocateDirect** không cung cấp một **close()** công khai chuẩn trong Java 17 để ứng dụng quyết định đúng lúc nào vùng native được giải phóng.

Backing memory được runtime thu hồi theo cơ chế gắn với reachability và cleanup của buffer/view. **Không nên dùng System.gc() hoặc gọi Cleaner nội bộ bằng reflection** như phương án quản lý vòng đời sản xuất: đó không phải hợp đồng giải phóng tường minh, ổn định và di động.

Nếu cần giải phóng tại thời điểm chắc chắn, hãy cân nhắc một API có **explicit scope/close**, chẳng hạn FFM Arena trên JDK phù hợp, hoặc một thư viện native có release contract chính thức.

## 5. View và alias: một vùng nhớ, nhiều cửa sổ truy cập

ByteBuffer hỗ trợ **duplicate()**, **slice()** và **asReadOnlyBuffer()**:

~~~java
ByteBuffer owner = ByteBuffer.allocateDirect(16);
owner.putInt(0, 123);

ByteBuffer secondView = owner.duplicate();
ByteBuffer readOnly = owner.asReadOnlyBuffer();

secondView.putInt(0, 456);
System.out.println(owner.getInt(0));   // 456.
System.out.println(readOnly.getInt(0)); // 456.
~~~

### 5.1. duplicate/slice không copy payload

**duplicate()** tạo trạng thái position/limit riêng, nhưng chia sẻ backing bytes. **slice()** tạo view cho một cửa sổ liên tục của buffer gốc, cũng dùng chung backing bytes.

Đây không phải **snapshot** hay **buffer mới độc lập**.

### 5.2. Read-only view không đồng nghĩa bất biến

**asReadOnlyBuffer()** không cho ghi qua view này, nhưng owner khác vẫn có thể sửa dữ liệu. Reader có thể quan sát thay đổi ấy:

~~~text
Owner buffer     [A B C D]
                    |
               chung backing
                    |
Read-only view   [A B C D]
~~~

**Read-only API** là giới hạn quyền thao tác qua một tham chiếu; **snapshot bất biến** đòi hỏi nguồn không thay đổi trong thời gian đọc hoặc dùng bản sao/phiên bản độc lập.

### 5.3. View giữ vòng đời dữ liệu

Một slice được đưa vào queue bất đồng bộ có thể tiếp tục giữ backing memory sống. Không được cho rằng vùng nhớ đã hết người dùng chỉ vì hàm tạo buffer đã return.

Với một API explicit close, việc đóng owner/scope quá sớm có thể khiến view không còn hợp lệ. Với pool, trả block về sớm có thể làm view đọc dữ liệu của batch khác.

**Lập luận đúng phải dựa vào mọi borrower còn hoạt động**, không chỉ vào tham chiếu đầu tiên.

## 6. FFM API: vòng đời native memory có cấu trúc

**Foreign Function & Memory (FFM) API** cho phép mô tả vùng nhớ và tương tác native. Từ **JDK 22**, API **java.lang.foreign** được hoàn thiện với các kiểu như:

- **Arena**: quản lý vòng đời các vùng nhớ được cấp từ nó.
- **MemorySegment**: mô tả một vùng nhớ và phạm vi truy cập.
- **ValueLayout**: mô tả cách đọc/ghi một kiểu dữ liệu tại offset.

Các bản JDK trước JDK 22 từng có các biến thể incubator/preview; package, cờ và chữ ký có thể khác. Đừng đem đoạn mã JDK 22 chạy trên JDK 17 rồi nghĩ chỉ cần bật một module là đủ.

### 6.1. Ví dụ Java 22 hoàn chỉnh

Tệp **FfmArenaDemo.java**:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class FfmArenaDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory =
                arena.allocate(ValueLayout.JAVA_INT);

            memory.set(ValueLayout.JAVA_INT, 0L, 123);
            int answer = memory.get(ValueLayout.JAVA_INT, 0L);
            System.out.println("Giá trị: " + answer);
        } // close arena: vùng native cấp bởi arena hết hiệu lực.
    }
}
~~~

Biên dịch/chạy bằng **JDK 22** phù hợp:

~~~text
javac FfmArenaDemo.java
java FfmArenaDemo
~~~

Với API đã hoàn thiện trong JDK 22, ví dụ này không cần **--enable-preview** chỉ để sử dụng các kiểu FFM trên.

### 6.2. Arena là owner của cấp phát

~~~text
Arena.ofConfined()   [OPEN]
     |
     +-- allocate --> Segment A
     +-- allocate --> Segment B
     |
     v
arena.close()        [CLOSED]
     |
     +-- A và B không còn được phép truy cập
~~~

Ở ví dụ trên, **arena** sở hữu vòng đời native memory. MemorySegment không phải một lệnh **free** độc lập cho mỗi view. Khi arena đóng, những segment đã cấp phát từ nó không còn hợp lệ; FFM kiểm tra phạm vi và vòng đời truy cập.

### 6.3. Confined, shared và automatic arenas

- **Arena.ofConfined():** thiết kế cho phạm vi truy cập gắn với luồng sở hữu, thích hợp cho xử lý đồng bộ trong một luồng.
- **Arena.ofShared():** phạm vi có thể truy cập từ nhiều luồng, nhưng việc cùng ghi vào một offset **không tự động an toàn hoặc nguyên tử**.
- **Arena.ofAuto():** vòng đời được quản lý tự động; không cho cùng kiểu kiểm soát close tường minh như một arena có thể đóng.

Một segment của confined arena không nên được chuyển sang worker khác rồi sử dụng như thể thread confinement đã biến mất.

Với shared arena, phải chờ mọi worker dùng xong trước khi close, đồng thời bảo đảm vùng ghi không chồng lấn hoặc có cơ chế đồng bộ.

### 6.4. MemorySegment không nhất thiết là off-heap

FFM còn có thể biểu diễn vùng nhớ gắn với dữ liệu Java, ví dụ thông qua những API tạo segment từ mảng. Tên kiểu **MemorySegment** không tự chứng minh backing là native.

Trong ví dụ **arena.allocate(ValueLayout.JAVA_INT)**, arena cấp vùng native; phải dựa vào API tạo vùng để hiểu loại bộ nhớ.

### 6.5. Close không thay thế giao thức I/O

**arena.close()** kết thúc quyền dùng memory. Nó không tự:

- Commit một giao dịch cơ sở dữ liệu.
- Đồng bộ dữ liệu tệp theo một quy tắc bền vững.
- Chờ GPU, NIC hoặc thư viện native bất đồng bộ đã dùng xong địa chỉ.

Nếu bên nhận giữ segment sau khi một hàm trả về, owner phải chờ **completion signal** hợp lệ trước khi close hoặc chuyển quyền sở hữu theo giao thức phù hợp.

## 7. JNI và native malloc/free

Một thư viện native có thể cấp phát vùng nhớ qua C:

~~~c
#include <stdint.h>
#include <stdlib.h>

uint8_t *allocate_bytes(size_t size) {
    return (uint8_t *)malloc(size);
}

void release_bytes(uint8_t *ptr) {
    free(ptr);
}
~~~

Đây là **minh họa phần C**, không phải binding JNI hoàn chỉnh. Nếu Java cần dùng những hàm này, binding phải xác định rõ cách truyền địa chỉ, kích thước, lỗi cấp phát và quyền giải phóng.

### 7.1. Ai được gọi free?

Một native pointer không tự mang thông tin ownership. Cần quy định:

1. Native library **trả quyền sở hữu** cho caller hay chỉ cho mượn?
2. Nếu phải release, dùng **hàm nào**?
3. Có được release nhiều lần hay không?
4. Caller có được giữ con trỏ sau khi hàm trả về không?
5. Có được truy cập từ nhiều luồng không?
6. Buffer dùng allocator, alignment và ABI nào?

Không dùng **free** tùy tiện lên vùng do một API khác cấp phát hoặc vùng chỉ mượn từ thư viện.

### 7.2. Các loại lỗi nguy hiểm

| Lỗi | Mô tả |
|---|---|
| **Memory leak** | Cấp phát nhưng không giải phóng |
| **Double free** | Giải phóng cùng một vùng hai lần |
| **Use-after-free** | Truy cập địa chỉ sau khi vùng đã giải phóng |
| **Out-of-bounds** | Đọc/ghi vượt phạm vi được cấp |
| **Mismatched allocator** | Giải phóng bằng API không tương thích cách cấp |
| **Dangling view** | View/handle còn tồn tại nhưng dữ liệu backing không còn hợp lệ |

Các lỗi native có thể gây crash, hỏng dữ liệu hoặc lỗi bảo mật; JVM không thể bảo đảm mọi truy cập raw pointer được kiểm tra an toàn như mảng Java.

### 7.3. RAII và try-with-resources

Trong C++, **RAII** gắn vòng đời tài nguyên với object owner, có thể giải phóng trong destructor/smart pointer. Trong Java, **AutoCloseable + try-with-resources** cung cấp cách sử dụng có cấu trúc khi API có close chính thức.

Hai cơ chế không hoàn toàn giống nhau, nhưng cùng hướng tới một mục tiêu: **xác định owner và một đường giải phóng rõ ràng ngay cả khi có exception**.

## 8. Memory-mapped file

**FileChannel.map(...)** trong Java 17 tạo một **MappedByteBuffer** đại diện cho vùng tệp được ánh xạ qua cơ chế OS.

~~~text
File trên đĩa
       |
       v
OS memory mapping / page cache
       |
       v
MappedByteBuffer view của Java
~~~

Memory mapping có thể hữu ích cho tập dữ liệu file lớn, đặc biệt khi truy cập theo vùng hoặc ngẫu nhiên. Tuy nhiên:

- Page fault có thể phát sinh nếu trang chưa được nạp.
- Vùng mapping là tài nguyên liên quan OS, không phải mảng Java trên heap.
- **FileChannel.close() không đồng nghĩa MappedByteBuffer đã được unmap ngay** trong Java 17.
- MappedByteBuffer không có **unmap()/close()** công khai tiêu chuẩn để app Java 17 tự giải phóng mapping tức thì.

### 8.1. force() không tạo transaction

**MappedByteBuffer.force()** yêu cầu các thay đổi của mapping được ghi xuống thiết bị lưu trữ theo hợp đồng API/phạm vi mapping phù hợp.

Nhưng force không tự bảo đảm cập nhật nhiều bản ghi có **tính nguyên tử** hoặc bảo toàn quan hệ giữa các vùng dữ liệu khi crash. Ứng dụng vẫn cần thiết kế định dạng, version và giao thức commit.

### 8.2. Mapping lớn không đồng nghĩa toàn bộ đang ở RAM

Một vùng virtual address space lớn không có nghĩa tất cả các trang đã hiện diện ở RAM. Ngược lại, việc truy cập mapping có thể làm tăng resident pages và page cache.

Vì vậy, so **dung lượng mapping**, **RSS** và **Java heap used** đòi hỏi hiểu từng chỉ số; không đơn giản cộng chúng thành một con số tuyệt đối.

### 8.3. Khi nào mapping đáng thử?

- Truy cập nhiều vùng trong tệp lớn.
- Cần chia sẻ dữ liệu tệp qua cơ chế OS được hỗ trợ.
- Muốn tránh một số bước sao chép trung gian trong I/O.

Với một file nhỏ đọc tuần tự một lần, **Files.readAllBytes** hoặc streaming I/O thông thường có thể đơn giản và đủ hiệu quả hơn.

## 9. Arena và pool: quản lý vòng đời theo nhóm

### 9.1. Arena cho một pha xử lý

Một batch tạo nhiều buffer tạm, tất cả hết hạn cùng lúc:

~~~text
Begin batch
     |
     +--> temp A
     +--> temp B
     +--> temp C
     |
     v
process/validate/publish
     |
     v
close arena khi tất cả borrower đã xong
~~~

Arena giúp diễn đạt ranh giới thu hồi rõ, nhưng không cho phép một worker bất đồng bộ giữ segment sau khi arena đóng. Nếu batch kết thúc trước completion của worker, việc đóng arena là quá sớm.

### 9.2. Pool cho các buffer được tái sử dụng

Pool quản lý những block có thể cấp lại:

~~~text
Pool:
  Block 0 [available]
  Block 1 [leased to batch A]
  Block 2 [leased to batch B]
  Block 3 [available]
~~~

Hợp đồng pool:

1. **checkout:** cấp lease, đánh dấu block đang được sử dụng.
2. **use:** borrower chỉ truy cập trong phạm vi lease.
3. **return:** borrower không còn giữ quyền sử dụng.
4. **reuse:** pool có thể giao block cho borrower khác.
5. **shutdown:** pool giải phóng những tài nguyên do nó sở hữu.

### 9.3. Use-after-return: lỗi đặc biệt nguy hiểm

~~~text
Batch A lấy Block X
    |
    +--> tạo slice X1 và gửi worker A
    |
    +--> trả X về pool quá sớm
                    |
                    v
Batch B lấy lại X và ghi nội dung mới
                    |
                    v
Worker A đọc X1 và thấy dữ liệu của B
~~~

Block có thể chưa được **free** nhưng vòng đời lease đã bị vi phạm. Đây là **use-after-return**; dữ liệu bị ghi đè âm thầm.

Cách bảo vệ:

- Không cho view thoát khỏi phạm vi lease nếu không có ownership riêng.
- Chờ các task sử dụng view hoàn tất trước khi return.
- Dùng reference counting hoặc lease protocol nếu cần chia sẻ.
- Dùng handle **(index, generation)** để phát hiện slot đã tái sử dụng.
- Sao chép khi một người nhận cần giữ dữ liệu lâu hơn nguồn.

### 9.4. Pool không miễn phí

Pool có thể giữ hàng trăm MiB sau khi tải đã giảm. Nếu không giới hạn, bộ nhớ đỉnh hoặc số lease chờ có thể tăng mãi.

Thiết kế pool cần **max blocks, max bytes, lease timeout, chính sách khi hết capacity, thu hồi idle block và metric về borrower còn giữ**. Với dữ liệu nhỏ ít dùng, cấp phát heap bình thường có thể tốt hơn xây pool phức tạp.

## 10. Bảng chọn cách quản lý bộ nhớ

| Workload | Lựa chọn đáng thử | Lợi ích | Chi phí/rủi ro |
|---|---|---|---|
| Dữ liệu nhỏ, chỉ Java | **byte[]/int[]** | Đơn giản, GC và bounds checking | Heap/GC khi lượng lớn |
| I/O với buffer lớn dùng lại | **Direct ByteBuffer + pool giới hạn** | Có thể giảm một số copy path | Cleanup không tức thì, lease và native budget |
| Nhiều native buffer cùng vòng đời request | **FFM Arena** trên JDK phù hợp | Close tường minh | Phải bảo vệ scope và thread access |
| Thư viện C/C++ cấp tài nguyên | Native binding/release contract | Tương tác đúng API đích | Double-free, use-after-free, ABI |
| Tệp lớn truy cập theo vùng | Memory mapping | Tận dụng quản lý trang của OS | Page fault, mapping lifetime, crash safety |
| Nhiều buffer cùng cỡ liên tục tái sử dụng | Pool | Khấu hao cấp phát | Giữ bộ nhớ, stale view, contention |
| Nhiều giá trị số quét theo cột | Primitive arrays/SoA, trên heap hoặc ngoài heap | Locality, hạn chế wrapper | Giữ các cột và ID mapping nhất quán |

Lưu ý: **SoA và off-heap là hai trục độc lập**. Có thể dùng **float[] trên heap** theo SoA mà vẫn tận dụng truy cập liên tục. Một vùng native lại có thể bố trí rất kém nếu dữ liệu liên kết rời rạc hoặc truy cập ngẫu nhiên.

## 11. Size, capacity, reserved, committed và RSS

Khi nói “dùng bao nhiêu bộ nhớ”, cần xác định loại số liệu:

- **Logical size:** số byte dữ liệu hợp lệ mà ứng dụng đang sử dụng.
- **Capacity:** vùng byte buffer có thể chứa trước khi phải thay đổi cách cấp phát.
- **Reserved virtual memory:** không gian địa chỉ đã được dự trữ; không tương đương toàn bộ RAM vật lý.
- **Committed memory:** vùng đã được JVM/OS cam kết theo cơ chế cấp phát.
- **RSS (Resident Set Size):** bộ nhớ vật lý cư trú của tiến trình theo hệ điều hành báo cáo.

Ví dụ:

~~~text
Direct buffer capacity = 128 MiB
Valid payload          =  35 MiB
Java heap used         = 256 MiB
Process RSS            = phụ thuộc heap/native/stacks/code/mapping/OS
~~~

Không thể chỉ lấy 128 + 256 rồi kết luận đúng RSS. Một mapping có thể có vùng chưa được chạm tới; vùng native có thể có overhead; JVM còn dùng những vùng bộ nhớ khác; các trang có thể được chia sẻ tùy nền tảng.

### 11.1. -Xmx không giới hạn tổng native memory

**-Xmx** giới hạn Java heap theo JVM/configuration, không đồng nghĩa giới hạn RSS của tiến trình.

Một tùy chọn HotSpot dùng để quản lý giới hạn direct-buffer memory:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

Đây là **tùy chọn phụ thuộc JVM**; nó không đặt một trần chung lên mọi vùng cấp phát từ JNI, FFM, thread stacks hoặc memory mapping.

Vì vậy một tiến trình vẫn có thể vượt ngưỡng memory của container dù heap used nhỏ hơn -Xmx.

### 11.2. Đừng nhầm dung lượng lưu trữ với lượng byte được đọc

Một vùng off-heap 1 GiB không tự làm CPU phải đọc đủ 1 GiB mỗi lần. Mẫu truy cập quyết định những cache line nào được tải. Ngược lại, một cấu trúc object nhỏ hơn nhưng nhiều con trỏ có thể gây cache miss.

Những chỉ số **dung lượng bộ nhớ**, **memory bandwidth** và **độ trễ truy cập** phải được phân tích riêng.

## 12. Quan sát direct buffer bằng BufferPoolMXBean

Java cung cấp **BufferPoolMXBean** để xem một số buffer pool do runtime thống kê, như direct hoặc mapped pool ở runtime có hỗ trợ.

Ví dụ Java 17:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolsDemo {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                    BufferPoolMXBean.class)) {
            System.out.println(
                pool.getName()
                + ": count=" + pool.getCount()
                + ", capacity=" + pool.getTotalCapacity()
                + ", used=" + pool.getMemoryUsed()
            );
        }
    }
}
~~~

- **getCount():** số buffer theo cách pool được runtime thống kê.
- **getTotalCapacity():** tổng capacity trong pool.
- **getMemoryUsed():** ước lượng memory pool sử dụng; không bắt buộc bằng capacity.

Các chỉ số này **không bao phủ tất cả malloc của thư viện native**. Không được dùng nó làm phép đo tổng mọi off-heap allocation.

### 12.1. Vì sao direct capacity có thể không giảm?

Khả năng thường gặp:

- Queue giữ view hoặc ByteBuffer lâu hơn dự kiến.
- Pool giữ các block để tái sử dụng.
- GC/cleanup chưa diễn ra.
- Task bất đồng bộ chưa kết thúc.
- Có cache hoặc reference trong một service khác.

Không nên gọi **System.gc()** như chiến lược giải phóng bộ nhớ định kỳ. Hãy xác định vòng đời, giới hạn số buffer đồng thời và nơi giữ reference trước.

## 13. Native Memory Tracking và công cụ đo khác

### 13.1. Native Memory Tracking (HotSpot)

Một số bản HotSpot hỗ trợ **Native Memory Tracking (NMT)**. Ví dụ cách khởi chạy và kiểm tra:

~~~text
java -XX:NativeMemoryTracking=summary ...
jcmd <pid> VM.native_memory summary
~~~

NMT có overhead; cần quyền và công cụ phù hợp để chạy **jcmd**. Nó thống kê những loại cấp phát do JVM theo dõi, **không chắc theo dõi toàn bộ malloc do mọi thư viện native độc lập thực hiện**. Không được coi reserved/committed trong NMT bằng RSS.

### 13.2. Java Flight Recorder và profiler

**Java Flight Recorder (JFR)** và profiler có thể giúp xác định Java allocation, GC pause, CPU hot path và một số hoạt động runtime. Một heap allocation profile không tự chứng minh mọi native memory đã được đo.

Nếu JNI/native library sở hữu vùng lớn, cần thêm metric riêng từ thư viện, hoặc công cụ native memory phù hợp.

### 13.3. Hệ điều hành và container

Theo dõi:

- RSS/working set của tiến trình.
- Giới hạn memory container/cgroup.
- Số thread và thread stack.
- Mapping, page fault và I/O khi liên quan.
- Native memory growth so với số batch/lease còn đang chạy.

Một ứng dụng có thể bị OOM killer kết thúc dù heap chưa đầy, do tổng bộ nhớ của tiến trình và container vượt giới hạn.

### 13.4. Quy trình điều tra một nghi ngờ native leak

1. Xem heap used **sau GC** có tăng liên tục không.
2. Xem **direct/mapped buffer count, capacity và memoryUsed**.
3. So bộ nhớ JVM/NMT với RSS và hiểu khác biệt reserved/committed.
4. Đếm các batch chưa hoàn tất, lease đang giữ, queue backlog.
5. Kiểm tra đường cấp phát, đường giải phóng, những slice còn reachable.
6. Xem liệu pool có giữ dung lượng đỉnh dù không còn tải.
7. Tìm native allocation trong thư viện ngoài nếu metrics JVM không giải thích được.
8. Chỉ sau đó mới điều chỉnh GC, pool, direct-memory limit hoặc layout.

Heap ổn định nhưng RSS tăng **không đủ bằng chứng** kết luận GC có lỗi; cũng chưa đủ bằng chứng native leak nếu chỉ có memory mapping hoặc pool giữ buffer theo thiết kế.

## 14. Khi nào dùng off-heap thực sự có lợi?

### 14.1. Chi phí cấp phát

Cấp phát một **byte[]** thông thường thường đơn giản và được JVM tối ưu tốt. Cấp phát một direct buffer nhỏ liên tục có thể phải trả chi phí thiết lập native và tracking.

Với nhiều buffer nhỏ, mô hình **một vùng lớn + chia slice/offset** hoặc pool có thể giảm số lần cấp phát, nhưng làm tăng trách nhiệm ownership.

### 14.2. Tính cục bộ và cache

Một mảng primitive Java đã có dữ liệu đồng nhất và liên tục. Chuyển nó ra off-heap **không tự cải thiện** tính cục bộ nếu cách đọc/ghi vẫn như cũ.

Nếu một hệ thống đang dùng object graph rời rạc, chuyển sang AoS liên tục hoặc SoA theo cột có thể mang lại lợi ích **trước cả khi chọn heap/off-heap**.

### 14.3. I/O và native interop

Direct buffers hoặc native segments có thể giúp một số API I/O tránh một bước sao chép từ Java heap sang vùng mà native code cần sử dụng.

Nhưng **zero-copy** phải được định nghĩa theo đường dữ liệu: tránh copy ở ranh giới nào, hay toàn bộ pipeline thực sự không copy? OS, driver, serialization hoặc thiết bị vẫn có thể sao chép.

### 14.4. Vòng đời xác định

Khi một batch có nhiều vùng tạm và tất cả phải bị thu hồi đúng sau pha, **arena có close** có thể giúp hợp đồng rõ hơn việc đợi GC/cleanup.

Đổi lại, nếu view bị giữ lâu, đóng đúng thời điểm buộc hệ thống quản lý mọi borrower chặt chẽ. Độ an toàn không đến từ địa chỉ native; nó đến từ **phạm vi sử dụng được kiểm soát**.

### 14.5. Chi phí chuyển layout

Nếu mỗi lần gọi cần:

~~~text
Java objects -> copy sang native SoA -> native processing
             -> copy về Java objects -> release
~~~

thì tổng chi phí copy và cấp phát có thể lớn hơn lợi ích kernel. Hãy đo **toàn bộ chu trình**, không chỉ thời gian xử lý các byte đã chuẩn bị sẵn.

## 15. SoA, ECS, batch và SIMD: bài toán dữ liệu trước, địa chỉ sau

### 15.1. AoS và SoA

Trong **Array of Structures (AoS)**:

~~~text
[id0 | x0 | y0 | vx0 | vy0 | name0]
[id1 | x1 | y1 | vx1 | vy1 | name1]
[id2 | x2 | y2 | vx2 | vy2 | name2]
~~~

Trong **Structure of Arrays (SoA)**:

~~~text
id[]  [id0 id1 id2 ...]
x[]   [x0  x1  x2  ...]
y[]   [y0  y1  y2  ...]
vx[]  [vx0 vx1 vx2 ...]
vy[]  [w0  w1  w2  ...]
~~~

MovementSystem chỉ cần x, y, vx, vy. SoA giúp quét các cột nóng, không phải tải các trường tên hoặc metadata không dùng trong phép tính.

**Các mảng này có thể nằm trong heap hoặc được biểu diễn bằng vùng native**. SoA là lựa chọn layout; off-heap là lựa chọn quản lý payload.

### 15.2. Bất biến của SoA

- Các cột có cùng kích thước theo hợp đồng.
- Chỉ số i của mọi cột liên quan thuộc **cùng entity**.
- Thêm/xóa/sắp xếp phải cập nhật các cột đồng bộ.
- Mapping **entity ID → vị trí** phải được điều chỉnh khi dữ liệu di chuyển.

Nếu một native buffer có các cột liên tục nhưng lệch ID, dữ liệu vẫn **sai nghiệp vụ** dù không có lỗi truy cập bộ nhớ.

### 15.3. ECS và chunk ownership

Trong Entity-Component-System (ECS):

~~~text
World
  |
  +--> Archetype Position + Velocity
  |        +--> Chunk 0: owned buffer A
  |        +--> Chunk 1: owned buffer B
  |
  +--> Archetype Position + Health
           +--> Chunk 2: owned buffer C
~~~

Chunk có thể là đơn vị cấp phát và quyền ghi trong một pha. Khi entity chuyển archetype hoặc chunk được nén/tái sử dụng, các offset vật lý cũ có thể không còn hợp lệ.

Hãy dùng ID logic, mapping hoặc handle có generation; không giữ địa chỉ native cũ lâu dài nếu dữ liệu có thể di chuyển.

### 15.4. Batch là đơn vị thời gian và tài nguyên

Nếu một batch dùng arena riêng:

~~~text
Input batch B
    |
    v
Allocate owned segments
    |
    v
Validate -> transform -> publish
    |
    v
Workers/readers xác nhận xong
    |
    v
Close arena
~~~

Không được đóng arena ở cuối **hàm gửi công việc** nếu công việc vẫn thực thi bất đồng bộ. Điểm release phải gắn với **hoàn tất thật**, không gắn với việc đã tạo task.

### 15.5. SIMD không tự có vì off-heap

SIMD đòi hỏi kiểu dữ liệu và phép toán phù hợp, layout có thể nạp nhiều lane, và runtime hỗ trợ. Một **float[] trên heap** có thể được JIT vector hóa; một native buffer chứa đối tượng rời rạc chưa chắc có lợi.

Khi cần SIMD, hãy đo ảnh hưởng của layout, lượng byte truy cập, chi phí nạp/ghi và giới hạn memory bandwidth.

## 16. Đồng thời: memory ownership không đồng nghĩa thread safety

### 16.1. Chia quyền ghi theo vùng

~~~text
Buffer N float:
  [0 ........ B) [B ........ 2B) [2B .... N)
      Worker A        Worker B       Worker C
~~~

Nếu mỗi worker chỉ ghi vùng riêng và dữ liệu đọc ổn định, có thể tránh khóa từng phần tử. Nhưng người đọc toàn buffer vẫn có thể nhìn trạng thái **nửa cũ nửa mới** nếu không có barrier.

### 16.2. ByteBuffer duplicate không tự thread-safe

Hai duplicate có position/limit riêng nhưng cùng payload. Nếu hai worker cùng ghi offset 0, duplicate không loại bỏ data race. Phải chia vùng ghi hoặc có đồng bộ.

### 16.3. Shared arena không tự tạo atomic operation

**Arena.ofShared()** có thể cho phép truy cập từ nhiều luồng theo phạm vi API, nhưng không thay thế khóa, atomic access hay quy tắc phân chia quyền ghi khi cùng một biến được cập nhật.

### 16.4. Double buffering

Khi reader cần phiên bản nhất quán:

~~~text
Frame R:
  Reader dùng buffer A
  Writer cập nhật buffer B

Sau khi worker hoàn tất và dữ liệu được công bố:
  Reader mới dùng buffer B

Chỉ thu hồi A khi mọi reader cũ đã xong.
~~~

Hoán đổi một reference không tự giải quyết mọi chi tiết visibility/ownership. Cần cơ chế publication và lifecycle phù hợp với concurrency model.

### 16.5. False sharing và memory bandwidth

Hai worker sửa các biến khác nhau ở cùng một cache line có thể gây **false sharing**, dù không có data race. Các worker cũng có thể bão hòa băng thông RAM, khiến tăng số luồng không còn cải thiện throughput.

Chọn chunk size, ranh giới và cơ chế reduction dựa trên phép đo, không padding mọi vùng theo phản xạ.

## 17. Những lỗi vòng đời và cách bảo vệ

### 17.1. Memory leak

Cấp phát native block nhưng không release, hoặc giữ buffer/pool/view lâu ngoài dự kiến.

**Bảo vệ:** ownership rõ, try-with-resources/finally khi có close, lease tracking, giới hạn pool, metric số bytes đang giữ.

### 17.2. Double free

Hai thành phần cùng cho rằng mình sở hữu vùng native và đều gọi free/release.

**Bảo vệ:** một owner chịu trách nhiệm giải phóng, giao thức chuyển quyền rõ, release idempotent chỉ khi API bảo đảm.

### 17.3. Use-after-free hoặc use-after-close

Một worker còn giữ native address hoặc segment sau khi owner đã giải phóng/đóng.

**Bảo vệ:** hạn chế view thoát scope, chờ completion, dùng API có kiểm tra lifetime như FFM khi phù hợp.

### 17.4. Use-after-return trong pool

Block được trả về pool và giao cho batch khác trong khi borrower cũ còn view.

**Bảo vệ:** lease độc quyền, reference counting nếu cần, generation/epoch và không return sớm.

### 17.5. Out-of-bounds/offset sai

Nhầm index phần tử với offset byte, hoặc tính kích thước không kiểm tra overflow.

**Bảo vệ:** quy định stride, alignment, endian, schema version, kiểm tra bounds và dùng Math.multiplyExact khi tính byte count bằng int.

### 17.6. Giữ slice nhỏ làm backing lớn tồn tại

Một cache chỉ cần 64 byte nhưng giữ slice của buffer hàng trăm MiB. Vùng backing lớn có thể phải tiếp tục sống.

**Bảo vệ:** copy 64 byte sang một vùng nhỏ độc lập nếu lifecycle dài hơn; giải phóng/return buffer lớn khi không còn borrower.

### 17.7. Đóng native memory trước khi thiết bị hoàn tất

Một thư viện hoặc thiết bị đang thực hiện I/O bất đồng bộ sử dụng địa chỉ, trong khi caller đã close arena.

**Bảo vệ:** chỉ release sau khi có tín hiệu hoàn tất và mọi bên sử dụng đã dừng.

### 17.8. Quên dọn trên đường exception

Một bước validate ném lỗi khiến hàm bỏ qua release hoặc công bố một phần output không hợp lệ.

**Bảo vệ:** try/finally hoặc try-with-resources, staging buffer chưa công bố, quy tắc rollback/partial success tường minh.

## 18. Đo hiệu năng và tính đúng đắn

Một thử nghiệm hợp lý phải tách các tác động:

1. Baseline **byte[]**/heap ByteBuffer với cùng dữ liệu.
2. Direct ByteBuffer, cùng phép biến đổi.
3. Direct ByteBuffer có pool/tái sử dụng nếu workload có nhiều batch.
4. FFM Arena nếu cần explicit close/native interop.
5. Một layout SoA/chunk trên heap để kiểm tra lợi ích **layout độc lập** với off-heap.

### 18.1. Các chỉ số cần báo cáo

| Nhóm | Chỉ số |
|---|---|
| Thông lượng | Phần tử/s, byte/s, batch/s |
| Độ trễ | p50, p95, p99, thời gian gom lô |
| Heap/GC | Heap live, allocation rate, GC pauses |
| Native | Direct pool count/capacity/used, native allocations nếu đo được |
| OS | RSS, container memory, page faults khi liên quan |
| CPU/cache | CPU time, cache misses, memory bandwidth |
| Vòng đời | Lease đang mở, thời gian giữ buffer, close/release failures |
| Tính đúng đắn | Byte order, bounds, checksum/result equality, lỗi sau close |

### 18.2. Benchmark đúng phạm vi

Nếu ứng dụng thật phải **copy dữ liệu sang direct buffer rồi copy ngược lại**, benchmark chỉ đo kernel native không đủ để chứng minh lợi ích.

Ngược lại, nếu buffer được cấp một lần rồi dùng hàng nghìn lượt, benchmark gồm cấp phát trong mỗi lượt sẽ không phản ánh đường thực tế.

Đối với JVM, dùng warmup, nhiều lượt đo, dữ liệu đại diện và công cụ phù hợp như JMH cho microbenchmark, đồng thời đo **end-to-end** trong môi trường vận hành.

### 18.3. Kiểm thử vòng đời

- Buffer rỗng, rất nhỏ, lớn và giới hạn capacity.
- Chỉ số đầu/cuối và offset không chia hết stride.
- Hai view cùng backing, thay đổi qua một view.
- Read-only view nhìn thấy hay không nhìn thấy thay đổi.
- Borrower vẫn chạy khi owner định release.
- Exception ở giữa một batch.
- Return cùng block hai lần, stale handle/generation.
- Nhiều worker ghi các vùng chồng hoặc không chồng.
- Arena đóng rồi có truy cập mới.
- Mapping/file thay đổi ngoài dự kiến và chính sách lỗi phù hợp.

Đừng coi “chạy một lần không lỗi” là chứng minh không có use-after-return hoặc data race. Những lỗi này có thể chỉ lộ khi tải cao và lịch thực thi thay đổi.

## 19. Quy trình thiết kế thực tế

1. **Đặc tả dữ liệu:** kiểu, số byte, stride, byte order, alignment, ID, phiên bản schema.
2. **Xác định đường truy cập nóng:** quét số, đọc file, network I/O hay trao đổi native?
3. **Chọn baseline đơn giản:** mảng heap hoặc heap ByteBuffer khi đủ dùng.
4. **Đo nút thắt:** GC, memory bandwidth, copy cost, native interop hay I/O.
5. **Thử layout trước:** SoA, hot/cold separation, chunk hoặc batching.
6. **Nếu cần off-heap, chọn API phù hợp:** direct ByteBuffer, arena, mapping hoặc native library.
7. **Đặt ownership:** owner, borrower, writer, lease, close/return.
8. **Định nghĩa đồng thời:** vùng ghi, reader, barrier, completion, scope đa luồng.
9. **Thiết kế cleanup khi lỗi:** try-with-resources/finally, timeout, hủy tác vụ, shutdown.
10. **Đặt ngân sách:** heap, direct/native, pool, container và khoảng dự phòng.
11. **Kiểm thử giới hạn:** overflow, stale view, alias, leak, double-release.
12. **Benchmark tổng thể:** latency, throughput, heap, RSS, direct pool, GC và CPU.
13. **Giám sát production:** số lease, buffer age, native growth, queue backlog.
14. **Ghi lại điều kiện lựa chọn:** JDK/JVM, runtime, workload, số đo và khi nào phải benchmark lại.

Một thay đổi chỉ làm **heap used giảm** chưa chứng minh tổng tài nguyên giảm hoặc lỗi vòng đời đã được loại bỏ.

## 20. Những hiểu lầm thường gặp

### “Ngoài heap thì không cần GC”

Sai. Wrapper Java vẫn có thể được GC quản lý; direct buffer còn có cleanup gắn với vòng đời của object. Off-heap không làm GC biến mất khỏi ứng dụng.

### “-Xmx là giới hạn RAM của toàn tiến trình”

Sai. -Xmx là giới hạn Java heap; native allocations, stacks và mappings có thể bổ sung rất nhiều bộ nhớ.

### “ByteBuffer.clear() giải phóng native memory”

Sai. Nó chỉ thay đổi trạng thái position/limit của buffer.

### “Trong Java 17, cứ gọi directBuffer.close() là được”

Sai. ByteBuffer Java 17 không có close() chuẩn công khai cho việc free direct backing ngay lập tức.

### “Slice hoặc duplicate là bản sao độc lập”

Sai. Chúng chia sẻ backing bytes. Cần snapshot/copy thật nếu muốn quyền sở hữu độc lập.

### “Read-only view là ảnh chụp bất biến”

Sai. Một writer khác vẫn có thể sửa backing; view phản ánh thay đổi.

### “FFM shared arena giải quyết đồng thời”

Sai. Shared arena không tự biến ghi vào cùng offset thành atomic hoặc cho phép close khi worker chưa xong.

### “Một memory address cho biết ai được free”

Sai. Địa chỉ không mang ownership, allocator, size, alignment hay thời hạn dùng.

### “Off-heap luôn zero-copy và luôn nhanh”

Sai. Có thể giảm một bản sao cụ thể nhưng phát sinh chi phí setup, copy khác, quản lý vòng đời và băng thông.

### “Buffer pool không thể gây memory leak”

Sai. Pool có thể giữ lượng RAM đỉnh quá lâu hoặc borrower có thể không bao giờ return block.

## 21. Bài tập vận dụng

### Bài 1. Phân loại bộ nhớ

Một ứng dụng có **byte[] payload**, **ByteBuffer.allocateDirect(64 * 1024)** và vùng **Arena.ofConfined().allocate(...)**.

**Câu hỏi:** Payload nào thuộc Java heap? Vùng nào có close tường minh?

**Gợi ý:** byte[] thuộc heap; direct buffer dùng backing native với cleanup theo runtime; confined arena có thể đóng tường minh.

### Bài 2. Tính dung lượng dữ liệu

Hai cột **x** và **velocity**, mỗi cột có 2.000.000 giá trị float32.

**Đáp án:** \(2\times2.000.000\times4=16.000.000\) byte, khoảng **16 MB**, chưa tính overhead.

### Bài 3. clear() có xóa dữ liệu không?

~~~java
ByteBuffer b = ByteBuffer.allocateDirect(1024);
b.putInt(0, 42);
b.clear();
~~~

**Đáp án:** Không. clear chỉ đặt lại position/limit, không xóa byte hoặc free native backing.

### Bài 4. Byte order

Một file ghi int32 theo **little-endian**, còn ByteBuffer dùng thứ tự mặc định.

**Gợi ý:** Mặc định BIG_ENDIAN, phải đặt **ByteOrder.LITTLE_ENDIAN** theo schema trước khi đọc.

### Bài 5. Vòng đời slice

Một hàm gửi slice của direct buffer vào queue bất đồng bộ rồi trả về.

**Câu hỏi:** Hết hàm có đồng nghĩa không còn người dùng vùng nhớ không?

**Gợi ý:** Không. Worker trong queue có thể tiếp tục giữ view; vùng backing cần sống đủ lâu.

### Bài 6. Arena và worker

Một segment thuộc **Arena.ofConfined()** được gửi cho worker khác sau khi chủ sở hữu rời khỏi try-with-resources.

**Câu hỏi:** Hợp đồng nào bị vi phạm?

**Gợi ý:** Confined scope có giới hạn luồng; sau close segment không còn hợp lệ. Cần chọn scope thích hợp và chờ worker hoàn tất trước close.

### Bài 7. Chọn arena hay pool

Hệ thống A tạo nhiều vùng tạm cùng hết hạn theo request. Hệ thống B dùng nhiều buffer bằng nhau lặp lại suốt ngày.

**Gợi ý:** Arena theo request cho A; pool giới hạn có lease/return cho B khi đo cho thấy tái sử dụng đáng giá.

### Bài 8. Use-after-return

Batch A trả block về pool nhưng vẫn còn worker giữ slice; Batch B lấy lại block và ghi đè.

**Gợi ý:** Đây là use-after-return/stale view. Chỉ return sau mọi borrower xong, hoặc copy/retain có kiểm soát.

### Bài 9. -Xmx và direct memory

Một JVM có **-Xmx512m** và còn cấp phát native buffers lớn.

**Câu hỏi:** Tổng bộ nhớ tiến trình có bị giới hạn bằng 512 MiB không?

**Đáp án:** Không. -Xmx không giới hạn mọi native memory hoặc RSS.

### Bài 10. Điều tra RSS tăng

Heap sau GC ổn định, nhưng RSS và direct pool capacity tăng cùng số batch treo.

**Gợi ý:** Kiểm tra queue, view, lease, số buffer đang giữ, pool retention, direct pool metrics và NMT/OS data.

### Bài 11. Native pointer và quyền free

Một thư viện native trả con trỏ cùng kích thước vùng nhớ nhưng không tài liệu hóa ownership.

**Câu hỏi:** Java có nên tự gọi free lên con trỏ không?

**Đáp án:** Không khi chưa có hợp đồng allocator/release rõ ràng. Phải xác nhận owner và hàm release đúng.

### Bài 12. Duplicate và đồng thời

Hai worker dùng hai ByteBuffer duplicate của cùng buffer, đều ghi offset 0.

**Gợi ý:** Duplicate chỉ tách position/limit, không tách backing. Cần phân vùng ghi hoặc đồng bộ.

### Bài 13. Memory mapping

FileChannel.map tạo MappedByteBuffer; ứng dụng gọi channel.close().

**Câu hỏi:** Mapping chắc chắn đã unmap ngay chưa?

**Đáp án:** Chưa. Đóng FileChannel không tương đương unmap tường minh của MappedByteBuffer trong Java 17.

### Bài 14. ECS và stale handle

Một entity chuyển archetype, chunk cũ được tái sử dụng, nhưng một system còn giữ offset tới component cũ.

**Gợi ý:** Có thể đọc nhầm dữ liệu mới hoặc vùng không hợp lệ; dùng ID/generation và duy trì mapping, không giữ offset vật lý cũ lâu dài.

### Bài 15. Zero-copy có thật không?

Một pipeline chuyển byte[] sang direct ByteBuffer, rồi deserialize thành object Java và serialize lại khi trả kết quả.

**Gợi ý:** Không thể gọi cả pipeline zero-copy. Cần vẽ đường dữ liệu và xác định cụ thể bản sao nào được tránh.

### Bài 16. Khi nào không nên dùng off-heap?

Endpoint xử lý vài trăm byte mỗi request; thời gian chủ yếu chờ database.

**Gợi ý:** Chưa có căn cứ đổi sang native memory. byte[] đơn giản thường hợp lý; cần tối ưu nút thắt đã đo.

### Bài 17. Đo hiệu năng công bằng

Nhóm báo “giảm 30% heap” sau khi chuyển sang direct buffers.

**Câu hỏi:** Cần đo thêm gì?

**Gợi ý:** RSS, native allocations, direct pool, GC pause, latency, throughput, bộ nhớ đỉnh, số copy, lease retention và lỗi khi tải cao.

### Bài 18. Snapshot khi nhiều worker ghi

MovementSystem ghi Position theo chunk trong buffer native; Renderer đọc cả tập song song.

**Gợi ý:** Worker ghi không chồng nhau chưa đủ tạo snapshot. Dùng barrier hoặc double buffering, chỉ công bố khi toàn pha hoàn tất, release sau khi readers đã xong.

## Tổng kết

**On-heap** và **off-heap** khác nhau chủ yếu về **cơ chế cấp phát, vòng đời và trách nhiệm giải phóng**, chứ không chỉ là vị trí byte. Mảng Java được GC quản lý; direct ByteBuffer có backing native nhưng không cung cấp close công khai tiêu chuẩn trong JDK 17; FFM Arena trên JDK phù hợp có thể thu hồi native memory bằng một scope tường minh; JNI, mapping và pool lại có những giao thức riêng.

**Owner phải xác định ai cấp phát, ai đọc/ghi, view nào còn sống, khi nào mọi borrower hoàn tất và ai release.** Một buffer native không tự giải quyết thread safety, snapshot, transaction hoặc tính bền vững của tệp. Đóng quá sớm có thể tạo use-after-free/use-after-return, trong khi quên release có thể gây leak và tăng RSS dù heap vẫn ổn định.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy bắt đầu từ hợp đồng dữ liệu và mẫu truy cập. Tối ưu SoA/ECS/chunk, batching hoặc SIMD ở nơi có lợi, rồi mới chọn heap, direct buffer, arena hoặc native interop theo nhu cầu cụ thể. **Giữ trách nhiệm giải phóng dễ kiểm chứng, đo cả heap lẫn native/RSS, và chỉ giữ tối ưu khi hiệu năng đầu-cuối tốt hơn mà tính đúng đắn không suy giảm.**
