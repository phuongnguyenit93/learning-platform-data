# Bật `-XX:+UseCompactObjectHeaders` trên cấu hình được hỗ trợ

## 1. Compact Object Headers là gì và vì sao đáng quan tâm?

Mỗi đối tượng Java trên heap có **object header** chứa các thông tin mà HotSpot JVM dùng để quản lý đối tượng, chẳng hạn trạng thái khóa, identity hash code và thông tin nhận diện lớp (*klass*). Header chiếm dung lượng ngay cả khi đối tượng chỉ có một vài field nhỏ.

**Compact Object Headers** — kết quả của dự án **Project Lilliput** — thay đổi cách HotSpot biểu diễn thông tin đó để dùng một header **64 bit (8 byte)** trên các cấu hình 64-bit được hỗ trợ. Trước đó, header thường chiếm **12 byte** khi dùng compressed class pointers hoặc **16 byte** khi không dùng dạng nén. Sự khác biệt có thể giảm dung lượng heap khi chương trình giữ nhiều đối tượng nhỏ, cải thiện locality của CPU cache và giảm áp lực thu gom rác.

Đề bài của chương **Object header nhỏ gọn**, thuộc module **`JAVA_VERSION_JAVA24`**, là **bật đúng cờ `-XX:+UseCompactObjectHeaders` trên cấu hình thực sự hỗ trợ**, kiểm tra rằng cờ đã có hiệu lực và đo kết quả. Đây là tối ưu hóa **bố cục đối tượng trong HotSpot**, không phải API ngôn ngữ, không phải garbage collector mới và không phải một chức năng của Stream Gatherers, Class-File API, AOT hay mật mã hậu lượng tử.

> **Giới hạn quan trọng:** Giảm **header** từ 12 xuống 8 byte **không có nghĩa mỗi đối tượng luôn giảm đúng 4 byte**, và cũng không có nghĩa heap toàn ứng dụng giảm một tỷ lệ cố định. Kích thước đối tượng thực tế còn phụ thuộc field, padding/alignment, reference size, kiểu đối tượng (mảng hay instance), JVM, GC và việc tối ưu hóa cấp phát của JIT.

### Trạng thái chính thức theo JDK, cập nhật đến tháng 11/2026

| JDK | JEP/trạng thái | Mặc định trên HotSpot được hỗ trợ | Cách bật hoặc đối chứng |
| --- | --- | --- | --- |
| **Java 24** | **JEP 450 – Experimental** | **Tắt** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **Java 25** | **JEP 519 – Product feature** | **Tắt** | `-XX:+UseCompactObjectHeaders`; **không** cần unlock experimental |
| **Java 26** | Tiếp tục JEP 519 | **Tắt** | `-XX:+UseCompactObjectHeaders` |
| **Java 27** | **JEP 534 – Bật mặc định** | **Bật** | Có thể tắt tạm bằng `-XX:-UseCompactObjectHeaders` để đối chứng; tùy chọn tắt dự kiến bị loại bỏ ở bản tương lai |

**Ý nghĩa đối với người học Java 24:** Không sao chép lệnh Java 24 sang Java 27 một cách máy móc. JDK 24 là bản non-LTS đã qua thời gian cập nhật thông thường của Oracle; với dự án mới cần vòng đời dài, hãy chọn một JDK được hỗ trợ (ví dụ Java 25 LTS), kiểm tra trạng thái mặc định của **chính JVM đích**, rồi quyết định có cần chỉ định cờ hay không.

## 2. Cấu trúc header và tác động của alignment

Trong trường hợp phổ biến trên **HotSpot 64-bit, object alignment 8 byte**:

```text
Header thông thường (compressed class pointer):
┌──────────────────────────┬─────────────────┐
│ mark word: 8 byte        │ klass: 4 byte   │  = 12 byte
└──────────────────────────┴─────────────────┘

Compact header:
┌────────────────────────────────────────────┐
│ mark + thông tin klass đã nén: 8 byte      │  = 8 byte
└────────────────────────────────────────────┘
```

Đây là **sơ đồ khái niệm**, không phải hướng dẫn tự đọc/ghi bit của object header. HotSpot quản lý identity hash, khóa/monitor và thông tin lớp theo thiết kế mới; mã Java dùng `synchronized`, `Object.hashCode()` hay `System.identityHashCode()` vẫn giữ các ngữ nghĩa công khai, không cần sửa code để bật COH.

