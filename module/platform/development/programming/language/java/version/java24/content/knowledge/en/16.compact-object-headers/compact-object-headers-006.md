# Thiết kế phép đo footprint và nhận diện giới hạn tương thích

> **Chương:** Object header nhỏ gọn · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học tập trung vào cách **đo có đối chứng mức tiết kiệm heap thực tế** của *Compact Object Headers* (COH), phân biệt kích thước header với kích thước instance sau căn chỉnh, và phát hiện các trường hợp tương thích cần kiểm chứng khi nâng cấp JDK. Nội dung lấy Java 24 làm điểm xuất phát lịch sử nhưng ưu tiên **trạng thái đang áp dụng trên JDK 25–27**, tránh chỉ dẫn về cờ VM cũ đã lỗi thời.

## 1. Các mốc JDK phải phân biệt trước khi đo

Compact Object Headers là một thay đổi **layout của đối tượng trong HotSpot JVM**, không phải kiểu dữ liệu hay cú pháp Java mới. Ba mốc phát hành ảnh hưởng trực tiếp đến thiết kế thí nghiệm:

| JDK | JEP và trạng thái | Mặc định của HotSpot | Thiết lập để thử compact headers |
| --- | --- | --- | --- |
| **24** | [JEP 450 — Experimental](https://openjdk.org/jeps/450) | **Tắt** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **25–26** | [JEP 519 — Product feature](https://openjdk.org/jeps/519) | **Tắt** | `-XX:+UseCompactObjectHeaders` |
| **27** | [JEP 534 — Enabled by Default](https://openjdk.org/jeps/534) | **Bật** | Không cần cờ; có thể thử tắt bằng `-XX:-UseCompactObjectHeaders` |

**Tại ngày 29/11/2026**, JDK 27 đã phát hành và bật compact headers mặc định. Oracle [release notes JDK 27](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) còn cho biết cờ **`-XX:-UseCompactObjectHeaders` dự kiến được deprecated và loại bỏ trong một release tương lai**. Vì vậy, việc tắt compact headers chỉ nên xem là **phép đối chứng có giới hạn vòng đời** hoặc biện pháp tương thích tạm thời, không phải định hướng duy trì vĩnh viễn.

JDK 24 là bản **non-LTS** và `UnlockExperimentalVMOptions` chỉ cần khi đang **tái hiện Java 24**. Trên JDK 25 LTS, tính năng là product option (không phải incubator/preview), nhưng **chưa bật mặc định**. Không sao chép công thức bật/tắt giữa các phiên bản mà không kiểm tra JVM thực tế.

> **Phân biệt:** JEP 450/JEP 519/JEP 534 nói về **header của object trên Java heap**. Nó không đồng nghĩa với AOT Class Loading & Linking, giảm native memory, giảm metadata `Metaspace`, nén JAR, `jlink` hay các thay đổi API như Stream Gatherers và Class-File API.

## 2. Header giảm từ 12 xuống 8 byte: không có nghĩa mỗi object tiết kiệm đúng 4 byte

Ở cấu hình HotSpot 64-bit thông thường trước compact headers, object header gồm:

- **Mark word 8 byte**, giữ thông tin như identity hash, trạng thái khóa, tuổi đối tượng và các bit phục vụ GC.
- **Compressed class pointer (klass word) 4 byte**, chỉ tới metadata về class.

Tổng cộng **12 byte (96 bit)**; với cấu hình class pointer không nén ở các JDK cũ, header có thể là **16 byte (128 bit)**. Compact headers kết hợp mark word và class pointer nén chặt hơn thành **một word 8 byte (64 bit)**. Class pointer được biểu diễn bằng **22 bit**; identity hash, các bit lock/age và cơ chế GC được bố trí lại. Java-level `hashCode`, `System.identityHashCode` và `synchronized` vẫn cần giữ **hợp đồng chức năng** của chúng.

```text
HotSpot truyền thống (64-bit, compressed class pointer)
+---------------------------+----------------------+-----------+
| Mark word: 8 bytes        | Klass word: 4 bytes  | Fields... |
+---------------------------+----------------------+-----------+
                    Header = 12 bytes

HotSpot compact object headers
+----------------------------------------------------+-----------+
| One compact header word: 8 bytes                   | Fields... |
| (klass ID + identity hash + lock/GC metadata)      |           |
+----------------------------------------------------+-----------+
                    Header = 8 bytes
```

**Điểm quan trọng nhất khi đo:** Kích thước cấp phát của một object được **làm tròn theo `ObjectAlignmentInBytes`** (thường 8 byte). Công thức khái niệm:

```text
instanceSize = roundUp(headerBytes + fieldBytes + internalPadding,
                       objectAlignment)
```

Vì `fieldBytes` còn bị chi phối bởi thứ tự/trộn field, căn chỉnh từng loại, kế thừa và quyết định layout của VM, công thức chỉ là mô hình tư duy. **Luôn lấy số đo từ JVM/JOL cho lớp thực**, không chỉ tự cộng các trường.

### 2.1. Bốn trường hợp cho kết quả rất khác nhau

Giả định **HotSpot 64-bit**, **8-byte object alignment**, compressed class pointers/references theo cấu hình phổ biến. Các con số dưới đây là **minh họa lý thuyết**, không phải kết quả đã đo trên máy hiện tại:

| Loại object | Kích thước truyền thống | Compact headers | Thay đổi | Vì sao |
| --- | ---: | ---: | ---: | --- |
| `new Object()` | 16 B | 8 B | **−8 B** | Cả hai đều căn chỉnh bội số 8 |
| `OneInt { int x; }` | 16 B | 16 B | **0 B** | Header giảm nhưng bù lại bằng padding |
| `Pair { int x; int y; }` | 24 B | 16 B | **−8 B** | 12+8 làm tròn 24; 8+8 bằng 16 |
| `new int[3]` | 32 B | 24 B | **−8 B** | Array có cả trường length và alignment |

Các con số này thể hiện rõ: **giảm header 4 byte không đồng nghĩa kích thước object giảm 4 byte**. Với alignment 8 byte, một instance thường giảm 0 hoặc 8 byte; loại object và cách bố trí field quyết định kết quả. Mảng lớn có thể giảm vài byte **mỗi mảng**, chứ không phải 4 byte **mỗi phần tử**.

### 2.2. Heap có nhiều object nhỏ hưởng lợi hơn dữ liệu dạng mảng lớn

- **Nhiều triệu instance nhỏ**: ví dụ node đồ thị, entry trong cache, AST, box số hoặc DTO — phần header chiếm tỉ trọng lớn, vì vậy tiềm năng tiết kiệm đáng kể.
- **Mảng `byte[]`/`int[]` rất lớn**: phần dữ liệu áp đảo header; lợi ích từ việc giảm header của mảng thường không đáng kể so với tổng dung lượng.
- **Ứng dụng chủ yếu dùng direct `ByteBuffer`/off-heap/native memory**: compact headers không trực tiếp giảm những vùng bộ nhớ ngoài Java heap.
- **Ứng dụng ít object sống nhưng tạo nhiều object tạm**: có thể cải thiện traffic phân bổ và GC, nhưng **live heap footprint** có thể không thay đổi rõ; phải xem cả allocation rate.
- **Tập lớn các object có field layout vừa chạm alignment boundary**: có thể giảm **0 B/instance** dù header thực sự đã nhỏ hơn.

Do đó mục tiêu của thí nghiệm là đo **thực tế bao nhiêu byte còn sống**, không đưa ra cam kết “giảm 20% heap” cho mọi ứng dụng. Các số liệu trong JEP là benchmark tham khảo, không phải kết quả bắt buộc của service riêng.

## 3. Xác định VM và flag thực trước khi thử nghiệm

Phạm vi thiết kế của JEP là **HotSpot 64-bit**. Các vendor/JVM không phải HotSpot, bản build cá biệt hoặc môi trường khác có thể có flag/layout khác. Trước mỗi lần chạy phải xác nhận:

```text
java -version
java -XX:+PrintFlagsFinal -version
```

Trong output `PrintFlagsFinal`, tìm những flag như:

```text
UseCompactObjectHeaders
ObjectAlignmentInBytes
UseCompressedOops
UseG1GC / UseZGC / UseParallelGC (tùy cấu hình)
MaxHeapSize
```

Trên Linux/macOS có thể lọc:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseCompactObjectHeaders|ObjectAlignmentInBytes|UseCompressedOops'
```

Trên Windows PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseCompactObjectHeaders|ObjectAlignmentInBytes|UseCompressedOops'
```

Lưu lại **`java.home`, `java.vm.name`, `java.runtime.version`, vendor/build, OS/architecture, GC, alignment và heap options**. Đừng mặc định vì đang dùng Java 27 mà **mọi bản JVM** đều có cùng internal layout; xác nhận HotSpot và giá trị flag từ **tiến trình thật**. Với ứng dụng đang chạy, có thể dùng:

```text
jcmd <PID> VM.version
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

`<PID>` là ID tiến trình Java; thay bằng giá trị thực. `VM.flags -all` in các cờ của JVM đích và hữu ích hơn việc xem shell ở máy khác. Không bật/tắt compact headers bằng cách sửa flag **trên một heap đang chạy**: đây là lựa chọn layout của **lần khởi động JVM**, phải **restart** trong cấu hình đối chứng.

### Những flag cũ không nên khuyên dùng nữa

Trong **JDK 27**, `UseCompressedClassPointers` đã trở thành **obsolete**: Oracle ghi rằng JVM sẽ **bỏ qua** option `-XX:+UseCompressedClassPointers` hoặc `-XX:-UseCompressedClassPointers` và cảnh báo rằng hỗ trợ đã bị gỡ. Class pointers luôn được nén theo thiết kế HotSpot hiện hành. **Không hướng dẫn bật `UseCompressedClassPointers` làm bước bắt buộc trên JDK 27.**

Ngược lại, `UseCompressedOops` điều khiển **tham chiếu đối tượng trên heap** (oop), khác compressed **class pointer** trong header. Nó vẫn là một yếu tố đo quan trọng: thay đổi `UseCompressedOops` có thể làm đổi kích thước trường reference và mảng references. Khi chỉ nghiên cứu compact headers, **giữ nguyên `UseCompressedOops` và `ObjectAlignmentInBytes` giữa hai lần chạy**.

Nguồn: [Oracle JDK 27 Release Notes — UseCompressedClassPointers obsolete](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Oracle Java Command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 4. Thiết kế A/B phải cô lập một biến duy nhất

Mục tiêu: đo tác động của **compact headers bật/tắt trên cùng một bản JDK**, không vô tình đo thay đổi GC, JIT, class library, CDS, container CPU hoặc bản vendor.

### 4.1. Ba tầng thí nghiệm

| Tầng | Câu hỏi cần trả lời | Công cụ/metric phù hợp |
| --- | --- | --- |
| **A — Layout từng instance** | Một `Pair`, `OneInt`, mảng thực tế chiếm bao nhiêu byte? | **JOL** `ClassLayout` hoặc `Instrumentation.getObjectSize` theo đúng JVM |
| **B — Live heap / class mix** | Có bao nhiêu instance sống, tổng shallow bytes thay đổi bao nhiêu? | `jcmd GC.class_histogram`, `GC.heap_info`, heap dump + analyzer, heap used after GC |
| **C — Workload thực/operational** | Throughput, p95/p99, GC, RSS, CPU, startup có cải thiện không? | GC unified logs, JFR, JMH cho microbench, load tests, OS/container metrics |

Tầng A khẳng định cơ chế; tầng B cho thấy **thành phần nào** tiết kiệm bộ nhớ; tầng C mới giúp quyết định **triển khai sản xuất**. Không lấy kết quả một JOL object rồi suy ra heap giảm đúng theo phần trăm đó.

### 4.2. Nhóm đối chứng theo đúng JDK

| Môi trường | Baseline **tắt COH** | Treatment **bật COH** |
| --- | --- | --- |
| **JDK 24** (chỉ tái hiện) | Không thêm cờ | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **JDK 25 hoặc 26** | Mặc định, hoặc `-XX:-UseCompactObjectHeaders` | `-XX:+UseCompactObjectHeaders` |
| **JDK 27** (nên dùng cho nghiên cứu hành vi mới) | `-XX:-UseCompactObjectHeaders` | **Mặc định**, hoặc `-XX:+UseCompactObjectHeaders` |

Đây là các **cặp chạy riêng trên cùng JDK**. Không so mặc định JDK 24 với mặc định JDK 27 rồi quy toàn bộ chênh lệch cho headers: qua các release, G1, compiler, CDS và hàng loạt thành phần JVM cũng thay đổi.

Trong môi trường 2026, **JDK 25 LTS hoặc JDK 27 còn được cập nhật** thích hợp hơn JDK 24 non-LTS. Nếu nghiên cứu phải bám production JDK 25, so sánh A/B **trên JDK 25**; nếu đánh giá nâng lên 27, chạy **cả cặp A/B của JDK 27** trước khi so xuyên phiên bản.

### 4.3. Giữ nguyên các biến gây nhiễu

- **Cùng binary JDK vendor/build và CPU/OS**; không so giữa container x86_64/arm64 hoặc giữa hai node có RAM/CPU quotas khác nhau.
- **Cùng `-Xms`/`-Xmx`, GC, alignment, compressed oops, container limits**. Không giảm `-Xmx` trong phiên bật COH nếu bài toán đang kiểm tra tác động thuần của layout.
- **Cùng classpath/module path, instrumentation agents, app version, data set**, số thread và tỷ lệ request.
- **Cùng warm-up và thời lượng đo**, không lấy 1 lần startup làm bằng chứng throughput; ghi median, p95/p99 và variance qua nhiều lần chạy.
- **Cùng chính sách CDS/AOT** cho phép đo footprint. JDK 24 Oracle không mặc định đóng gói CDS archives cho COH, trong khi JDK 27 có archives theo layout; cần đọc logs để tránh nhầm **chi phí khởi động CDS** với thay đổi header.
- **Không bật profiling nặng chỉ ở một nhánh.** Nếu dùng histogram/heap dump, thực hiện đối xứng và ưu tiên môi trường staging vì một số lệnh chẩn đoán có thể kích hoạt GC lớn.

```mermaid
flowchart TD
    A["Chọn đúng JDK vendor/build và workload"] --> B["A: COH off"]
    A --> C["B: COH on"]
    B --> D["Đo layout JOL, histogram, live heap"]
    C --> D
    D --> E["Load test có warm-up và nhiều lượt"]
    E --> F["Đo GC, CPU, RSS, p95/p99 và class count"]
    F --> G{"Có lợi ích ổn định và không hồi quy?"}
    G -- "Có" --> H["Canary theo nhóm máy, tiếp tục giám sát"]
    G -- "Không" --> I["Điều tra layout, GC, agents hoặc giữ baseline"]
```

## 5. Ví dụ đo được: giữ lại một triệu `Pair` và đọc histogram

Một phép thử dễ lặp lại là tạo **N instance cùng class**, giữ chúng sống và dùng `jcmd` đo số byte shallow tương ứng. Ví dụ sau chỉ dùng **Java API chuẩn**, không phụ thuộc flag JVM cụ thể.

Tạo file `FootprintProbe.java`:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;

public class FootprintProbe {
    static final class Pair {
        final int x;
        final int y;

        Pair(int x) {
            this.x = x;
            this.y = x ^ 0x5a5a5a5a;
        }
    }

    // Root mạnh, giữ toàn bộ Pair[] và các Pair sống cho tới khi thoát.
    static volatile Pair[] retained;

    public static void main(String[] args) throws Exception {
        int count = args.length == 0 ? 1_000_000 : Integer.parseInt(args[0]);
        if (count < 0) {
            throw new IllegalArgumentException("count phải >= 0");
        }

        Pair[] values = new Pair[count];
        for (int i = 0; i < values.length; i++) {
            values[i] = new Pair(i);
        }
        retained = values;

        System.out.println("PID = " + ProcessHandle.current().pid());
        System.out.println("Retained Pair instances = " + count);
        System.out.println("Ấn Enter để kết thúc sau khi chạy jcmd...");
        new BufferedReader(new InputStreamReader(System.in)).readLine();

        // Tham chiếu vẫn hữu dụng sau điểm quan sát, tránh tối ưu bỏ workload.
        System.out.println("Count = " + retained.length);
    }
}
```

Biên dịch **một lần** trên JDK đã chọn:

```text
javac FootprintProbe.java
```

### 5.1. Chạy cặp đối chứng trên JDK 27

Trong **terminal A**, chạy baseline theo layout cũ:

```text
java -Xms256m -Xmx256m -XX:-UseCompactObjectHeaders FootprintProbe 1000000
```

Trong **terminal B**, thay số PID bằng giá trị chương trình vừa in:

```text
jcmd <PID> VM.flags -all
jcmd <PID> GC.class_histogram
jcmd <PID> GC.heap_info
```

Lưu histogram ra file theo cách phù hợp OS, ghi lại dòng chứa `FootprintProbe$Pair` với **`#instances`, `#bytes`**. Sau đó bấm Enter để kết thúc baseline.

Lặp lại với **COH bật** (mặc định JDK 27) dưới cùng lượng dữ liệu:

```text
java -Xms256m -Xmx256m -XX:+UseCompactObjectHeaders FootprintProbe 1000000
```

Đọc lại histogram và các cờ. Trên **JDK 25/26**, dùng cặp `-XX:-UseCompactObjectHeaders` / `-XX:+UseCompactObjectHeaders` tương tự. Trên **JDK 24**, trường hợp bật phải có thêm `-XX:+UnlockExperimentalVMOptions`.

**Mốc kỳ vọng, chưa phải số đo thực:** Với `Pair` gồm hai `int` và alignment 8 byte như ví dụ, mỗi instance có thể chiếm **24 byte** trong layout truyền thống và **16 byte** trong compact layout. Nếu `#instances` thực là 1.000.000, chênh lệch **shallow bytes của class `Pair`** có thể xấp xỉ **8.000.000 byte** (≈7,63 MiB). Còn `Pair[]` chứa một triệu reference, các object JVM khác, GC và sự khác biệt alignment làm **tổng heap** có giá trị khác con số trên.

### 5.2. Đọc đúng kết quả `GC.class_histogram`

Ví dụ **giả định** hai dòng sau, không phải log máy đang chạy:

```text
Baseline:  1000000  24000000  FootprintProbe$Pair
Compact:   1000000  16000000  FootprintProbe$Pair
```

Tính:

```text
avgShallowBytes = classBytes / classInstanceCount

baselineAvg = 24 B/Pair
compactAvg  = 16 B/Pair
savedTotal  = 8,000,000 B cho lớp Pair này
savedRatio  = (24 - 16) / 24 = 33.33% cho shallow bytes của Pair
```

**33,33% ở đây chỉ đúng với shallow footprint của class `Pair`**, không phải phần trăm giảm của **toàn bộ Java heap**, tổng process RSS hay chi phí một request.

`GC.class_histogram` có overhead cao và theo cấu hình thường thu thập thông tin sau một GC; nó có thể làm gián đoạn chương trình và thay đổi live set. **Không thực hiện liên tục trên production** chỉ để theo dõi footprint. Với service thật, ưu tiên JFR/GC logs cho quan sát dài hạn, chỉ dùng histogram/heap dump khi có lý do điều tra cụ thể và đã đánh giá tác động.

Nguồn: [Oracle jcmd JDK 27 — `GC.class_histogram`, `GC.heap_info`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle Diagnostic Tools JDK 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html).

## 6. Đọc layout bằng OpenJDK JOL và phân biệt các loại kích thước

[**Java Object Layout (JOL)**](https://openjdk.org/projects/code-tools/jol/) là công cụ của OpenJDK phân tích layout object, field offsets, alignment và đồ thị tham chiếu. Đây là công cụ tiện cho câu hỏi “tại sao một kiểu giảm 0 B còn kiểu khác giảm 8 B?”.

Ví dụ sau yêu cầu thêm thư viện **`org.openjdk.jol:jol-core`** phiên bản tương thích với JDK đang dùng. **Không dùng mã dưới đây như Java thuần không cần dependency.**

```java
import org.openjdk.jol.info.ClassLayout;

public class LayoutProbe {
    static class OneInt {
        int value;
    }

    static class Pair {
        int first;
        int second;
    }

    public static void main(String[] args) {
        System.out.println(ClassLayout.parseInstance(new Object()).toPrintable());
        System.out.println(ClassLayout.parseInstance(new OneInt()).toPrintable());
        System.out.println(ClassLayout.parseInstance(new Pair()).toPrintable());
        System.out.println(ClassLayout.parseInstance(new int[3]).toPrintable());
    }
}
```

Dùng **cùng JOL version**, nhưng chạy hai JVM với `UseCompactObjectHeaders` off/on. Đối chiếu:

- **Header fields và offsets**: có riêng mark + klass word hay một compact header.
- **Instance size**: có vượt alignment boundary không.
- **Internal/external padding**: vì sao giảm header không luôn kéo theo giảm instance.
- **Class/array layout**: mảng có length; record, inheritance và field packing có thể khó diễn giải hơn một class thường.

**Cảnh báo độ tin cậy:** JOL dựa vào các cơ chế nội bộ như Unsafe/JVMTI/Serviceability Agent; phiên bản quá cũ có thể không hiểu chính xác layout mới, không hoạt động với một số `record` hoặc rơi về mô hình ước lượng. Khi JOL cảnh báo không thể lấy VM layout, phải cập nhật JOL hoặc bổ sung xác minh bằng `Instrumentation.getObjectSize` và histogram. Không biến output một công cụ đã lỗi thời thành số liệu “thực tế”.

### 6.1. Shallow size, retained size và heap used không đồng nghĩa

| Chỉ số | Nó đo cái gì? | Không cho biết trực tiếp |
| --- | --- | --- |
| **Shallow size** | Số byte của **riêng một object** gồm header, fields, padding | Dữ liệu trong các object mà nó tham chiếu |
| **Graph size** (ví dụ JOL `GraphLayout`) | Tổng các object có thể duyệt tới từ một root theo cách của công cụ | Không đồng nghĩa retained size trong dominator tree của GC |
| **Retained size** (heap dump analyzer) | Dung lượng object sẽ không còn reachable nếu loại bỏ một object/root theo đồ thị heap | Không cộng được vô điều kiện nếu các retained sets chồng lấn |
| **Live heap used** | Heap đang chiếm bởi các object còn sống tại điểm đo/chu kỳ GC | Tổng RSS hoặc native memory |
| **Committed heap** | Vùng bộ nhớ VM đã commit cho Java heap | Chỉ số live objects hiện tại |
| **Process RSS** | Bộ nhớ cư trú của cả tiến trình: heap + VM native + stacks + code + ... | Chỉ riêng overhead của object headers |

**Đặc biệt:** Giữ `-Xms = -Xmx` như ví dụ giúp ổn định điều kiện thí nghiệm, nhưng committed heap có thể giữ nguyên khi COH giúp giảm **live object bytes**. Vì vậy, “`RSS` không giảm” **chưa chứng minh** compact headers vô ích. Muốn đánh giá mức dùng RAM thực khi chạy dịch vụ, thực hiện thêm một giai đoạn riêng với cấu hình heap/container production và xem RSS, GC, workload, mức commit trên thời gian đủ dài.

### 6.2. Heap dump và JFR bổ sung điều gì?

- `jcmd <PID> GC.heap_dump filename=...` tạo heap dump để phân tích graph, dominators và đường giữ object. Lệnh có chi phí cao, có thể gây GC lớn và chứa **thông tin nhạy cảm** từ dữ liệu ứng dụng; giới hạn quyền truy cập/xóa khi hết cần.
- **JFR** ghi allocation samples, GC, heap statistics và CPU để xem các lớp nào **tạo nhiều object**, ngay cả khi phần lớn object đã chết trước thời điểm histogram. Chọn template `profile` khi cần, đo overhead.
- **GC unified logging** giúp đo pauses, frequency, heap usage trước/sau GC và allocation pressure; cấu hình log giống nhau cho A/B.

Ví dụ cho một service test:

```bash
java -Xms1g -Xmx1g \
  -XX:+UseCompactObjectHeaders \
  -Xlog:gc*:file=gc-compact.log:time,uptime,level,tags \
  -XX:StartFlightRecording=filename=compact.jfr,settings=profile,dumponexit=true \
  -jar service.jar
```

Lần đối chứng chạy với `-XX:-UseCompactObjectHeaders` trên **cùng JDK**, thay tên log/JFR output riêng. Các phép đo JFR/GC logs cho cả hai phía phải có **cùng cấu hình**. Nếu service chạy trong container, thêm số liệu `memory.current`/RSS/cgroup limits, latency và throughput từ hệ thống giám sát.

Nguồn: [Oracle JDK 27 Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html), [Oracle JDK 27 Troubleshooting Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html).

## 7. Báo cáo phép đo nên có những cột nào?

Một báo cáo có khả năng tái hiện phải lưu **cả thông tin cấu hình lẫn kết quả**, thay vì chỉ ghi “compact tốt hơn 15%”.

| Nhóm | Cột tối thiểu | Lý do |
| --- | --- | --- |
| **Định danh** | JDK vendor/build/update, OS/arch, commit ứng dụng, workload ID | Chắc chắn cùng binary và đầu vào |
| **VM** | `UseCompactObjectHeaders`, `ObjectAlignmentInBytes`, `UseCompressedOops`, GC, `Xms/Xmx` | Cô lập các thay đổi layout/heap |
| **Định dạng dữ liệu** | Số lượng object theo class, chiều dài arrays, tỉ lệ small/large objects | Giải thích mức tiết kiệm tiềm năng |
| **Footprint** | JOL instance bytes, histogram shallow bytes/class, live heap after GC | Phân biệt mức instance và live set |
| **Hiệu năng** | Throughput, CPU, GC count/pause, p50/p95/p99 latency | Xác nhận không tạo hồi quy |
| **Hệ thống** | RSS/committed heap, cgroup memory, số threads, native memory | Không bỏ qua vùng nhớ ngoài heap |
| **Tính ổn định** | Số lượt đo, median/variance, lỗi/hết bộ nhớ, log hỗ trợ | Tránh quyết định từ một lượt run |
| **Tương thích** | GC, CDS/AOT, JFR/profiler, JNI/agents, dynamic class loading | Đánh giá rủi ro khi canary |

### 7.1. Cách tính phần trăm không gây hiểu nhầm

```text
savingBytes = baselineBytes - compactBytes
savingPercent = 100 * savingBytes / baselineBytes
```

Bắt buộc ghi **metric name** ngay sau phép tính: ví dụ “**live heap after GC giảm 12%**” hoặc “**shallow bytes của Pair giảm 33%**”. Không viết trống “bộ nhớ giảm 33%” nếu số chỉ đến từ một kiểu object. Đối với latency, thêm **độ phân tán**, chẳng hạn median qua ≥5 lần chạy độc lập và p95/p99 tại tải cố định.

### 7.2. Không chỉ xem footprint khi quyết định rollout

Một thay đổi có thể giảm live heap nhưng tăng CPU ở đoạn khóa tranh chấp hoặc làm khác chi phí khởi động CDS. Cần đánh giá **đồng thời**:

- Giảm heap sau GC và tần suất GC, giảm allocation pressure khi workload object-heavy.
- Throughput/CPU trên số vCPU cố định, p95/p99 latency, và ảnh hưởng nếu chạm memory/cgroup limit.
- Thời gian startup với đúng CDS/AOT mode, cache archive và lớp ứng dụng.
- Tính đúng nghiệp vụ dưới tải cao và khi nhiều thread cùng monitor/identity hash.
- Tính ổn định của các agent, profiler, JNI libraries và runtime extensions đã cài.

Với mảng dữ liệu lớn, đừng cố tìm mức giảm live heap tương đương workload nhiều triệu node: bản chất đối tượng khác nhau.

## 8. Ma trận giới hạn tương thích hiện hành

Compact headers **không đổi Java language semantics hoặc class-file major version**. Mã Java bình thường gọi `equals`, `hashCode`, `System.identityHashCode`, `synchronized`, reflection và serialization theo các hợp đồng công khai. Rủi ro chủ yếu ở phần mềm **suy đoán/đọc trực tiếp header nội bộ**, cấu hình VM đặc biệt hoặc lượng class vượt giới hạn.

| Trường hợp | Điều kiện cần lưu ý | Cách xác minh/giảm rủi ro |
| --- | --- | --- |
| **Số class tải vào JVM cực lớn** | Compact klass encoding 22 bit giới hạn khoảng **4 triệu distinct loaded classes** | Đo số loaded classes và class-loader churn; thử nghiệm hệ thống sinh class động số lượng cực lớn |
| **`UseCompressedClassPointers` cũ** | **Deprecated JDK 25**, **obsolete JDK 27**, VM bỏ qua option và báo warning | Xóa cờ cũ khỏi startup; không dùng nó làm công tắc COH |
| **`UseCompressedOops`** | Là cơ chế nén **object references**, không phải klass pointer; thay nó có thể đổi footprint | Giữ cố định cho A/B và kiểm tra heap/alignment |
| **Legacy stack locking / cấu hình khóa cũ** | COH dùng lightweight locking/monitor table; cơ chế lock cũ có thể xung đột và đã bị loại bỏ ở JDK mới | Không khuyến nghị `LockingMode=1` cũ; kiểm tra locking/`wait`/identity hash dưới contention |
| **JNI/JVMTI/profiler/agent** | Public APIs có hợp đồng, nhưng native code tự đọc mark word hoặc hard-code offset có thể sai | Dùng các phiên bản agent hỗ trợ JDK đích; kiểm thử startup, instrumentation, heap dumps và crash logs |
| **Unsafe và mã truy cập vùng nhớ object không công khai** | Giả định offset header/klass word 12/16 byte không còn đúng | Ngừng đọc/ghi header bằng raw addresses; dùng public API hoặc layout introspection đúng release |
| **JOL/công cụ đọc heap cũ** | Có thể không nhận diện compact layout hoặc báo ước lượng | Nâng JOL/profiler, đối chiếu histogram và JVM flags |
| **Garbage collector/VM architecture** | Hỗ trợ COH phụ thuộc VM/JDK/GC cụ thể; không suy từ việc flag có mặt | Khởi động test cùng GC production, xác nhận flag effective, chạy stress GC |
| **CDS/AOT archive** | Archive có thể phụ thuộc layout headers và VM flags | Xác nhận log về sử dụng archive; đo startup riêng, không tái sử dụng sai cấu hình |
| **Object alignment/field packing** | Có kiểu instance không giảm byte dù header nhỏ | Dùng JOL/histogram thay vì giả định “4 B × N” |
| **Binary data/native memory** | Native structs và direct buffers không trở thành nhỏ hơn | Đo heap và native/RSS độc lập |
| **JVM vendor khác HotSpot** | Compact layout và cờ là đặc tính HotSpot | Đọc tài liệu vendor; không coi cờ HotSpot là Java SE API |

### 8.1. Giới hạn khoảng bốn triệu loaded classes có thực sự đáng quan tâm?

Oracle [GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) cảnh báo khi compact headers bật, số **different loaded classes** có giới hạn khoảng **4 triệu**. Với đa số service số class thấp hơn rất nhiều; nhưng công cụ sinh bytecode, hệ thống plugin hoặc classloader tạo vô số lớp có thể tiến gần giới hạn.

Không dùng số class “đã load từ đầu tiến trình” làm **giá trị giống số classes còn tồn tại cùng lúc**. Theo dõi số class **đang loaded**, tốc độ class unloading, metaspace/loader churn và lỗi liên quan class metadata. Với ứng dụng sinh class linh hoạt, cần bài thử stress thực tế và kế hoạch thay thiết kế trước khi dựa vào cờ tắt COH mãi mãi, vì cờ tắt dự kiến bị loại bỏ về sau.

### 8.2. Hash code và khóa monitor: cần kiểm thử ngữ nghĩa, không xem bit layout là API

Compact header vẫn chứa thông tin phục vụ identity hash và locking. Ví dụ đúng theo Java API:

```java
final class Key {
    int value;
    Key(int value) { this.value = value; }
}

static int checkIdentityAndLock(Key key) {
    int before = System.identityHashCode(key);
    synchronized (key) {
        int during = System.identityHashCode(key);
        if (before != during) {
            throw new AssertionError("Identity hash thay đổi");
        }
        key.value++;
    }
    return before;
}
```

Kiểm tra này nhằm xác nhận **hợp đồng công khai** khi hash được yêu cầu trước/sau lock. Không phân tích “bit 37..” hay đoán object address bằng `identityHashCode`; identity hash **không phải địa chỉ bộ nhớ**.

**JEP 491** trong Java 24 giúp virtual threads không còn bị pin theo cách cũ khi chờ monitor thông thường; đây là cải tiến **khác** compact header. Nếu benchmark lock/virtual-thread trong một lần nâng Java 21 → 27 rồi thấy throughput thay đổi, không được tự quy mọi cải thiện cho COH.

### 8.3. CDS archive có thể làm lệch kết luận về startup

Oracle [release notes Java 24](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) nêu rằng **CDS archives dành cho COH không được đóng sẵn** trong một số bản Oracle JDK 24; việc sử dụng COH khi đó có thể đòi tạo archive phù hợp. Đây là bối cảnh **của JDK 24 thử nghiệm**, không phải khuyến nghị chung cho JDK 27.

Oracle [release notes JDK 27](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) mô tả CDS archives cho layout compact (`classes_coh.jsa`, `classes_nocoops_coh.jsa`) và lựa chọn thay thế khi tắt. Vì vậy, **đừng lặp lại hướng dẫn tạo archive JDK 24 như bắt buộc trên JDK 27**. Dùng log/startup test trên bản JVM thực để biết archive đang được sử dụng.

Nếu chỉ muốn cô lập shallow object size, có thể thử `-Xshare:off` **ở cả hai nhánh** cho phép đo layout nhỏ. Để đo **startup production**, phải quay lại đúng cấu hình CDS/AOT deployment và coi đó là bài đo riêng.

### 8.4. Tương thích bytecode và lưu trữ

Đây là **JVM runtime heap layout**, không phải encoding của file `.class`. Bật/tắt COH trên **cùng JDK** không đòi thay đổi API của ứng dụng hoặc tự động đổi bytecode. Nhưng khi **nâng JDK**, binary compatibility/class-file target vẫn chịu quy tắc riêng (ví dụ Java 24 class file major 68 và Java 27 major 71).

Định dạng Java serialization theo hợp đồng public, nội dung database và JSON không nên chứa “12-byte object header” để vận chuyển giữa JVMs. Nếu phần mềm hoặc test đã ghi trực tiếp bytes nội bộ của object vào network/off-heap như thể đó là định dạng ổn định, cần thay bằng format dữ liệu đã định nghĩa chính thức.

## 9. Quy trình chẩn đoán khi bản JDK mới làm footprint hoặc latency khác dự kiến

```mermaid
flowchart TD
    A["JDK 27 triển khai, footprint/latency thay đổi"] --> B["Xác nhận JVM flags, GC, heap và workload"]
    B --> C{"Có nhiều small objects trong live heap?"}
    C -- "Không" --> D["Phân tích arrays, direct/native memory, GC và cgroup"]
    C -- "Có" --> E["JOL + histogram: savings theo class"]
    E --> F{"A/B same JDK chỉ đổi UseCompactObjectHeaders"}
    F -- "Khác biệt tích cực" --> G["Kiểm tra p95/p99, CPU, GC, agents, startup"]
    F -- "Không rõ lợi ích" --> H["Kiểm tra alignment, object mix, compressed oops và profiling"]
    G --> I["Canary và giám sát trước rollout"]
    H --> J["Ưu tiên tìm bottleneck thực, không tối ưu đoán mò"]
```

| Triệu chứng | Kiểm tra đầu tiên | Phân biệt |
| --- | --- | --- |
| JDK 27 dùng compact mặc định mà heap gần như không nhỏ | Histogram class mix, field alignment, nhiều mảng lớn | Có thể tiết kiệm 0 B cho nhiều kiểu object hoặc phần header không chi phối |
| RSS không giảm trong test với `-Xms=-Xmx` | Live heap after GC, heap committed, native memory | RSS/committed và live object size không cùng metric |
| Một loại object có shallow size không đổi | JOL layout, padding, alignment | Header giảm nhưng bị padding hấp thu |
| Startup chậm trên JDK 24 + COH | CDS availability/archives, JIT warmup | Có thể do archive không phù hợp, không phải mất lợi ích footprint |
| Agent/profiler crash hoặc báo offset lạ | Version agent, JVM crash log, Unsafe/JVMTI dependencies | Không phải lỗi Java syntax; kiểm tra truy cập VM internals |
| `UseCompressedClassPointers` bị JVM bỏ qua | JDK 27 đã obsolete option | Loại bỏ cờ khỏi scripts và không dùng để kiểm soát COH |
| Nhiều `OutOfMemoryError`/class metadata issues khi sinh class | Loaded classes, metaspace, classloader lifecycle, giới hạn COH | Có thể đạt giới hạn klass encoding; phải xem thông báo lỗi thực |
| Tốc độ xử lý thay đổi theo GC | GC flags, heap occupancy, GC logs và OS | Có thể do mặc định GC/thay đổi GC giữa JDKs |
| App chạy đúng nhưng CPU tăng | So A/B same JDK, contention/hot paths/JIT | Footprint thấp không cam kết throughput cao hơn |
| Kết quả đo giữa hai host chênh lớn | CPU arch, kernel, vendor/update, memory limit | Không đưa vào cùng bảng A/B nếu điều kiện khác |

## 10. Checklist chấp nhận trước khi bật hoặc giữ mặc định trong production

- [ ] Xác nhận **JEP 450 experimental JDK 24**, **JEP 519 opt-in JDK 25–26**, **JEP 534 default JDK 27**; không nhầm flag giữa các phiên bản.
- [ ] Ghi vendor/build/update, architecture, GC, `UseCompactObjectHeaders`, `UseCompressedOops`, `ObjectAlignmentInBytes`, `Xms/Xmx` thực tế.
- [ ] Với JDK 27, **không tiếp tục cấu hình `UseCompressedClassPointers`** đã obsolete.
- [ ] Làm ít nhất một phép đo **A/B trên cùng JDK**, chỉ thay `UseCompactObjectHeaders`; có warmup và lặp lại.
- [ ] Sử dụng JOL (bản tương thích), histogram và live heap sau GC để đo cả instance layout và footprint của các class nhiều object.
- [ ] Tính hiệu quả theo **class mix và alignment**, không mặc định mỗi instance giảm 4 B hoặc toàn heap giảm 20%.
- [ ] Đối chiếu throughput, CPU, allocation rate, GC count/pause, p95/p99 latency, RSS/cgroup memory trong workload thật.
- [ ] Kiểm tra agents, profiler, JNI/JVMTI, Unsafe, custom serializers và mã đọc offset VM internals.
- [ ] Xác minh locking/`wait`/identity hash, stress GC và class-loading động theo đặc thù ứng dụng.
- [ ] Đánh giá giới hạn khoảng **4 triệu distinct loaded classes** nếu service sinh class động với quy mô bất thường.
- [ ] Kiểm tra CDS/AOT archive được JVM thật sử dụng, không lặp lại hướng dẫn workaround Java 24 không còn cần ở Java 27.
- [ ] Tránh bật `GC.class_histogram`/heap dump thường xuyên trên production; kiểm tra chi phí và quản lý dữ liệu nhạy cảm.
- [ ] Triển khai canary với điều kiện rollback rõ ràng; xem `-XX:-UseCompactObjectHeaders` trên JDK 27 là công tắc **tạm thời**, vì dự kiến sẽ bị loại bỏ ở release tương lai.
- [ ] Nếu chuyển từ Java 24 sang JDK mới, chạy đủ test API, GC, security và startup: thay đổi qua nhiều release không chỉ có compact headers.
- [ ] Chọn JDK **còn được bảo trì** cho ứng dụng mới vào cuối năm 2026, thay vì tiếp tục dùng JDK 24 non-LTS.

## 11. Tình huống và câu hỏi ôn tập

**1. Một triệu object `Pair { int x; int y; }` giảm từ 24 B xuống 16 B. Có thể nói toàn heap giảm 33% không?** Không. 33% chỉ là giảm **shallow size của loại Pair** trong điều kiện đo; heap còn mảng tham chiếu và các loại object khác.

**2. Vì sao `OneInt { int x; }` đôi khi không giảm instance size dù header 12 → 8 B?** Vì phần trống do alignment hấp thụ thay đổi: `12 + 4 = 16` và `8 + 4 = 12`, làm tròn 8-byte alignment đều ra 16 B.

**3. Hai lần test chạy default JDK 24 và default JDK 27 có đủ để xác định lợi ích COH không?** Không. Cần bật/tắt trên **cùng bản JDK** rồi mới phân tích chênh lệch do đổi release.

**4. Vì sao `-XX:-UseCompressedClassPointers` không còn là phương án tương thích trên Java 27?** Vì HotSpot JDK 27 đã biến cờ này thành **obsolete** và bỏ qua nó. Đừng nhầm với `UseCompressedOops`.

**5. Một JVM vẫn chạy bình thường nhưng JOL phiên bản cũ báo layout lạ; có nên tin output?** Không ngay lập tức. Cập nhật JOL, xem cảnh báo nội bộ và so với histogram/`Instrumentation.getObjectSize` cùng JVM.

**6. Compact headers có thể giảm RAM của direct buffer 1 GiB xuống 0,8 GiB không?** Không theo cơ chế này. Native memory nằm ngoài Java heap, header chỉ ảnh hưởng object Java quản lý wrapper và những object liên quan.

**7. Có thể giữ `-XX:-UseCompactObjectHeaders` vĩnh viễn để tránh sửa agent cũ không?** Không nên. JDK 27 thông báo cờ tắt sẽ được deprecated/removed trong tương lai; cần nâng agent và loại bỏ giả định header cố định.

**8. Điều gì xảy ra với ứng dụng có hàng triệu classes được tạo động?** Kiểm tra **khoảng 4 triệu loaded classes** của compact klass encoding; đó là giới hạn đặc biệt cần phân tích, dù phần lớn ứng dụng không chạm tới.

## 12. Nguồn chính thức và tài liệu kỹ thuật còn áp dụng

1. [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): thiết kế ban đầu trong **JDK 24**.
2. [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): chuyển sang **product feature trong JDK 25**.
3. [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): cấu hình **mặc định từ JDK 27**.
4. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận hai cờ experimental của Java 24.
5. [Oracle Java Command JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) và [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): cờ `UseCompactObjectHeaders` trên từng release.
6. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): bật mặc định, kế hoạch bỏ cờ tắt, `UseCompressedClassPointers` obsolete và CDS archives.
7. [Oracle JDK 27 GC Tuning — Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html): giới hạn loaded classes và tác động đến footprint.
8. [OpenJDK Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/) và [hướng dẫn repository](https://github.com/openjdk/jol/blob/master/README.md): công cụ phân tích layout và caveat về hỗ trợ các JDK mới.
9. [Oracle JDK 27 — jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `GC.class_histogram`, `GC.heap_info`, `GC.heap_dump`.
10. [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) và [Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html): heap/JFR/GC measurements, chi phí khi dùng trên production.
11. [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/): tổng quan JEP 534 và ảnh hưởng khi nâng cấp.

> **Nguyên tắc thực hành:** Thay đổi quan trọng nhất không phải thuộc lòng header 12 B hay 8 B, mà là **đo cùng workload trên cùng JVM**, kiểm tra **alignment và live class mix**, rồi xác nhận **tính đúng, GC, startup, throughput và tương thích công cụ**. Trên JDK 27 compact headers là **mặc định**; việc tắt chỉ nên là cách điều tra/rollback tạm thời trong khi chuẩn bị tương thích với JDK tương lai.
