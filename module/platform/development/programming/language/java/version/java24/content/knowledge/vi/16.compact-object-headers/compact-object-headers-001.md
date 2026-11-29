# JEP 450: Compact Object Headers — từ experimental trong Java 24 đến mặc định trên JDK mới

> **Chương:** Object header nhỏ gọn  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát các cải tiến Java 24 còn có giá trị khi phát triển trên JDK mới, đồng thời phân biệt tính năng chuẩn, thử nghiệm và các cấu hình phụ thuộc phiên bản.  
> **Thời điểm cập nhật:** 29/11/2026. **JEP 450 là tính năng HotSpot *experimental* ở JDK 24**, nhưng đó là **trạng thái lịch sử**, không phải tình trạng hiện hành: **JEP 519 đưa Compact Object Headers thành product feature ở JDK 25**, còn **JEP 534 bật mặc định trong JDK 27**. Bài học giải thích JEP 450 và hướng dẫn áp dụng phù hợp với từng JDK, không khuyến nghị bật cờ experimental của JDK 24 để triển khai ứng dụng mới.

## 1. JEP 450 giải quyết vấn đề gì?

Hầu hết đối tượng Java đều có phần **header** nằm trước vùng dữ liệu các field. Trên HotSpot 64-bit, header truyền thống cung cấp thông tin phục vụ JVM như:

- **Mark word**: một số bit trạng thái dành cho hash định danh, khóa đồng bộ, tuổi đối tượng và GC.
- **Class pointer (Klass pointer)**: thông tin để JVM xác định loại đối tượng và truy cập metadata của class.
- **Mảng** còn cần lưu **độ dài**, và mọi đối tượng còn chịu quy tắc **alignment/padding**.

Trong cách bố trí thường gặp trên HotSpot 64-bit với compressed class pointers, mark word chiếm **8 byte**, còn compressed class pointer chiếm **4 byte**. Như vậy, trước khi tính các field, header của đối tượng thông thường chiếm **12 byte (96 bit)**. Khi không sử dụng compressed class pointer trong bố trí cũ, header có thể là **16 byte (128 bit)**.

Những đối tượng rất nhỏ như node của cây, wrapper, bản ghi giao dịch, DTO, các entry trong collection hoặc đối tượng ngắn sống lâu có thể chứa lượng metadata tương đối lớn so với payload. Nếu ứng dụng giữ hàng triệu đối tượng, giảm vài byte trên mỗi đối tượng có thể cải thiện:

1. **Live heap footprint** — lượng bộ nhớ của các đối tượng đang sống.
2. **Data locality** — khả năng nhiều đối tượng nằm gần nhau trong bộ nhớ/cache CPU.
3. **GC pressure** — tổng lượng dữ liệu GC phải theo dõi hoặc di chuyển trong một số workload.
4. **Deployment density** — số instance có thể đặt trên một host/container với ngân sách bộ nhớ giới hạn.

**JEP 450** thử nghiệm cách nén header về **8 byte (64 bit)** trên HotSpot 64-bit. Nhờ giảm header, một số đối tượng cũng giảm **tổng kích thước đã căn chỉnh**; nhưng **không phải mọi đối tượng sẽ nhỏ hơn đúng 4 hoặc 8 byte**, vì padding và kích thước payload có thể hấp thụ toàn bộ lợi ích.

**Phạm vi:** Đây là thay đổi về **bố trí object trong JVM**, không phải cú pháp Java, API thư viện, một GC mới hoặc cơ chế AOT. Source code thông thường không cần viết lại chỉ vì dùng compact header. Chi tiết byte và cờ bên dưới là đặc thù của **HotSpot/JDK phiên bản tương ứng** chứ không phải cam kết bố trí bộ nhớ của Java Language Specification.

## 2. Lịch sử cần biết để tránh cấu hình đã lỗi thời