### Ví dụ hai đối tượng cùng giảm header nhưng kích thước thực có thể khác

Với alignment 8 byte, compressed references và cách bố trí field điển hình:

| Định nghĩa | Kích thước ước tính khi header 12 B | Khi header 8 B | Vì sao |
| --- | ---: | ---: | --- |
| `class Empty {}` | 16 B | 8 B | Đối tượng rất nhỏ, giảm cả một khối alignment |
| `record Pair(int left, int right) {}` | 24 B | 16 B | Hai field `int` cần tổng 8 B |
| `class OneInt { int x; }` | 16 B | 16 B | Cả 12+4 và 8+4 đều làm tròn lên 16 B |
| `byte[]` | Phụ thuộc chiều dài | Phụ thuộc chiều dài | Mảng còn có trường độ dài và padding; không áp công thức của ordinary object |

**Đây là ước lượng để hiểu nguyên lý**, không phải hợp đồng Java/JVMS. Field packing, cách biểu diễn tham chiếu, alignment được cấu hình (ví dụ `-XX:ObjectAlignmentInBytes`), class layout đặc thù và VM phiên bản khác có thể tạo kết quả khác. Nếu cần xác minh kích thước từng kiểu, dùng công cụ phân tích layout tương thích JDK đang sử dụng (ví dụ JOL) hoặc histogram/heap profiler, thay vì tin vào bảng ước lượng.

Một ví dụ lý tưởng: nếu giữ **1.000.000 đối tượng** `Pair` độc lập và mỗi đối tượng giảm từ 24 B xuống 16 B, riêng các đối tượng ấy có thể tiết kiệm khoảng **8.000.000 byte** (xấp xỉ 7,6 MiB). Kết quả heap thực tế còn có mảng chứa reference, bản thân class metadata, đối tượng khác và sai khác do GC/JIT.

## 3. Điều kiện cần kiểm tra **trước** khi bật trên Java 24

### 3.1. Đúng JVM, đúng kiến trúc, đúng phiên bản

JEP 450 nhắm vào **HotSpot 64-bit**, với các kiến trúc triển khai chính **x86-64/AMD64 và AArch64**. Trên hệ 32-bit, một VM khác HotSpot hoặc bản build của vendor không hỗ trợ, **không được giả định** cờ tồn tại hay hoạt động. Hãy dùng đúng **binary `java`** mà ứng dụng sẽ chạy, không chỉ kiểm tra IDE SDK.

```bash
java -version
java -XshowSettings:properties -version
```

Trong đầu ra, kiểm tra:

- `java.version`: nhánh JDK mục tiêu, ví dụ `24`.
- `java.vm.name` / dòng `OpenJDK 64-Bit Server VM` hoặc `Java HotSpot(TM) 64-Bit Server VM`: nhận diện VM; cách ghi tùy vendor.
- `os.arch`: thường là `amd64` hoặc `aarch64`; đây chỉ là **một** dấu hiệu, không thay thế việc thử khởi động với cờ.
- `java.home`: nơi JDK thực sự được dùng. Hệ thống có nhiều JDK có thể chạy nhầm `java` trên `PATH`.

**Kiểm tra thực tế bằng startup test** là kết luận cuối cùng: nếu VM từ chối cờ, không ép bật bằng một tổ hợp flags không được nhà phân phối hỗ trợ.

### 3.2. Không trộn với các cờ gây nhiễu

Trong lượt khảo sát ban đầu:

- Ưu tiên **G1 GC mặc định** hoặc ghi rõ `-XX:+UseG1GC` ở **cả hai cấu hình** để tách ảnh hưởng của compact header khỏi việc đổi collector.
- Giữ nguyên `-Xms`, `-Xmx`, `-XX:ObjectAlignmentInBytes`, classpath, module path, kiến trúc, container limits và workload.
- **Không tùy tiện đổi** `UseCompressedOops` hoặc `UseCompressedClassPointers` chỉ để tạo chênh lệch header lớn hơn. Chúng liên quan cách biểu diễn pointer; riêng `UseCompressedClassPointers` đã **obsolete từ JDK 27**. Những cờ này không phải yêu cầu để bật COH trên JDK 24.
- Không đồng thời bật/tắt AOT cache, chuyển JIT, thay collector hay thay công cụ đo giữa các lượt rồi quy mọi khác biệt cho COH.