| Phiên bản JDK | Trạng thái Compact Object Headers | Mặc định HotSpot | Cách điều khiển phù hợp |
|---|---|---|---|
| **JDK 24** | [JEP 450](https://openjdk.org/jeps/450) — **experimental** | **Tắt** | Thử nghiệm có kiểm soát với `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. |
| **JDK 25** | [JEP 519](https://openjdk.org/jeps/519) — **product feature**, không còn experimental | **Tắt** | Có thể bật bằng `-XX:+UseCompactObjectHeaders` **không cần** `UnlockExperimentalVMOptions`. |
| **JDK 26** | Tiếp tục là **product feature** | **Tắt** | Opt-in với `-XX:+UseCompactObjectHeaders` nếu benchmark và kiểm thử tương thích đạt yêu cầu. |
| **JDK 27** | [JEP 534](https://openjdk.org/jeps/534) — **bật mặc định** | **Bật** | **Không cần cờ bật**. Có thể tạm tắt bằng `-XX:-UseCompactObjectHeaders` để điều tra regression; lối tắt này được dự kiến deprecate/gỡ trong tương lai. |

Đây là một trong những khác biệt quan trọng nhất khi học Java 24 theo tài liệu hiện nay: **cụm từ “experimental” trong tên JEP 450 là mô tả đúng của năm 2025, nhưng không còn là kết luận về JDK 27**. Cũng không được nhầm **experimental VM flag** với **preview language feature**: Compact Object Headers không yêu cầu `--enable-preview` hoặc `javac --release 24` để kích hoạt.

Tham chiếu xác nhận: [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) và [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

## 3. Compact header thu nhỏ object bằng cơ chế nào?

### 3.1. So sánh sơ đồ bố trí thông thường

```text
HotSpot 64-bit, layout cũ thường gặp (compressed class pointers)
┌─────────────────────────────┬──────────────────┬─────────────────┐
│ Mark word                   │ Klass pointer    │ Fields / padding│
│ 8 bytes                     │ 4 bytes          │ ...             │
└─────────────────────────────┴──────────────────┴─────────────────┘
          Header: 12 bytes (96 bits)

HotSpot 64-bit, compact object header
┌────────────────────────────────────────────────┬─────────────────┐
│ Mark word kết hợp class information             │ Fields / padding│
│ 8 bytes (64 bits)                               │ ...             │
└────────────────────────────────────────────────┴─────────────────┘
          Header: 8 bytes (64 bits)
```

Về ý tưởng, các bit vốn chưa được dùng trong mark word được tận dụng để mã hóa một **class pointer nén hơn**, thay vì để pointer đó ở một word riêng. Cách triển khai của JEP 450/JEP 519 có các thành phần logic:

| Thành phần trong compact header | Vai trò |
|---|---|
| **Narrow Klass / class information** | Xác định metadata class; dùng mã hóa nén, không lưu con trỏ 64-bit đầy đủ cho từng đối tượng. |
| **Identity hash information** | Duy trì cơ chế identity hash code mà Java cần; `System.identityHashCode(obj)` không bị bỏ đi. |
| **Lock state bits** | Biểu diễn trạng thái phục vụ monitor/locking; không làm biến mất ngữ nghĩa `synchronized`. |
| **GC age / forwarding information** | Phục vụ thu gom bộ nhớ và di chuyển object; cách mã hóa thay đổi để class information không bị mất. |
| **Reserved bits** | Chừa không gian cho các phát triển JVM về sau. |

Các JEP ban đầu mô tả **22 bit class information**, cho phép biểu diễn gần **4 triệu class** đang được nạp; đây là một giới hạn thực tế cần chú ý với hệ thống sinh số lượng class cực lớn. Không nên viết mã thao tác trực tiếp vào từng bit trong Java application; vị trí bit là chi tiết HotSpot có thể thay đổi khi JVM tiếp tục phát triển.

### 3.2. Identity hash và khóa đồng bộ vẫn hoạt động

```java
Object monitor = new Object();
int first = System.identityHashCode(monitor);

synchronized (monitor) {
    int second = System.identityHashCode(monitor);
    if (first != second) {
        throw new AssertionError("Identity hash thay đổi");
    }
}
```

Mã này dùng **API Java chuẩn**, hoạt động ở cả hai chế độ object header. Compact header phải giữ các bảo đảm ngôn ngữ/JVM liên quan đến identity và đồng bộ. Thay đổi chi tiết cách lưu metadata **không** cho phép ứng dụng suy ra địa chỉ heap, class metadata hoặc trạng thái lock bằng cách đọc một offset cố định.

### 3.3. Phân biệt header, payload và alignment

Giảm 12 byte xuống 8 byte là **giảm header**, không tự động là **giảm 4 byte trên mọi instance**. Ví dụ minh họa cho 64-bit HotSpot căn chỉnh đối tượng theo 8 byte:

| Dạng đối tượng | Layout cũ có thể chiếm | Compact header có thể chiếm | Tại sao? |
|---|---:|---:|---|
| `new Object()` | 16 B | 8 B | Không có field, layout cũ cần 4 B padding sau header 12 B. |
| Đối tượng có hai field `int` | 24 B | 16 B | Payload 8 B; tổng trước khi căn chỉnh là 20 B so với 16 B. |
| Đối tượng bao một `long` | 24 B | 16 B | Header thu nhỏ giúp payload 8 B nằm vừa 16 B. |
| Đối tượng bao một `int` | 16 B | 16 B | 12+4 và 8+4 đều được làm tròn về 16 B với alignment 8. |
| Một mảng nhỏ | **Tùy số phần tử** | **Tùy số phần tử** | Ngoài header còn có length, payload và padding; đôi khi tổng không đổi. |

**Các số là ví dụ phụ thuộc bố trí HotSpot, kiến trúc và alignment**, không phải cam kết chung cho mọi bản Java. Với một lớp cụ thể có nhiều field, JVM có thể đặt field theo thứ tự khác giả định trực giác; kích thước còn bị ảnh hưởng bởi superclass, reference compression, kiểu mảng và `-XX:ObjectAlignmentInBytes`. **Đo đúng process** thay vì nhân số lượng object với “tiết kiệm 4 byte” rồi tuyên bố đã giảm được toàn bộ số đó.

## 4. JDK 24: bật tính năng experimental để kiểm thử lịch sử

### 4.1. Cú pháp đúng ở JDK 24

```bash
# Chỉ với HotSpot JDK 24 có hỗ trợ JEP 450.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
```

**Vì sao cần cả hai cờ?** Ở JDK 24, `UseCompactObjectHeaders` được đăng ký là *experimental VM option*, nên HotSpot từ chối cho bật nếu chưa unlock. Đặt `-XX:+UnlockExperimentalVMOptions` **trước** `-XX:+UseCompactObjectHeaders` để tránh lỗi do thứ tự xử lý options.

Ví dụ chạy ứng dụng đã biên dịch:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders \
     -Xms512m -Xmx512m -jar my-service.jar
```

Dòng `my-service.jar` chỉ là placeholder cho JAR ứng dụng có Main-Class. Dấu `\` ở cuối dòng là cú pháp nối lệnh trong **shell POSIX**; khi chạy bằng PowerShell, viết thành một dòng hoặc dùng cú pháp xuống dòng của PowerShell. Các cờ `-Xms/-Xmx` ở đây chỉ để minh họa giữ cùng giới hạn heap giữa các lượt benchmark; chọn giới hạn phù hợp ứng dụng thực tế.

**Không nên triển khai hệ thống mới trên JDK 24 chỉ để dùng experimental compact headers.** Trên JDK 25–26, tính năng đã thành product flag; trên JDK 27, nó được bật mặc định.

### 4.2. Một giới hạn lịch sử về CDS trên Oracle JDK 24

Trong **Oracle JDK 24**, các CDS archives chuẩn dành riêng cho compact headers **không được đóng gói sẵn** trong bản JDK phát hành. Release notes JDK 24 mô tả cách tạo archive riêng bằng:

```bash
# Thông tin DI TRÚ LỊCH SỬ cho JDK 24, không phải hướng dẫn chung JDK 27.
java -Xshare:dump -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders
```

Lệnh này có thể cần quyền ghi vào vị trí archive của bản JDK và còn phụ thuộc cách phân phối JDK. Trên JDK 25, các bản build có hỗ trợ có thể mang thêm `classes_coh.jsa`; JDK 27 đã điều chỉnh CDS để phù hợp chế độ **compact headers bật mặc định**. **Không sao chép hướng dẫn tự dựng archive JDK 24 sang JDK 27**; nên dùng archives đi kèm runtime hoặc cơ chế tạo custom archive theo tài liệu JDK hiện hành.

CDS/AOT cache và Compact Object Headers là các tối ưu **khác nhau nhưng có thể tương tác**. Chọn header layout phải phù hợp archive/runtime; không chỉ nhìn startup time để kết luận Compact Object Headers nhanh/chậm khi cùng lúc CDS bị tắt.

## 5. JDK 25–26: product flag, opt-in có kiểm soát

JEP 519 chuyển Compact Object Headers thành **product feature** của HotSpot. Từ JDK 25, không cần unlock experimental:

```bash
# JDK 25 hoặc JDK 26: mặc định tắt; bật để benchmark trước khi triển khai.
java -XX:+UseCompactObjectHeaders -jar my-service.jar
```

Nếu cần đối chiếu:

```bash
# Baseline JDK 25/26
java -XX:-UseCompactObjectHeaders -jar my-service.jar

# Thử nghiệm JDK 25/26
java -XX:+UseCompactObjectHeaders -jar my-service.jar
```

Hai lượt phải dùng **cùng JDK build, binary ứng dụng, GC, heap, CPU, workload và giới hạn container**. Trên JDK 25/26, chỉ thêm một cờ là cách thử nghiệm đã được hỗ trợ; không nên cố bật `UnlockExperimentalVMOptions` nếu mục tiêu duy nhất là Compact Object Headers vì điều đó phản ánh cấu hình lỗi thời của JDK 24.

Sự thay đổi từ experimental sang product **không** có nghĩa tính năng sẽ tự được bật ở Java 25/26. Theo release notes, default ở các bản này vẫn **OFF**. Việc JDK 27 chuyển default sang ON cần được xem như một thay đổi khi di trú.

## 6. JDK 27: Compact Object Headers đã bật mặc định

Theo [JEP 534](https://openjdk.org/jeps/534) và Oracle Release Notes tháng 9/2026, HotSpot 64-bit trên **JDK 27 bật Compact Object Headers mặc định**. Vì thế với ứng dụng bình thường:

```bash
# Không thêm flag gì: compact headers là mặc định trên HotSpot JDK 27.
java -jar my-service.jar
```

Khi cần khoanh vùng lỗi tương thích hoặc regression:

```bash
# JDK 27: tạm tắt compact object headers để so sánh.
java -XX:-UseCompactObjectHeaders -jar my-service.jar
```

**Cảnh báo vòng đời cờ:** `-XX:-UseCompactObjectHeaders` là **lối thoát tạm thời**, đang được dự kiến deprecate và gỡ ở release sau. Nếu hệ thống chỉ đúng khi tắt compact headers, phải **sửa thư viện/agent dùng layout giả định**, không giữ cờ opt-out làm “giải pháp vĩnh viễn”.

### 6.1. Một cờ không nên mang từ JDK cũ lên JDK 27

Oracle JDK 27 đã đánh dấu `UseCompressedClassPointers` là **obsolete**: nếu dùng `-XX:+UseCompressedClassPointers` hoặc `-XX:-UseCompressedClassPointers` trong command line, JVM báo option bị bỏ qua. Từ JDK 27, JVM luôn dùng class pointers nén bên trong object. Vì vậy:

- **Không** khuyên người học tắt `UseCompressedClassPointers` để “tắt compact header” — trên JDK 27 thao tác đó **không hiệu lực**.
- Khi cần A/B, dùng đúng `-XX:-UseCompactObjectHeaders` trên JDK 27 (chỉ trong thời gian cần khoanh vùng lỗi).
- Loại bỏ các cờ `UseCompressedClassPointers` khỏi startup templates cũ; xem cảnh báo của launcher sau nâng JDK.
- `UseCompressedOops` là **cờ khác** (nén object references); không đánh đồng hai cờ hoặc assume một cờ thay thế cờ kia.

### 6.2. Kiểm tra cờ thực tế thay vì suy đoán JDK

Trên máy có nhiều JDK, lệnh `java` có thể trỏ vào runtime khác phiên bản mong muốn. Kiểm tra:

```bash
java -version
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

Trên **PowerShell** dùng:

```powershell
java -version
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
```

Kết quả thường chứa một dòng với giá trị `true` hoặc `false`. Trường hợp `false` trên JDK 27 đòi hỏi kiểm tra cả tùy chọn từ launcher, biến môi trường như `JAVA_TOOL_OPTIONS`, custom runtime image và bản JDK vendor. Nếu cần biết trạng thái của một **process đang chạy**, phải kiểm tra đúng tiến trình và JVM flags của nó; chạy một lệnh `java -version` mới trong shell **không chứng minh** process production đang dùng cùng flags.

## 7. Đo kích thước object thực tế bằng Java Instrumentation

Không có API Java thuần nào bảo đảm cho biết kích thước memory layout chính xác của từng object trên mọi JVM. Nhưng Java Instrumentation API có `Instrumentation.getObjectSize(Object)` để lấy một **ước lượng kích thước riêng của object** theo implementation hiện hành. API này **không** cộng dung lượng các object được tham chiếu; cũng không phải phép đo tổng heap đang dùng. Tuy nhiên, nó hữu ích khi đối chiếu layout giữa hai chế độ trong cùng JDK.

### 7.1. Agent đo shallow object size

File `SizeAgent.java`:

```java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(String args, Instrumentation inst) {
        instrumentation = inst;
    }

    public static long sizeOf(Object object) {
        var current = instrumentation;
        if (current == null) {
            throw new IllegalStateException(
                    "Chạy với -javaagent:size-agent.jar");
        }
        return current.getObjectSize(object);
    }
}
```

File `HeaderSizeDemo.java`:

```java
public final class HeaderSizeDemo {
    record Pair(int left, int right) {}

    static void printSize(String label, Object object) {
        System.out.printf("%-20s: %d bytes%n",
                label, SizeAgent.sizeOf(object));
    }

    public static void main(String[] args) {
        printSize("new Object()", new Object());
        printSize("Pair(int,int)", new Pair(1, 2));
        printSize("boxed Long", Long.valueOf(1_000L));
        printSize("boxed Integer", Integer.valueOf(1_000));
        printSize("long[1]", new long[1]);
    }
}
```

Tạo file `agent.mf` (có **dòng trống cuối file**):

```text
Manifest-Version: 1.0
Premain-Class: SizeAgent

```

Biên dịch và tạo agent JAR, với JDK 24+:

```bash
javac --release 24 -d out SizeAgent.java HeaderSizeDemo.java
jar --create --file size-agent.jar --manifest agent.mf -C out SizeAgent.class
```

Sau đó dùng **cùng một agent và cùng các class đã biên dịch** cho hai kiểu header:

```bash
# JDK 25/26: baseline không compact
java -XX:-UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo

# JDK 25/26: compact object headers ON
java -XX:+UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo

# JDK 27: mặc định compact ON
java -javaagent:size-agent.jar -cp out HeaderSizeDemo

# JDK 27: chỉ để A/B/chẩn đoán, tạm tắt compact
java -XX:-UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo
```

Với JDK 24, câu lệnh tương ứng để **bật** là:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo
```

Kết quả minh họa của một 64-bit HotSpot với alignment 8 byte có thể gần như sau:

| Đối tượng | Header truyền thống | Header compact |
|---|---:|---:|
| `new Object()` | 16 B | 8 B |
| `Pair(int,int)` | 24 B | 16 B |
| `Long.valueOf(1000L)` | 24 B | 16 B |
| `Integer.valueOf(1000)` | 16 B | 16 B |
| `new long[1]` | 24 B | 24 B |

**Không giả định mỗi máy trả về đúng bảng này.** `getObjectSize` là API trả về giá trị **ước lượng theo implementation**, và kết quả có thể thay đổi khi chỉnh alignment, JVM, class layout, kiến trúc hoặc options. Quan trọng hơn, `getObjectSize` đo **shallow size của object**, không có các object mà field tham chiếu tới, không gồm overhead của allocator/GC và không phản ánh mọi khía cạnh RSS.

**Vì sao dùng agent thay vì `Unsafe`?** Agent dùng API công khai `java.instrument` để quan sát kích thước, tránh tự truy cập địa chỉ hoặc một trường header thông qua internal API. Nếu cần xem thứ tự field và padding chi tiết, có thể dùng công cụ **OpenJDK JOL (Java Object Layout)** đã cập nhật cho JDK tương ứng; JOL là công cụ chẩn đoán **bên ngoài** ứng dụng, không phải thư viện `java.base` hoặc nghĩa vụ phụ thuộc ở production.

## 8. Đo heap và GC: một object nhỏ hơn chưa chứng minh ứng dụng nhanh hơn

Để quyết định áp dụng Compact Object Headers, cần biết **mẫu dữ liệu của ứng dụng**. Ví dụ:

- Hệ thống giữ hàng triệu node, entity, wrapper, entry của `Map` hoặc đối tượng ngắn: tổng chi phí header có thể lớn.
- Ứng dụng chủ yếu giữ một vài `byte[]` / `int[]` rất lớn: tỷ lệ header trên payload nhỏ, nên tác động tổng thể có thể không đáng kể.
- Ứng dụng phân bổ rất nhiều đối tượng nhưng thoát cực nhanh: phải đo allocation/GC thực, không chỉ kích thước các object mẫu.
- Hệ thống bị nghẽn do DB/network: giảm header có thể giảm bộ nhớ nhưng **không tự giải quyết** bottleneck latency.

### 8.1. Metric cần lưu

| Chỉ số | Cách đo gợi ý | Vì sao phải đo? |
|---|---|---|
| **Live heap sau warm-up** | JFR/heap analysis hoặc metrics GC trên cùng workload | Kiểm chứng tổng object sống nhỏ hơn bao nhiêu; không nhầm với phần trăm giảm header. |
| **Peak RSS và container memory** | OS/container metrics, cgroups | RSS chứa heap lẫn native memory, stacks, code cache; không kỳ vọng tỉ lệ giống shallow object size. |
| **GC pause p95/p99** | GC logs/JFR | Ít bộ nhớ hơn không đồng nghĩa mọi pause ngắn hơn; tùy collector. |
| **Allocation rate và throughput** | JFR allocation events/benchmark | Tìm đánh đổi CPU do header access, allocation và GC. |
| **Request p50/p95/p99** | Load test cùng traffic, warm-up, concurrency | Phát hiện hồi quy hiệu năng dù heap nhỏ hơn. |
| **Startup/readiness** | Đo nhiều lần, lưu thông tin CDS/archive | CDS có thể khác giữa hai chế độ, ảnh hưởng nhận xét về startup. |
| **Số class đã nạp** | Class loading metrics và tooling JVM | Hệ thống sinh class động cực lớn cần lưu ý giới hạn ~4 triệu class của dạng header này. |

### 8.2. Quy trình benchmark có kiểm soát

1. **Cố định môi trường:** JDK vendor và build, JVM architecture, GC, `-Xms`/`-Xmx`, `ObjectAlignmentInBytes`, dependencies, traffic, CPU/memory container.
2. **Đo baseline:** chạy không dùng compact header trong **cùng release JDK**; trên JDK 25–27 dùng `-XX:-UseCompactObjectHeaders`.
3. **Đo compact:** chạy với `-XX:+UseCompactObjectHeaders` trên JDK 25/26 hoặc mặc định JDK 27, chỉ thay đúng biến header layout.
4. **Làm nóng ứng dụng như nhau:** bỏ warm-up theo cùng tiêu chí, lặp lại nhiều lần và ghi sai số.
5. **So sánh heap, RSS, pause, throughput, latency**, tránh chỉ dựa vào số byte của `new Object()`.
6. **Kiểm tra tương thích:** chạy test với framework, native agent, monitoring, code generator và class loader thực.
7. **Tổng kết lợi ích và rủi ro:** mức tiết kiệm phụ thuộc tỷ lệ object nhỏ, không hứa hẹn “20% nhanh hơn” cho mọi dịch vụ.

Tùy workload, nghiên cứu/JEP đã ghi nhận lợi ích giảm footprint đáng kể ở những heap nhiều object. Nhưng **đây không phải SLA hay mức giảm universal**. Một trường hợp field/padding bị căn chỉnh vẫn giữ nguyên kích thước object, và tổng RSS của service có thể chịu các thành phần native lớn.

## 9. Những trường hợp cần kiểm tra tương thích đặc biệt

### 9.1. `sun.misc.Unsafe`, offset cứng và native agent

Một số code cũ giả định:

```java
// MẪU SAI: giả định field đầu tiên luôn bắt đầu tại offset cố định.
// long value = UNSAFE.getLong(object, 16L);
```

Khi header thay đổi, giả định **“field ở offset 12/16 byte”** có thể không còn đúng. Hệ quả nghiêm trọng có thể gồm đọc sai giá trị, lỗi intermittent hoặc crash. Cần đánh giá:

- Code native/JNI, APM/profiler hoặc JVM TI extension đọc raw memory của object.
- Thư viện serialization/proxy/ORM có đường code dùng `Unsafe.objectFieldOffset` hoặc giữ cache offset không tương thích.
- Framework dùng internal API để suy luận kích thước/class pointer/mark word.
- Công cụ heap introspection, debugger, crash dump analyzer và memory agent gắn chặt với HotSpot layout.

**Phân biệt quan trọng:** Không phải mọi cách dùng `Unsafe.objectFieldOffset(field)` đều sai; rủi ro đến từ **offset hard-code**, giả định layout ổn định hoặc sử dụng offset thu được dưới runtime khác. Ưu tiên public APIs, reflection/VarHandle phù hợp và phiên bản thư viện đã kiểm thử với JDK đích.

### 9.2. Đồng bộ `synchronized` và `System.identityHashCode`

Khi compact header hoạt động, JVM vẫn phải hỗ trợ:

- `synchronized` trên đối tượng bình thường, contention và monitor enter/exit;
- `Object.wait()/notify()/notifyAll()` theo hợp đồng JVM;
- `System.identityHashCode(Object)` và các trường hợp object vừa có hash, vừa được khóa;
- GC di chuyển object và cập nhật metadata.

Đây là những đường code nên có trong regression tests, nhất là khi ứng dụng dùng nhiều locks, virtual threads hoặc thư viện concurrent. Đừng viết tay giải mã mark word trong Java để “đọc lock state”, vì đây không phải giao diện được JLS/JVMS bảo đảm cho ứng dụng.

### 9.3. GC, CDS, AOT và container

Compact Object Headers là thay đổi **layout**, không phải thuật toán GC. Nó có thể được dùng với các collector mà phiên bản HotSpot tương ứng hỗ trợ, nhưng thành phần GC vẫn quyết định pause, throughput và cách di chuyển object. G1, ZGC hoặc Shenandoah có các đặc trưng khác nhau; **benchmark bằng collector thực tế**.

Các tính năng khác trong module Java 24 như **AOT class loading/linking (JEP 483)**, **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)** và **virtual threads** là các khả năng **độc lập**. Chúng có thể gián tiếp thay đổi lượng class, object hoặc tiến trình startup của ứng dụng, nhưng không cần sửa cú pháp Java để “cho phép compact header”.

Khi chạy trong container, cần đo **heap + non-heap + native memory**. Ngay cả nếu live heap nhỏ hơn, cấu hình `-Xmx` và giới hạn cgroup không tự giảm theo; muốn tăng mật độ deployment phải kiểm tra memory headroom, GC behavior và SLA.

## 10. Checklist nâng JDK 24 → 25/26 → 27

| Việc cần làm | JDK 24 → 25/26 | JDK 25/26 → 27 |
|---|---|---|
| Cờ khởi động | Nếu cần COH, thay cặp experimental bằng **`-XX:+UseCompactObjectHeaders`**. | Xóa cờ bật không cần thiết (feature mặc định ON); cân nhắc `-XX:-UseCompactObjectHeaders` **chỉ để chẩn đoán ngắn hạn**. |
| Trạng thái sản phẩm | Chuyển từ thử nghiệm sang product feature, vẫn OFF mặc định. | Tính năng mặc định ON theo JEP 534. |
| Compressed class pointer | Kiểm tra code/flag cũ, tránh giả định pointer field cố định. | Bỏ cờ `UseCompressedClassPointers` vì đã obsolete. |
| CDS archives | Không mang archive được tạo thủ công từ JDK 24 sang JDK mới. | Dùng archive phù hợp JDK 27 và layout mặc định; không sao chép archive giữa releases. |
| Tooling | Cập nhật JOL, profilers, agents, JNI/Unsafe-dependent libraries. | Kiểm thử lại do COH đã bật mặc định kể cả khi bạn không cấu hình. |
| Tính đúng đắn | Unit/integration/soak tests với hash/locking/GC. | Tương tự; bổ sung test source cũ có offset cứng. |
| Hiệu năng | Benchmark cùng JDK và workload có/không COH. | Lưu baseline non-compact cho chẩn đoán; đo startup, heap, GC và p95/p99. |
| Triển khai | Opt-in theo từng nhóm máy/canary nếu có ích. | Canary bản upgrade, có rollback về JVM/JDK cũ hoặc tắt flag **tạm thời** khi điều tra. |

**Lưu ý:** Tắt compact header trên JDK 27 để so sánh không phải là một chiến lược dài hạn, vì option được dự kiến loại bỏ trong tương lai. Nếu gặp thư viện phụ thuộc vào raw object layout, cần cập nhật hoặc thay thư viện.

### 10.1. Quy trình canary

```mermaid
flowchart TD
    A["Xác định bản JDK đích và runtime vendor"] --> B["Rà soát Unsafe/JNI/agents và CDS"]
    B --> C["Build + unit/integration tests"]
    C --> D["So sánh header ON/OFF trên cùng JVM"]
    D --> E{"Có regression hoặc lỗi?"}
    E -->|"Có"| F["Khoanh vùng native tool, field offsets, locking, GC"]
    F --> G["Cập nhật code/tool và chạy lại"]
    E -->|"Không"| H["Canary traffic thực có giám sát"]
    G --> D
    H --> I{"Heap, RSS, pause, p99 đạt mục tiêu?"}
    I -->|"Có"| J["Tăng dần rollout"]
    I -->|"Không"| F
```

Quy trình trên nhằm tránh hai thái cực: **bỏ qua một cải tiến mặc định có thể giảm footprint**, hoặc **bật tính năng rồi mặc định kết quả luôn nhanh hơn**. Lợi ích phải được đo và ghi nhận theo metric của dịch vụ.

## 11. Những câu hỏi thường gặp

### 11.1. Bật Compact Object Headers có cần sửa source Java không?

**Thông thường không.** JVM thay đổi header, không đổi Java object model, cách truy cập field trong mã nguồn hay yêu cầu biên dịch của `javac`. Ngoại lệ thực tế là code/native tool dựa vào internal object layout, hard-coded field offsets hoặc cấu trúc mark word. Đó là điểm cần rà soát và sửa, không phải thay đổi ngôn ngữ Java.

### 11.2. JEP 450 có phải preview feature và cần `--enable-preview` không?

**Không.** Ở JDK 24 nó là **HotSpot experimental VM feature** dùng `UnlockExperimentalVMOptions`. `--enable-preview` kích hoạt các tính năng *ngôn ngữ/VM preview* tương ứng của compiler/runtime; không có tác dụng bật compact headers. Đến JDK 25, COH là product feature và đến JDK 27 thì bật mặc định.

### 11.3. Có phải mọi object nhỏ hơn 4 byte?

**Không.** Đây là mức giảm **header thường gặp từ 12 B xuống 8 B**, còn kích thước object đã căn chỉnh phụ thuộc field, array length và padding. Ví dụ đối tượng chứa một `int` có thể vẫn chiếm 16 B ở cả hai chế độ; đối tượng rỗng có thể từ 16 B xuống 8 B.

### 11.4. Object có còn identity hash và monitor không?

**Có.** `System.identityHashCode`, `synchronized` và monitor semantics vẫn phải được JVM bảo đảm. Cách biểu diễn metadata khác đi không thay đổi hợp đồng lập trình Java thông thường.

### 11.5. Có thể dùng cùng cờ cho JDK 24, 25 và 27 không?

**Không nên.** JDK 24 đòi hỏi unlock experimental; JDK 25/26 dùng product flag; JDK 27 **mặc định bật**, chỉ nên tắt tạm để chẩn đoán. Mang nguyên launcher cũ dễ gây warning, lỗi hoặc duy trì phương án không còn phù hợp.

### 11.6. Việc tăng số lượng class động có ảnh hưởng không?

**Có thể.** Compact header sử dụng mã hóa nén class pointer với giới hạn biểu diễn gần **4 triệu class**. Phần lớn ứng dụng không tiến gần mức này, nhưng hệ thống sinh hàng triệu class loader/hidden classes cần kiểm soát số class đang tồn tại và test thực tế.

### 11.7. Compact Object Headers và AOT cache có giống nhau không?

**Không.** COH thay đổi **metadata per-object** trong heap; AOT cache tối ưu **công việc khởi động/nạp-liên kết**. Cả hai có thể tác động tới performance, nhưng kiểm thử riêng và chú ý khả năng tương thích CDS/AOT artifacts với header layout/JDK.

## 12. Bảng lỗi và chẩn đoán

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Unrecognized VM option 'UseCompactObjectHeaders'` | JVM quá cũ, bản vendor không hỗ trợ hoặc sai option. | Xem `java -version`, chọn HotSpot JDK 24+ được hỗ trợ và kiểm tra cờ thực tế. |
| VM báo option là experimental | Bật COH trên JDK 24 mà chưa unlock. | Chỉ cho môi trường JDK 24 lịch sử: đặt `-XX:+UnlockExperimentalVMOptions` trước `-XX:+UseCompactObjectHeaders`. |
| Bật cờ trên JDK 25 nhưng footprint không đổi đáng kể | Nhiều object bị padding hấp thụ, hoặc heap bị chi phối bởi arrays/off-heap. | Đo shallow sizes + live heap, phân tích histogram và workload thực tế. |
| JDK 27 giảm footprint dù không có cờ | **Đúng hành vi mới** do JEP 534. | Ghi nhận COH mặc định, benchmark trên cùng runtime nếu muốn xác nhận. |
| JDK 27 cảnh báo `UseCompressedClassPointers` bị bỏ qua | Flag đã obsolete trong JDK 27. | Gỡ flag khỏi launcher. Để test COH OFF dùng `-XX:-UseCompactObjectHeaders` tạm thời. |
| Test dùng `Unsafe` bắt đầu đọc sai field | Code giả định offset/mark word cố định. | Sửa để không phụ thuộc layout; cập nhật framework/agent và kiểm tra field offsets. |
| Agent native/JVM crash chỉ khi COH ON | Tool giả định header cũ hoặc không hỗ trợ JDK mới. | Dừng rollout, update agent/JDK, tái hiện trên môi trường cô lập và báo vendor. |
| Startup chậm khi thử COH ở JDK 24 | CDS archive phù hợp không đi kèm JDK 24 Oracle. | Nhận diện đây là giới hạn lịch sử; không suy ra COH làm startup chậm. Dùng runtime hiện hành hoặc kiểm tra CDS rõ ràng. |
| GC p99 tăng dù heap giảm | Workload/collector/heap sizing chịu đánh đổi khác. | Benchmark cùng GC, target latency, heap/container limits; không đánh giá chỉ từ size object. |
| `Class loading` lỗi khi sinh số class cực lớn | Đạt giới hạn biểu diễn class index hoặc áp lực metaspace/class loader khác. | Giảm class generation, cập nhật tooling, kiểm thử giới hạn và cân nhắc thiết kế. |

## 13. Bài tập thực hành

**Bài 1 — Tính toán header:** Một đối tượng có 2 field `int`, căn chỉnh 8 byte. So sánh kích thước nếu header 12 B và 8 B. **Gợi ý:** 12 + 8 = 20 B làm tròn thành 24 B; 8 + 8 = 16 B.

**Bài 2 — Tại sao không phải đối tượng nào cũng giảm?** Một đối tượng có một field `int`. Trước: 12 + 4 = 16 B; sau: 8 + 4 = 12 B rồi căn chỉnh thành 16 B. Hãy giải thích vai trò của padding và lý do không được nhân 4 byte với tổng số object rồi kết luận đúng về heap.

**Bài 3 — Di trú launcher:** Cho:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

Hãy viết lệnh nên dùng để thử nghiệm trên JDK 25, và lệnh production mặc định trên JDK 27. **Gợi ý:** JDK 25 chỉ cần `-XX:+UseCompactObjectHeaders`; JDK 27 không cần cờ bật.

**Bài 4 — Đo object size:** Dùng `SizeAgent` và `HeaderSizeDemo` trên JDK 25/26 với flag ON/OFF. So sánh `Object`, `Pair`, `Long`, `Integer` và mảng. Giải thích vì sao API chỉ đo shallow size và vì sao không phải số đo RSS.

**Bài 5 — Kiểm soát native dependency:** Tìm code dùng `Unsafe.getLong(obj, fixedOffset)`, cached field offsets, JNI, JVM TI hoặc native profiler. Giải thích những giả định có thể sai với compact headers và đề xuất test trước rollout trên JDK 27.

**Bài 6 — Thiết kế benchmark:** Lập một kế hoạch đo p50/p95/p99 latency, live heap, peak RSS, GC pauses và throughput cho cùng build app trên JDK 27 với header ON/OFF. Nêu cách giữ cố định GC, heap, startup/CDS và warm-up; nêu kết luận nào có thể và không thể rút ra.

**Bài 7 — Phân biệt tính năng:** So sánh Compact Object Headers với `Stream.gather(...)`, virtual threads và AOT cache: API Java source nào cần sửa? Cơ chế nào chủ yếu tác động layout, nạp/liên kết, đồng thời hay biến đổi pipeline?

## 14. Quyết định sử dụng trong dự án hiện tại

| Dự án | Lựa chọn hợp lý |
|---|---|
| Ứng dụng mới trên JDK 27 / HotSpot | **Giữ mặc định** COH ON; monitor heap và hiệu năng, rà soát native tooling. |
| Ứng dụng JDK 25/26, nhiều object nhỏ | Thử `-XX:+UseCompactObjectHeaders` trên môi trường benchmark/canary, rollout nếu thực sự có ích và tương thích. |
| Ứng dụng JDK 24 đang phải duy trì | Hiểu JEP 450/experimental flag để chẩn đoán; ưu tiên **nâng JDK** hơn là bật tính năng experimental trên bản cũ. |
| Công cụ lưu object bằng memory offsets hoặc agent native | Cập nhật library/vendor, viết test layout-independent và kiểm tra trên JDK 27; không giữ cờ tắt COH lâu dài. |
| Ứng dụng có chủ yếu mảng lớn/off-heap | Có thể có lợi ích rất nhỏ; quyết định bằng đo heap và RSS thực. |
| Dịch vụ dùng CDS/AOT và muốn giảm startup | Kiểm chứng **đồng thời** header mode, CDS archive và JVM version; COH không tự thay thế tuning startup. |

Nội dung JEP 450 vẫn có giá trị để hiểu **vì sao JDK 27 dùng header 8 byte**. Nhưng khi viết tài liệu cấu hình **hôm nay**, phải nêu rõ chuyển tiếp **experimental (24) → product opt-in (25–26) → default ON (27)**, thay vì chỉ dạy cờ thử nghiệm của JDK 24 như một best practice chung.

## 15. Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) — thiết kế layout 64-bit và trạng thái experimental ở JDK 24.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ghi nhận giảm header 96/128 xuống 64 bit và cặp cờ experimental.
3. [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — cách bật COH và lưu ý riêng về CDS archives ở JDK 24.
4. [OpenJDK — JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) — thành product feature trên JDK 25.
5. [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — xác nhận feature không còn experimental.
6. [Oracle JDK 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — `UseCompactObjectHeaders` là product option, OFF mặc định, CDS archives hỗ trợ.
7. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — mặc định ON trên JDK 27.
8. [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — header 64-bit là mặc định.
9. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — cờ tạm tắt COH và việc `UseCompressedClassPointers` trở thành obsolete.
10. [Oracle JDK 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:-UseCompactObjectHeaders`, `ObjectAlignmentInBytes`, `UseCompressedOops`.
11. [Oracle JDK 27 — GC Tuning, Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) — tác động tới heap và giới hạn số class.
12. [Oracle Java SE 27 — `Instrumentation.getObjectSize`](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/Instrumentation.html#getObjectSize(java.lang.Object)) — phép đo ước lượng shallow object size.
13. [OpenJDK — JOL (Java Object Layout)](https://openjdk.org/projects/code-tools/jol/) — công cụ phân tích layout và padding của object.
14. [Inside.java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) — xác nhận Compact Object Headers trở thành mặc định.

> **Giới hạn:** Các con số kích thước trong bài mang tính minh họa cho HotSpot 64-bit và alignment thường gặp, không phải đặc tả bố trí đối tượng của mọi JVM. Đo trên môi trường chạy thực tế và kiểm tra đầy đủ tương thích native/agent trước rollout. Đây là sản phẩm viết nội dung STEP 4, chưa qua vòng Content QA/benchmark chuyên môn của các bước sau.