**Độ hỗ trợ GC/JIT phụ thuộc bản build.** Một bộ flags hoạt động trên HotSpot 24 + G1 không đồng nghĩa **mọi** GC, chế độ compiler, CPU, VM tùy biến đều được hỗ trợ. Nếu cần ZGC/Shenandoah, custom runtime image, JVMCI/Graal JIT hoặc instrumentation nội bộ, thử riêng cấu hình đó và xem release notes của vendor, kết quả startup, JFR/GC log.

## 4. Cách bật chính xác trên **JDK 24**

**Hai cờ phải được sử dụng cùng nhau** và nên đặt cờ unlock **trước** cờ COH:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -version
```

Để chạy ứng dụng `app.jar` đã có:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -Xms512m -Xmx512m \
     -jar app.jar
```

**PowerShell (một dòng)**:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -Xms512m -Xmx512m -jar app.jar
```

`-XX:+UnlockExperimentalVMOptions` mở cho VM nhận các tùy chọn thuộc nhóm experimental; `-XX:+UseCompactObjectHeaders` mới thực sự **yêu cầu** bật compact headers. Chỉ có cờ unlock mà thiếu cờ thứ hai **không bật** COH.

### Mẫu so sánh công bằng với đối chứng tắt (JDK 24)

```bash
# Baseline: JDK 24 mặc định KHÔNG có compact headers
java -Xms512m -Xmx512m -XX:+UseG1GC -jar app.jar

# Treatment: vẫn JDK 24, G1, heap và JAR y hệt
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
```

Ở baseline không cần ghi `-XX:-UseCompactObjectHeaders` vì trên **JDK 24** nó **đã tắt mặc định**, và bản thân cờ đó còn thuộc nhóm experimental. Tăng cường việc xác nhận bằng `PrintFlagsFinal` ở mục 5.

**Cờ VM phải đứng trước tên main class hoặc `-jar`**: mọi option đặt **sau** `app.jar` thường trở thành argument của ứng dụng, không còn được JVM diễn giải như tùy chọn runtime.

## 5. Xác minh cờ thực sự đã có hiệu lực

Chỉ thấy ứng dụng chạy không chứng minh compact headers đang bật. Có thể kiểm tra **giá trị hiệu lực của VM flag** khi khởi động bằng `-XX:+PrintFlagsFinal`:

### Linux/macOS (JDK 24)

```bash
# Kiểm tra baseline; kết quả mong đợi: UseCompactObjectHeaders = false
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders

# Kiểm tra COH; kết quả mong đợi: UseCompactObjectHeaders = true
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -XX:+PrintFlagsFinal -version 2>&1 \
     | grep UseCompactObjectHeaders
```

### Windows PowerShell (JDK 24)

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
```

Kết quả thực tế có thể chứa loại flag `experimental` và nguồn `default` hoặc `command line`; **không dựa vào một định dạng dòng cố định**. Điều cần xác nhận là giá trị `false`/`true` tương ứng và exit code của JVM bằng 0.

### Kiểm tra một JVM đang chạy

Nếu đang thử ứng dụng thật và có PID, cùng tài khoản/quyền truy cập thích hợp có thể gọi:

```bash
jcmd <PID> VM.flags -all
```

Tìm `UseCompactObjectHeaders` trong danh sách và xem giá trị **hiện hành**. Thay `<PID>` bằng PID của đúng tiến trình Java; có thể lấy từ `jcmd -l` hoặc công cụ process management. Công cụ `jcmd` thuộc JDK, cần cơ chế attach được phép hoạt động. **Không có kết quả do attach bị chặn** không tự chứng minh cờ tắt.

**COH là lựa chọn bố cục khởi động của VM.** Đừng cố bật/tắt nó ngay giữa vòng đời ứng dụng qua `jcmd`; để so sánh hãy khởi động **hai tiến trình riêng biệt**.

## 6. Ví dụ kiểm chứng dữ liệu: giữ một triệu đối tượng nhỏ

Một phép thử dễ lặp lại là giữ nhiều **đối tượng nhỏ** trong mảng, rồi dùng `jcmd GC.class_histogram` để quan sát tổng `bytes` của chính lớp đối tượng đó. Histogram của HotSpot tính cả footprint thực tế của các instance (không chỉ kích thước field).

Tạo file **`HeaderLayoutDemo.java`**:

```java
public class HeaderLayoutDemo {
    record Pair(int left, int right) {}

    // Giữ tham chiếu sống qua điểm đo để JIT/GC không loại bỏ tập dữ liệu.
    private static volatile Pair[] retained;

    public static void main(String[] args) throws InterruptedException {
        int count = args.length == 0
                ? 1_000_000 : Integer.parseInt(args[0]);
        if (count < 1 || count > 3_000_000) {
            throw new IllegalArgumentException(
                    "count phải trong khoảng [1, 3000000]");
        }

        Pair[] values = new Pair[count];
        long checksum = 0;
        for (int i = 0; i < count; i++) {
            Pair item = new Pair(i, ~i);
            values[i] = item;
            checksum += item.left();
        }
        retained = values;

        System.out.println("PID=" + ProcessHandle.current().pid());
        System.out.println("Java=" + Runtime.version());
        System.out.println("Items=" + retained.length);
        System.out.println("Checksum=" + checksum);
        System.out.println("Đang giữ các object để lấy class histogram.");

        // Khoảng đo thủ công; có thể chỉnh cho môi trường thử nghiệm.
        Thread.sleep(120_000);
        System.out.println("Retained=" + retained.length);
    }
}
```

Biên dịch bằng **JDK 24**:

```bash
javac --release 24 HeaderLayoutDemo.java
```

Chạy baseline:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xshare:off HeaderLayoutDemo 1000000
```

Trong terminal **khác**, khi chương trình còn đang chạy và đã in `PID`:

```bash
jcmd <PID> GC.class_histogram
```

Ghi lại dòng của `HeaderLayoutDemo$Pair`: số instance và tổng byte. Sau khi tiến trình baseline kết thúc, chạy cấu hình COH:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xshare:off \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     HeaderLayoutDemo 1000000
```

Dùng **PID mới** để chạy lại `jcmd <PID> GC.class_histogram`. Trên PowerShell, viết các lệnh `java ...` trên **một dòng** (Bash dùng `\` để nối dòng; PowerShell không dùng cú pháp đó).

**Tại sao thêm `-Xshare:off` ở cả hai tiến trình?** Riêng phép đo *footprint đối tượng* này nhằm tách khác biệt bố cục header khỏi các archive CDS đã dựng sẵn hoặc chưa có trong JDK 24. **`-Xshare:off` không phải khuyến nghị chung cho production** vì sẽ bỏ lợi ích startup của CDS/AOT. Đo startup/ready time cần có kịch bản thứ hai với CDS được cấu hình phù hợp (mục 8).

### Bảng ghi kết quả, không tự bịa số

| Điều kiện | Instance `HeaderLayoutDemo$Pair` | Tổng byte Pair theo histogram | Tổng byte/mỗi Pair |
| --- | ---: | ---: | ---: |
| JDK 24, baseline, COH **off** | (đo) | (đo) | Tổng byte / instance |
| JDK 24, COH **on** | (đo) | (đo) | Tổng byte / instance |

**Kỳ vọng có cơ sở:** Với 1.000.000 `Pair(int,int)`, 8-byte alignment và reference layout điển hình, có thể quan sát khoảng **24 B/Pair** ở baseline và **16 B/Pair** khi bật COH. Con số là **ví dụ định hướng**, không phải cam kết: phải đọc histogram thực tế và xác minh các VM flags của lượt đo.

**Không nhầm số liệu:**

- `GC.class_histogram` có thể làm JVM dừng ở safepoint và kích hoạt GC; **không chạy tùy tiện trên production** đang phục vụ tải nhạy cảm.
- Tổng byte của `Pair` **chưa bao gồm** mảng `Pair[]` chứa các tham chiếu, class metadata và phần còn lại của ứng dụng.
- `-Xms = -Xmx` đặt **kích thước heap cam kết/giới hạn** bằng nhau ở hai tiến trình, chứ không có nghĩa **live objects** chiếm bằng nhau. Nhìn mỗi `total committed heap` sẽ không thấy tác động của COH; cần xem **live set, histogram hoặc GC data**.
- Kiểm tra cùng số instance và checksum, vì khác số phần tử thì so tổng byte không còn ý nghĩa.
- Tài nguyên và tốc độ của máy có thể tác động GC/CPU; **không kết luận throughput** từ một phép đo kích thước đơn lẻ.

## 7. Các cấu hình, flags và tình huống phải cân nhắc

| Trường hợp | Điều có thể xảy ra | Phương án an toàn |
| --- | --- | --- |
| **HotSpot 24, 64-bit x64/AArch64, G1** | Có thể bật experimental COH nếu bản build triển khai JEP 450 | Dùng hai flag, kiểm tra `PrintFlagsFinal` và đo A/B. |
| **JVM 32-bit** | Không thuộc đối tượng của JEP 450 | Không cố sử dụng cờ, chọn build HotSpot 64-bit được hỗ trợ. |
| **JVM không phải HotSpot** | Tên cờ hoặc bố cục VM có thể khác | Xem tài liệu nhà cung cấp thay vì áp cờ HotSpot. |
| **Vendor JDK, CPU hoặc GC ít dùng** | Có thể hỗ trợ khác nhau, VM từ chối startup hoặc có giới hạn hiệu năng | Thử startup và chức năng với cùng config production, đọc release note/JDK bugs cụ thể. |
| **Bật COH nhưng không thấy giảm RAM process (RSS)** | Dữ liệu ít đối tượng nhỏ, padding, native memory, heap commit hoặc CDS chiếm phần lớn | Đo heap **live set**/histogram, tách native memory và RSS. |
| **Đổi object alignment** | Padding có thể che lợi ích header | Giữ nguyên alignment giữa A/B; tính theo kích thước thực. |
| **Ứng dụng dùng nhiều mảng/đệm ngoài heap** | Header thường là tỷ lệ nhỏ so với payload/off-heap | Ưu tiên profiling và chọn workload phù hợp. |
| **Lưu lượng cao có nhiều `synchronized`** | Cấu trúc header thay đổi nhưng ngữ nghĩa monitor vẫn giữ nguyên; hiệu năng có thể khác | Test contention, latency và đúng đắn, không thay code khóa chỉ vì bật COH. |
| **Native/JNI/Unsafe đọc bố cục object** | Tool/phần mềm dựa vào VM layout nội bộ có thể lỗi | Cập nhật công cụ, dùng API chuẩn thay vì hard-code offset/header. |
| **CDS/AOT cache dùng layout khác** | Startup có thể giảm lợi ích hoặc archive không tương thích | Dựng archive phù hợp layout/phiên bản, đo startup riêng. |
| **Canary rollout** | Có thể giảm live heap nhưng tăng CPU hoặc p99 latency ở một workload | Đo rollback rõ ràng và so sánh nhiều chỉ số trước khi mở rộng. |

### Điều gì không cần làm?

- Không viết lại `record`, `class` hay ép `new` dùng loại API khác: **COH là tùy chọn runtime** của HotSpot.
- Không bật `--enable-preview`: **JEP 450 là experimental JVM feature**, không phải preview của ngôn ngữ Java.
- Không bật `--add-modules`: không phải incubator module.
- Không dùng `-XX:-UseCompressedClassPointers` như “bí quyết bắt buộc” để kích hoạt compact headers. **Đặc biệt ở Java 27, cờ này đã obsolete.**
- Không dùng `-XX:+UseCompactObjectHeaders` để thay thế việc giảm cấp phát vô ích, chọn collection phù hợp hoặc giải quyết memory leak.

## 8. Tương tác quan trọng với CDS/AOT archive trên **JDK 24**

**CDS (Class Data Sharing)** lưu dữ liệu class dùng chung để giúp startup. Trên một số bản phân phối **Oracle JDK 24**, các archive dành riêng cho compact headers, như **`classes_coh.jsa`**, **không được đóng gói sẵn**. Điều đó có thể làm bài đo startup của COH kém hơn, dù live heap giảm.

Oracle JDK 24 release notes (JDK-8341553) có hướng dẫn tạo archive phù hợp:

```bash
java -Xshare:dump \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders
```

Lệnh này có thể **tạo/ghi `classes_coh.jsa` bên trong cây cài đặt JDK**, vì vậy **chỉ sử dụng với bản JDK thử nghiệm do bạn quản lý và có quyền ghi**. Không chạy tùy tiện trên JDK production, container image chỉ đọc hoặc thư mục JDK dùng chung. Nếu không có quyền, không tìm cách ghi đè tài nguyên hệ thống; cân nhắc một JDK image riêng hoặc chỉ đo heap với `-Xshare:off` như mục 6.

Lưu ý thêm:

1. **CDS archive và AOT cache không phải cùng thứ.** Các tối ưu AOT class loading/linking của JDK 24 có quy trình training/assembly riêng (JEP 483). Nếu thay đổi object layout, không tùy tiện tái sử dụng cache đã tạo cho cấu hình khác.
2. Thử **startup time với CDS on** và **heap footprint với CDS off** là **hai bài đo riêng**. Không so sánh `-Xshare:off` ở nhánh này với `-Xshare:auto` ở nhánh kia rồi khẳng định nguyên nhân là COH.
3. Java 25 cung cấp archive tương ứng cho COH tốt hơn từ bản phân phối JDK (theo release notes JDK-8350457). **Java 27 bật COH mặc định** và phát hành archive phù hợp, nên đừng áp quy trình tạo CDS thủ công của JDK 24 sang mọi bản mới.
4. Khi xây **custom `jlink` runtime image**, kiểm tra có archive theo layout đang dùng hay không. Đừng chỉ nhìn JAR hoặc kích thước image; phải đo startup và xem log thực tế.

Khi cần quan sát hiệu lực archive/CDS trong bài đo riêng:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -Xlog:cds=info -version
```

Đây là ví dụ cho **HotSpot 24**, chỉ quan sát log; nội dung log và hành vi archive phụ thuộc bản build và archive có sẵn.

## 9. Đo tác động đối với ứng dụng thật

### 9.1. Xác định workload đáng thử

COH thường đáng thử nhất với ứng dụng giữ **nhiều đối tượng nhỏ** như DTO, AST, node của cây/đồ thị, bản ghi cache, entity nhẹ hoặc message wrapper. Lợi ích có thể nhỏ khi ứng dụng chủ yếu giữ **mảng primitive lớn**, payload byte[] dài hoặc native/direct buffers.

Nên ghi các điều kiện chung giữa **hai tiến trình** A/B:

- Cùng JDK **bản build và vendor**, CPU/OS, container limit và cấu hình GC.
- Cùng `-Xms/-Xmx`, alignment, heap sizing, mức concurrency và bộ dữ liệu.
- Cùng artifact ứng dụng, cùng traffic/tập request và thứ tự warm-up phù hợp.
- Ghi nhận checksum, tỷ lệ lỗi, số request thành công và thời gian đạt trạng thái ready.
- Đo heap sống sau GC, retained objects, CPU, p50/p95/p99, GC pause, GC cycles, RSS và native memory; tránh chỉ nhìn một con số.

**Gợi ý công cụ:** `jcmd GC.class_histogram` trên staging, JFR allocation profiling, GC logs (`-Xlog:gc*=info`), heap dump/profiler phù hợp, và JMH nếu muốn đo microbenchmark. `jcmd VM.native_memory` chỉ có ý nghĩa nếu NMT đã được bật khi khởi động và chủ yếu giúp xem native memory, **không thay** histogram để đo header của Java object.

### 9.2. Bảng A/B để điền kết quả thật

| Chỉ số | JDK 24 COH off | JDK 24 COH on | Cách diễn giải |
| --- | --- | --- | --- |
| `UseCompactObjectHeaders` | `false` | `true` | Xác minh bằng `PrintFlagsFinal`; nếu sai thì dừng đánh giá. |
| Số `Pair` giữ lại | (đo) | (đo) | Phải bằng nhau. |
| Byte trên mỗi `Pair` | (đo) | (đo) | Quan sát lợi ích alignment/layout. |
| Live heap (sau GC) | (đo) | (đo) | Đo tập đối tượng thật, không chỉ heap reserved/committed. |
| GC pauses / số lần GC | (đo) | (đo) | Có thể khác do locality và áp lực heap. |
| CPU / throughput | (đo) | (đo) | Không có bảo đảm luôn cải thiện. |
| p95 / p99 latency | (đo) | (đo) | Cần không gây regression nghiêm trọng. |
| RSS của process | (đo) | (đo) | Bao gồm heap, native memory, metaspace, code cache, stack... |

### 9.3. Khi nào nên bật cho sản phẩm?

- **Chứng minh được** workload hưởng lợi và không gây lỗi đúng đắn, hiệu năng hay khả dụng.
- **JDK/VM được hỗ trợ** và cờ có trạng thái phù hợp với chính phiên bản: experimental ở 24; product nhưng opt-in ở 25–26; default-on ở 27.
- **Có rollback**: trên JDK 24 tắt bằng cách bỏ cờ bật và khởi động lại; trên JDK 25/26 bỏ cờ; trên JDK 27 có thể dùng `-XX:-UseCompactObjectHeaders` để điều tra regression, nhưng biết rằng đường fallback này được dự kiến loại bỏ về sau.
- Quy trình release/test kiểm tra lại CDS/AOT archives, agent/native tooling và memory-profiler sau khi đổi JDK.

**Không đề xuất triển khai dài hạn trên JDK 24 chỉ vì nó cho phép bật COH thử nghiệm.** Một JDK mới hơn được hỗ trợ với tính năng đã hoàn thiện sẽ phù hợp hơn cho phần lớn hệ thống.

## 10. Xử lý lỗi thường gặp

| Lỗi hoặc hiện tượng | Nguyên nhân phổ biến | Hành động |
| --- | --- | --- |
| `Unrecognized VM option 'UseCompactObjectHeaders'` | JVM không hỗ trợ cờ hoặc đang chạy JDK quá cũ/không phải HotSpot | Kiểm tra `java -version`, vendor, kiến trúc, cờ tương ứng với bản đó. |
| `VM option 'UseCompactObjectHeaders' is experimental...` | Dùng JDK 24 nhưng chưa mở khóa experimental | Đặt `-XX:+UnlockExperimentalVMOptions` **trước** `-XX:+UseCompactObjectHeaders`. |
| `PrintFlagsFinal` hiển thị `false` | Thiếu cờ bật, chạy nhầm JVM hoặc lựa chọn không có hiệu lực | Xác minh command line, phiên bản, exit code và log startup; không báo COH đã bật. |
| Java 25/26 yêu cầu thêm unlock experimental | Đang dùng hướng dẫn Java 24 cho bản product | Chỉ dùng `-XX:+UseCompactObjectHeaders`; các JDK này tắt mặc định. |
| Java 27 cho `UseCompactObjectHeaders=true` dù không truyền flag | **Tính năng bật mặc định từ JEP 534** | Đây là hành vi đúng; dùng `-XX:-UseCompactObjectHeaders` chỉ khi cần kiểm tra regression. |
| Đổi flag nhưng `Runtime.maxMemory()` hoặc `-Xmx` vẫn bằng nhau | `-Xmx` là giới hạn heap, không phải lượng object thật đang giữ | Xem live set/histogram và GC logs. |
| Heap live không giảm như kỳ vọng | Padding, mảng lớn, ít đối tượng nhỏ hoặc JIT loại bỏ cấp phát | Đo đúng đối tượng retained; phân tích class histogram/heap dump. |
| Startup chậm hơn khi COH on ở JDK 24 | Thiếu CDS archive phù hợp hoặc thay đổi môi trường | Đối chiếu `-Xlog:cds`; đo heap và startup tách biệt; cân nhắc tạo archive trên JDK thử nghiệm riêng. |
| Benchmark nhanh/chậm thất thường | GC, JIT, caching, CPU throttling, workload không đồng nhất | Warm-up/lặp lại, tách chi phí allocation, ghi p95/p99 và system metrics. |
| Plugin/agent/debugger hiển thị layout sai | Công cụ đọc trực tiếp object header theo giả định cũ | Nâng công cụ hỗ trợ VM mới, không phụ thuộc vào offset nội bộ. |
| Lỗi khi chạy `UseCompressedClassPointers` ở JDK 27 | Tùy chọn đã obsolete | Bỏ khỏi launch script; không dùng nó như cách điều khiển COH. |

## 11. Bài tập tự kiểm chứng

1. **Phân biệt cờ:** Trên HotSpot **JDK 24**, `-XX:+UseCompactObjectHeaders` có đủ không? **Không**; cần thêm `-XX:+UnlockExperimentalVMOptions` trước đó.
2. **Ba bản JDK:** Trên Java 25/26, có cần bật cờ không? **Có, nếu muốn dùng COH**, nhưng không cần unlock experimental. Trên Java 27? **Không**, vì mặc định đã bật.
3. **Padding:** Tại sao `OneInt(int x)` có thể vẫn giữ kích thước 16 byte dù header giảm? **Vì alignment**: 8+4 byte làm tròn thành 16 byte.
4. **Kiểm tra thực:** Một JVM khởi động thành công với một số `-XX` flags. Làm sao biết COH thực sự bật? Dùng **`-XX:+PrintFlagsFinal`** hoặc `jcmd VM.flags -all` và kiểm tra giá trị **`UseCompactObjectHeaders=true`**.
5. **A/B:** Nếu GC/CPU thay đổi khi bật COH, có thể kết luận nguyên nhân chỉ do header không? **Chưa**: kiểm tra cùng JDK, collector, heap, traffic, CDS và workload, rồi đo lặp.
6. **CDS:** Vì sao thử JDK 24 có thể báo startup kém hơn mặc dù histogram `Pair` giảm? **Có thể thiếu archive CDS tương ứng với compact layout**, cần xem `-Xlog:cds`.
7. **Tính tương thích:** Vì sao không nên khuyên dùng `-XX:-UseCompressedClassPointers` trên mọi JDK? Vì đây không phải điều kiện để bật COH và **đã obsolete ở Java 27**.

## 12. Checklist trước khi đưa vào môi trường thật

- [ ] Xác nhận đúng **HotSpot 64-bit**, CPU và JDK vendor/build được hỗ trợ.
- [ ] Xác định trạng thái **Java 24 experimental / Java 25–26 product opt-in / Java 27 default-on**.
- [ ] Đặt flags của JVM **trước** `-jar` hoặc main class; không dùng nhầm `--enable-preview`.
- [ ] Xác minh `UseCompactObjectHeaders` bằng `PrintFlagsFinal` hoặc `jcmd VM.flags -all`.
- [ ] Giữ cùng CPU, JDK, GC, alignment, heap limit và workload trong A/B.
- [ ] Đo **live objects/class histogram**, không suy luận từ `-Xmx` hoặc RSS đơn lẻ.
- [ ] Kiểm tra correctness của synchronized/hash/agent, p95/p99 và GC.
- [ ] Kiểm tra CDS/AOT archive tương ứng với layout và JDK; có phương án fallback/rollback.
- [ ] Với JDK 24, coi đây là khảo sát tính năng experimental; **không tự đưa lên production nếu thiếu thử nghiệm và hỗ trợ từ vendor**.

## Tài liệu chính thức và còn áp dụng

1. [OpenJDK – JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): thiết kế và tình trạng experimental trong Java 24.
2. [Oracle – JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): hướng dẫn hai cờ HotSpot và lưu ý về archive `classes_coh.jsa` (JDK-8341553).
3. [Oracle – Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận giảm header 96/128 bit xuống 64 bit trên cấu hình 64-bit.
4. [Oracle – `java` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `UnlockExperimentalVMOptions`, `PrintFlagsFinal`, `-Xshare` và các tùy chọn HotSpot.
5. [Oracle – `jcmd` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): `VM.flags -all` và `GC.class_histogram`.
6. [OpenJDK – JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) và [Oracle – `java` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): tùy chọn product bật theo nhu cầu, mặc định tắt ở JDK 25.
7. [Oracle – `java` Command, JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): xác nhận JDK 26 vẫn mặc định tắt compact headers.
8. [OpenJDK – JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534), [Oracle – JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) và [Oracle – `java` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): mặc định bật, cờ tắt dùng cho đối chứng và việc loại bỏ `UseCompressedClassPointers`.
