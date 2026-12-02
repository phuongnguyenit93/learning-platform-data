# Giới hạn `--release`, runtime và khả năng chạy bytecode preview giữa các phiên bản

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Cờ tính năng và tương thích.
>
> **Mục tiêu:** phân biệt JDK dùng để biên dịch, `--release` đích, API khi build, phiên bản class file và JVM thực sự chạy; kiểm tra khả năng chạy code Java 24 ổn định so với code dùng preview; xây quy trình nâng cấp không dựa vào những cờ hay giả định đã lỗi thời.

**Nguyên tắc quan trọng:** `javac --release N` chọn **mức ngôn ngữ, class file và API nền tảng của Java SE N** trong phạm vi compiler hỗ trợ. Nó không biến một tính năng **preview** của bản Java cũ thành tính năng ổn định, cũng không chứng minh mọi dependency và cấu hình runtime đều tương thích. Một class file phụ thuộc preview của **JDK 24** chỉ có thể được JVM **JDK 24** tải khi bật `--enable-preview`; JVM JDK 25, 26, 27 hoặc mới hơn **không được tải class file preview 24**, kể cả có bật preview của chính bản mới đó.

Nội dung này áp dụng cho Java 24 (JEPs chuẩn như Stream Gatherers, Class-File API, virtual threads/JEP 491, AOT, thuật toán hậu lượng tử) và cho công việc phát triển trên JDK mới hiện nay. **Preview là trạng thái của tính năng ở một release xác định**, không phải đặc tính bất biến của tên API. Hãy kiểm tra JEP, Java Language Specification, Java Virtual Machine Specification và tài liệu `javac` của phiên bản sẽ triển khai.

## 1. Có nhiều “phiên bản Java” trong cùng một lần chạy

| Khái niệm | Ví dụ | Điều nó quyết định |
| --- | --- | --- |
| **Compiler JDK** | `javac 27` | Phiên bản trình biên dịch thực thi, các mức `--release` được hỗ trợ và preview **của JDK 27** |
| **Source language level** | `--release 21` | Cú pháp Java nào được chấp nhận khi biên dịch |
| **Platform API level** | `--release 21` | API Java SE/JDK đã công khai ở release 21 mà mã được quyền tham chiếu khi biên dịch |
| **Class file version** | `65.0`, `68.0`, `68.65535` | JVM nào có quyền nạp class file; `65535` có nghĩa đặc biệt đối với preview |
| **Runtime JDK** | `java 24` hoặc `java 27` | JVM, module, API, preview features và tùy chọn VM thật sự có sẵn khi chạy |
| **Library/build/test runtime** | JAR từ dependency, JVM test fork, container | Các lớp và dịch vụ thực tế cần hoạt động cùng ứng dụng |

Ba tình huống khác nhau:

1. Biên dịch bằng **JDK 27** với `--release 21` rồi chạy bằng **JDK 21**: khả thi cho code dùng tính năng/API tương thích release 21 và toàn bộ phụ thuộc hỗ trợ runtime đó.
2. Biên dịch bằng **JDK 24** với `--release 24` rồi chạy bằng **JDK 27**: thường khả thi nếu class file **không phụ thuộc preview** và không có API/triển khai bị thay đổi gây lỗi; vẫn phải kiểm thử thực tế.
3. Biên dịch bằng **JDK 24** có dùng **preview của JDK 24**, tạo `68.65535`, rồi chạy trên **JDK 27** với `--enable-preview`: **không hợp lệ**, vì cờ của JDK 27 chỉ bật preview **của JDK 27**.

```text
   JDK biên dịch (javac 24/25/26/27)
              │
              ├── --release N
              │     ├── ngôn ngữ ở N
              │     ├── API công khai ở N
              │     └── major version class file của N
              │
              └── --enable-preview + release hiện hành
                    └── class sử dụng preview có thể mang minor = 65535
                                      │
                                      ▼
                     Runtime JVM phải chấp nhận major/minor
                                      │
                                      ▼
                      API, modules, dependencies, config
                                      │
                                      ▼
                               Ứng dụng chạy
```

Lỗi có thể xảy ra ở bất kỳ tầng nào, nên không dùng duy nhất thông báo `javac BUILD SUCCESS` hoặc `java --version` để kết luận một ứng dụng đã tương thích.

## 2. `--release` giới hạn những gì?

Theo tài liệu lệnh `javac`, `--release N` yêu cầu compiler:

- Dùng cú pháp và quy tắc ngôn ngữ thuộc **Java SE N**.
- Xuất class file với **major version** dành cho Java N.
- Kiểm tra các lời gọi đến API Java SE/JDK đã công khai ở **N**, không vô tình cho mã đích cũ gọi API chỉ có ở JDK compiler mới.

Đây là lựa chọn nên dùng khi **biên dịch trên JDK mới cho runtime Java cũ**.

```bash
# Đang dùng một javac hỗ trợ release 21, chẳng hạn javac từ JDK 24.
javac --version
javac --release 21 Portable.java
```

Ví dụ `Portable.java` không phụ thuộc API của Java 24:

```java
import java.util.List;

public class Portable {
    public static void main(String[] args) {
        List<String> values = List.of("A", "B", "C");
        System.out.println(values.size());
    }
}
```

Với `javac --release 21 Portable.java`, class file thông thường có **major 65, minor 0**. Nó có thể chạy trên Java 21, 24 hoặc mới hơn nếu toàn bộ điều kiện runtime đáp ứng. Chẳng hạn Java 17 không hỗ trợ class file major 65, nên bản build đó không dành cho runtime 17.

### 2.1. Phân biệt `--release`, `--source` và `--target`

| Tùy chọn | Phạm vi | Giới hạn |
| --- | --- | --- |
| `--source N` | Cú pháp/ngôn ngữ Java N | **Không đủ** để khóa API nền tảng vào Java N |
| `--target N` | Định dạng class file cho JVM ở mức N | **Không đủ** để khóa API được gọi vào Java N |
| `--release N` | Ngôn ngữ + target class file + API nền tảng Java N | Có hỗ trợ **một số** bản Java trước, tùy bản `javac`; không sửa phụ thuộc bên ngoài |

Không dùng `--release N` đồng thời với `--source` hoặc `--target` trong cùng lần gọi `javac`: đây là tổ hợp cờ không hợp lệ. Chỉ dùng `--source`/`--target` cho các trường hợp đặc biệt có kiểm soát, đồng thời bảo đảm đúng bộ thư viện của runtime mục tiêu.

Một lỗi lịch sử dễ mắc là chỉ dùng `-source 8 -target 8` trên compiler mới nhưng lại gọi phương thức `List.of(...)` của Java 9. Cú pháp cũ có thể biên dịch vì compiler thấy thư viện mới, song Java 8 không có API đó. Với target Java 8, `--release 8` sẽ phát hiện vấn đề ngay lúc compile. Ví dụ này chỉ minh họa lý do cần API checking, không phải khuyến nghị chạy một runtime đã hết hỗ trợ.

### 2.2. `--release` không phải bộ giả lập runtime cũ

`--release N` **không**:

- Chạy test trên JVM Java N hoặc thay thế việc có runtime Java N.
- Kiểm chứng version bytecode của mọi **JAR dependency** được lấy từ Maven/Gradle.
- Chuyển đổi thư viện native/JNI, hành vi GC, TLS, timezone data hay cấu hình JVM về phiên bản N.
- Bảo đảm các thư viện dùng reflection, ServiceLoader hoặc dynamic class loading không gặp lỗi runtime.
- Cho phép dùng một API xuất hiện từ Java 24 rồi “hạ xuống Java 21” bằng cách chọn release 21.
- Bật preview cũ của Java N khi compiler đang ở một release mới hơn.

Với target Java có JPMS, `--release` còn có ràng buộc về việc mở rộng `exports` của module nền tảng: không dùng `--add-exports` để lách các package JDK nội bộ đã bị khóa trong API của release đích. Để triển khai bền vững, hãy dùng API được hỗ trợ và mô tả sự cần thiết của phụ thuộc bằng module descriptor nếu dự án dùng modules.

## 3. API chuẩn Java 24 không thể được “backport” bằng `--release 21`

**Stream Gatherers** (JEP 485) và **Class-File API** (JEP 484) trở thành API chuẩn trong Java 24. Khi source thực sự dùng `java.util.stream.Gatherers` hoặc `java.lang.classfile`, mức API tối thiểu là **Java 24**, bất kể compiler mới đến đâu.

Ví dụ:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class Api24 {
    public static void main(String[] args) {
        var groups = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(groups); // [[1, 2], [3, 4], [5]]
    }
}
```

Với JDK 24 hoặc JDK mới có hỗ trợ source/API Java 24:

```bash
# Được: API chuẩn đã xuất hiện trong Java 24.
javac --release 24 Api24.java
java Api24
```

Còn:

```bash
# Bị lỗi biên dịch: java.util.stream.Gatherers chưa có ở Java 21.
javac --release 21 Api24.java
```

Thêm `--enable-preview` **không sửa được lỗi API vắng mặt** ở bản Java cũ: Gatherers không còn là preview ở Java 24 và `--release 21` không được mở khóa API Java 24.

**Tách một loại thay đổi khác:** cải tiến `synchronized` trên virtual threads của **JEP 491** là thay đổi runtime từ JDK 24; nó không thêm từ khóa cần biên dịch với `--release 24`. Một đoạn source dùng `synchronized` và virtual threads chuẩn Java 21 có thể được biên dịch với `--release 21` rồi chạy trên Java 24+ để hưởng cơ chế monitor mới. **Tương thích cú pháp/API không đồng nghĩa hiệu năng hoặc cơ chế runtime của mọi JDK giống nhau.**

## 4. Major/minor version của `.class`: hai số phải kiểm tra

Theo Java Virtual Machine Specification, header class file chứa:

```text
CA FE BA BE       // magic number
minor_version      // số không dấu 16-bit
major_version      // số không dấu 16-bit
... constant pool và cấu trúc còn lại ...
```

Từ Java 12 (major từ 56 trở lên), **minor chỉ được là 0 hoặc 65535**:

- `M.0`: class file thông thường, **không phụ thuộc vào preview VM features theo dấu version**.
- `M.65535`: class file phụ thuộc **preview features của chính release mang major M**.

| Java SE | Major class file | Ví dụ class thông thường | Class phụ thuộc preview nếu có |
| --- | ---: | --- | --- |
| Java 17 | 61 | `61.0` | `61.65535` |
| Java 21 | 65 | `65.0` | `65.65535` |
| Java 23 | 67 | `67.0` | `67.65535` |
| **Java 24** | **68** | **`68.0`** | **`68.65535`** |
| Java 25 | 69 | `69.0` | `69.65535` |
| Java 26 | 70 | `70.0` | `70.65535` |
| Java 27 | 71 | `71.0` | `71.65535` |

Số `65535` là **định dạng đánh dấu preview**, không phải “Java 65535” hay một cấp vá lỗi. Không phải mọi class được build trong lệnh có `--enable-preview` đều nhất thiết có minor 65535; hãy kiểm tra **tệp `.class` thực tế**. Chỉ class thực sự phụ thuộc preview theo quy tắc JVM mới chịu giới hạn nạp nghiêm ngặt theo đúng release của nó.

### 4.1. Kiểm tra bytecode bằng `javap`

```bash
javac --release 21 Portable.java
javap -verbose Portable
```

Trong phần đầu output sẽ có những dòng tương tự:

```text
  minor version: 0
  major version: 65
```

Để lọc khi xem trên Linux/macOS:

```bash
javap -verbose Portable | grep -E "minor version|major version"
```

Hoặc trên PowerShell:

```powershell
javap -verbose Portable | Select-String "minor version|major version"
```

Dùng bản `javap` đủ mới để đọc class format được tạo; công cụ quá cũ có thể không hiểu định dạng mới. Với JAR, xác định chính xác class cần kiểm tra (và multi-release JAR entry nếu có):

```bash
jar tf app.jar
javap -verbose -classpath app.jar com.example.Main
```

Một JAR có thể trộn các class từ nhiều dependency và một số class phụ thuộc preview. Việc class entry point mang `68.0` **không chứng minh** mọi class khác đều không có `68.65535`. Kiểm tra toàn bộ artifact và phụ thuộc thực tế khi chuẩn bị phát hành.

## 5. Hợp đồng nạp bytecode preview: cùng release, phải bật cờ

Quy tắc của JVM cho Java SE N (N từ 12):

1. Class file `M.65535` tương ứng Java N **chỉ** được nạp khi runtime cũng là **Java N** và **preview của N đã bật**.
2. JVM của bản Java **khác N** không được nạp class `M.65535` đó, **kể cả** runtime khác đang dùng `--enable-preview`.
3. Class file thông thường `M.0` có thể nạp trên JVM hỗ trợ major M và không bị đánh dấu phụ thuộc preview, nhưng vẫn có thể lỗi vì API, module, dependency hoặc tương thích nhị phân.

Điều này làm preview khác hẳn chiến lược tương thích ngược của class file ổn định. Ví dụ:

```text
             Preview .class 68.65535 (biên dịch trên JDK 24)
                            |
           +----------------+----------------+
           |                |                |
       JVM JDK 24       JVM JDK 24        JVM JDK 25+
    --enable-preview     không bật         --enable-preview
           |                |                |
          PASS             FAIL              FAIL
                            (preview         (preview 25/26/27
                             disabled)       khác preview 24)
```

Dù tính năng từng preview trong Java 24 đã được chuẩn hóa từ Java 25, **class `68.65535` cũ vẫn không trở thành `69.0` tự động**. Cần **biên dịch lại source tương thích** trên compiler JDK 25+ theo source/release phù hợp, rồi kiểm tra kết quả.

## 6. Ví dụ cụ thể: source dùng preview Java 24, không dùng được class cũ trên JDK 25

**Flexible Constructor Bodies** (JEP 492) là preview trong JDK 24 nhưng thành tính năng chuẩn ở Java 25 (JEP 513). Dùng nó để minh họa sự khác nhau giữa **source hợp lệ ở Java mới** và **bytecode preview của bản cũ**.

Lưu dưới tên `PreviewCtor24.java`:

```java
import java.util.Objects;

class BaseTicket {
    BaseTicket(String id) {
        System.out.println("Base receives: " + id);
    }
}

public class PreviewCtor24 extends BaseTicket {
    private final String id;

    PreviewCtor24(String raw) {
        // Prologue trước lời gọi super(...): preview trong Java 24.
        String checked = Objects.requireNonNull(raw, "raw").strip();
        if (checked.isEmpty()) {
            throw new IllegalArgumentException("Empty ID");
        }
        super(checked);
        this.id = checked;
    }

    public static void main(String[] args) {
        System.out.println(new PreviewCtor24("  T-001  ").id);
    }
}
```

### 6.1. Biên dịch và chạy đúng JDK 24

```bash
java --version
javac --version
javac --enable-preview --release 24 PreviewCtor24.java
java --enable-preview PreviewCtor24
javap -verbose PreviewCtor24
```

Kết quả chương trình khi bật preview:

```text
Base receives: T-001
T-001
```

`javap -verbose PreviewCtor24` đối với class dùng cú pháp preview Java 24 sẽ có phiên bản:

```text
  minor version: 65535
  major version: 68
```

Đây là **`68.65535`**, không phải `68.0`. Nếu bỏ `--enable-preview` ở dòng lệnh Java 24, JVM không nạp class preview đó. Khi biên dịch, `javac` cũng sẽ yêu cầu bật preview và có thể in cảnh báo; dùng `-Xlint:preview` khi cần biết các vị trí trong source đang dựa vào preview.

### 6.2. Chuyển sang JDK 25 trở lên

**Không chuyển nguyên các file `.class`** đã biên dịch bằng JDK 24 preview sang JDK 25. JVM 25 có thể nạp `68.0` bình thường, nhưng **từ chối `68.65535`** theo JVMS.

Vì source của ví dụ dùng Flexible Constructor Bodies đã chuẩn từ JDK 25, trên **JDK 25** có thể biên dịch lại bằng:

```bash
# Thực hiện bằng javac và java của JDK 25, tại môi trường build sạch.
javac --release 25 PreviewCtor24.java
java PreviewCtor24
javap -verbose PreviewCtor24
```

Class biên dịch từ JDK 25 ở source level 25 có thể có `69.0` (không có marker preview nếu không dùng tính năng preview khác) và chạy trên JDK 25+ có hỗ trợ. Nó **không** chạy trên JDK 24 vì major 69 mới hơn JVM 24. Nếu dùng compiler JDK 26/27 để xây cho runtime JDK 25, có thể chọn `--release 25` **nếu source/API đều tương thích** và bản compiler hỗ trợ giá trị này.

**Không dùng** `javac --release 24 --enable-preview` từ JDK 25/26/27 để “xây lại preview của Java 24”: `--enable-preview` khi **biên dịch** chỉ hỗ trợ **preview của release hiện hành của chính `javac`**. Nếu mã còn dùng tính năng preview từng có trong JDK 24 nhưng đã bị bỏ hoặc sửa ngữ nghĩa, phải cập nhật source, không chỉ điều chỉnh cờ.

## 7. Ma trận tương thích runtime: đọc từng hàng đúng

| Class file / điều kiện biên dịch | JVM 21 | JVM 24 | JVM 25+ (gồm 27) |
| --- | --- | --- | --- |
| `65.0`, code/API Java 21 ổn định | **Có thể chạy** | **Có thể chạy** | **Có thể chạy** |
| `68.0`, code/API Java 24 ổn định | **Không**: JVM quá cũ | **Có thể chạy** | **Có thể chạy** |
| `68.65535`, preview Java 24 | **Không** | **Chỉ khi `--enable-preview`** | **Không**, kể cả bật `--enable-preview` |
| `69.0`, code/API Java 25 ổn định | **Không** | **Không** | **Có thể chạy** từ JVM 25 |
| `71.0`, code/API Java 27 ổn định | **Không** | **Không** | **Chỉ JVM 27+** |

“Có thể chạy” nghĩa là **định dạng class file được JVM chấp nhận về phiên bản**; ứng dụng còn cần API hiện diện, dependency hợp lệ, module resolution, native libraries và sự tương thích runtime. Đặc biệt, một file `65.0` có thể do bytecode transformer tạo và tham chiếu một API không có trên Java 21; chỉ nhìn header không đủ kết luận cả chương trình chạy đúng.

**Hai nhầm lẫn phổ biến:**

- Java 27 hỗ trợ **major 68.0** không có nghĩa Java 27 hỗ trợ **68.65535**. JVM nhận diện release preview qua **cả major lẫn minor**.
- `java --enable-preview` trên Java 27 chỉ cho phép dùng preview **Java 27**, không bật lại bất kỳ preview Java 24 nào đã tồn tại trong lịch sử.

## 8. Các lệnh cờ phải đặt đúng chỗ và đúng phiên bản

### 8.1. Khi biên dịch

```bash
# Mã chỉ dùng cú pháp/API ổn định của Java 24:
javac --release 24 Api24.java

# Mã thật sự sử dụng preview của Java 24:
javac --enable-preview --release 24 PreviewCtor24.java

# Trên compiler JDK 24: không dùng preview 24 với release 21:
javac --enable-preview --release 21 Portable.java
```

Lệnh thứ ba **bị từ chối** vì `--enable-preview` phải đi với **mức release hiện hành** của compiler, tức **24** khi dùng `javac` JDK 24. Có thể thay `--release 24` bằng `-source 24` cùng `--enable-preview` trong những trường hợp phù hợp, nhưng thông thường `--release` rõ ràng hơn vì kiểm tra cả platform API.

### 8.2. Khi chạy

```bash
# JVM JDK 24: class phụ thuộc preview 24
java --enable-preview PreviewCtor24

# JVM JDK 24: class ổn định, không cần preview
java Api24
```

Đặt `--enable-preview` **trước tên main class hoặc `-jar app.jar`** để JVM nhận nó là tùy chọn. Sau `-jar app.jar`, chuỗi đó là tham số chương trình nếu ứng dụng không tự xử lý. Nếu dependency được load ở một thời điểm trễ, lỗi preview version có thể xuất hiện **sau khi ứng dụng bắt đầu chạy**, chứ không nhất thiết ngay ở `main`.

### 8.3. Những cơ chế cần phân biệt

| Cơ chế | Cờ/cách dùng | Có ràng buộc preview class file không? |
| --- | --- | --- |
| Java language/API **preview** | `--enable-preview` của đúng release khi build và runtime | **Có thể** sinh class `M.65535`, phải đối chiếu `javap` |
| API **incubator** | `--add-modules` với tên module thích hợp | Là cơ chế khác; không tự tạo marker preview chỉ vì là incubator |
| Tính năng JVM **experimental** | `-XX:+UnlockExperimentalVMOptions` và cờ tính năng cụ thể khi còn experimental | Không có nghĩa mã Java đang phụ thuộc preview của ngôn ngữ |
| API/tính năng **chuẩn Java 24** | Gọi API theo source/release thích hợp | Không cần `--enable-preview` chỉ vì ra mắt ở Java 24 |
| JVM flags/product options | Theo tài liệu runtime tương ứng | Không sửa classfile version đã biên dịch |

Ví dụ, Stream Gatherers và Class-File API đã chuẩn hóa ở JDK 24, còn cải tiến pinning của virtual threads (JEP 491) là cơ chế runtime. Các thay đổi AOT/mật mã hậu lượng tử có điều kiện triển khai riêng; **không** tự động gắn với flag `--enable-preview`. Đọc trạng thái từng JEP trước khi cấu hình build.

## 9. Khi nâng cấp JDK: cần biên dịch lại thứ gì?

### 9.1. Trường hợp ứng dụng chỉ dùng API chuẩn

Ví dụ ứng dụng Java 24 sử dụng `Stream.gather(...)`, class file `68.0` có thể tiếp tục chạy trên JDK 25/26/27 khi thư viện/runtime còn tương thích. **Không bắt buộc phải recompile chỉ vì đổi JVM**, nhưng vẫn cần kiểm thử hệ thống trên runtime mới (module, reflection, native access, provider bảo mật, GC, performance, tools).

Nếu cần chạy cả Java 21, phải **đổi source hoặc tách module dùng API 24**; biên dịch toàn bộ code chứa `Gatherers` với `--release 21` sẽ bị từ chối.

### 9.2. Trường hợp có `M.65535`

Bắt buộc xem lại **source**, tính năng preview hiện được xử lý thế nào:

1. **Đã chuẩn hóa ở release mới**: chuyển sang API/cú pháp chuẩn, biên dịch lại bằng `--release` của bản hỗ trợ; ví dụ Flexible Constructor Bodies thành chuẩn Java 25.
2. **Preview đã thay đổi**: sửa source theo đặc tả mới, không lấy behavior cũ làm hợp đồng.
3. **Preview bị rút hoặc ngừng phát triển**: thay bằng giải pháp chuẩn tương ứng; tránh khóa dự án vào bản JVM cũ.
4. **Có preview của release mới khác**: chỉ dùng `--enable-preview` khi có lý do rõ ràng, đúng compiler, đúng runtime và có kế hoạch nâng cấp.

**Không sử dụng bytecode rewriting để đổi `68.65535` thành `68.0` như cách “chuyển đổi tính năng”.** Marker preview thể hiện phụ thuộc vào semantics mà JVM khác có thể không hỗ trợ. Sửa header hoặc constant pool tùy tiện có thể gây lỗi xác minh class hoặc hành vi không xác định theo hợp đồng, không thay thế recompile và test.

### 9.3. Thư viện bên thứ ba cũng có giới hạn

Ứng dụng có thể build với `--release 21` nhưng chứa dependency đã build với `68.0` hoặc `68.65535`. Nếu compiler thật sự cần resolve các class đó, có thể báo lỗi ngay ở build; nếu được load qua reflection/plugin muộn, lỗi có thể xuất hiện khi chạy.

Khi xây thư viện dùng chung cho nhiều runtime, cần kiểm tra **cả class file của thư viện và các dependency transitives**, không chỉ `main` của ứng dụng. Multi-release JAR còn có thư mục `META-INF/versions/N`, có thể chứa các lớp dành riêng Java N; phải kiểm tra cơ chế chọn lớp theo runtime và mọi nhánh được hỗ trợ.

## 10. CI/CD: một quy trình kiểm thử đúng cho ứng dụng nhiều JDK

Đặt mục tiêu tương thích **trước khi biên dịch**. Ví dụ tổ chức chọn Java 21 là runtime thấp nhất được hỗ trợ, trong khi máy build có JDK 27:

```text
Source chỉ dùng Java 21 API / cú pháp
               │
       javac 27 --release 21
               │
          Class file 65.0
               │
      ┌────────┼─────────┐
      │        │         │
  Test JVM21 Test JVM24  Test JVM27
      │        │         │
      └────── deploy vào runtime thực tế ──────┘
```

Checklist:

1. **Ghim rõ compiler JDK và runtime JDK** qua toolchain, container/image và ma trận CI. Dùng `java --version`, `javac --version` trong log build/test.
2. **Đặt `--release` theo runtime thấp nhất** cần hỗ trợ, không theo số JDK lớn nhất đang cài. Xác nhận compiler đó còn chấp nhận `N` bằng `javac --help`.
3. **Nếu có preview**, build trên đúng JDK của preview, bật flag cả compiler và JVM test; chuẩn bị job bổ sung để phát hiện breakage ở JDK mới.
4. **Kiểm tra artifact phát hành** bằng `javap -verbose` hoặc scanner class files; phát hiện major cao hơn runtime hoặc minor 65535.
5. **Chạy tests trên từng runtime hỗ trợ**, bao gồm integration tests với dữ liệu và dependency thực. Không coi compile `--release` tương đương đã thử nghiệm JVM đó.
6. **Kiểm tra plugin/test fork**: Maven Surefire, Gradle Test, IDE và process do server khởi tạo phải nhận đúng runtime flags; truyền `--enable-preview` vào compiler **không tự động** đặt nó cho JVM chạy test.
7. **Kiểm tra runtime packaging**: executable JAR, module image `jlink`, container image và runtime embedded phải thực sự chứa JDK phiên bản mong muốn.
8. **Chạy kiểm thử sau khi nâng JDK**: lưu baseline cho hành vi, startup, GC, JIT, bảo mật và các service call nhạy cảm; chỉ gỡ cờ preview khi mã và dependency không còn cần.

Ví dụ cấu hình cấp release cho Maven (với compiler plugin hỗ trợ):

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Hoặc Gradle Kotlin DSL khi dùng Java plugin:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

Những dòng này **chỉ định release của lần biên dịch**. JDK dùng thực thi Maven/Gradle, bản Java toolchain và bản JVM test/run cần được cấu hình riêng theo hệ thống build. Đừng gắn cờ preview Java 24 vào một cấu hình `--release 21`.

## 11. Chẩn đoán theo triệu chứng, tránh đoán lỗi

| Triệu chứng | Nguyên nhân điển hình | Hành động |
| --- | --- | --- |
| `invalid source release` hoặc `release version ... not supported` | `javac` quá cũ hoặc đã ngừng hỗ trợ giá trị `--release` chọn | Xác nhận `javac --version`, `javac --help`, cập nhật toolchain hoặc chọn target hợp lệ |
| Compiler báo API `Gatherers` không tồn tại | Đang biên dịch `--release 21` nhưng source gọi API Java 24 | Nâng target tối thiểu lên 24 hoặc thay logic bằng API có trong 21 |
| `--enable-preview` không dùng được với `--release 21` trên JDK 24 | Preview chỉ thuộc release hiện hành của compiler | Dùng JDK 24 và release 24 cho preview 24; không lách để build preview cũ |
| `UnsupportedClassVersionError`, ví dụ major 68 trên JVM 21 | Runtime không hỗ trợ class format mới | Chạy JVM đủ mới hoặc biên dịch lại source với target thấp hơn và API phù hợp |
| `UnsupportedClassVersionError` liên quan `68.65535` trên JVM 24 | Preview class file nhưng chưa bật flag lúc chạy | Nếu thực sự phải dùng preview, chạy `java --enable-preview` bằng chính JDK 24 |
| Runtime JDK 25+/27 từ chối `68.65535` dù bật preview | Class file phụ thuộc preview **của release 24** | Chuyển source sang ngữ nghĩa phiên bản mới và **recompile** |
| `NoSuchMethodError`, `NoClassDefFoundError` | Mismatch API hoặc dependency, class loading, module graph | Kiểm tra classpath/module path, JAR được nạp và API/runtime tương ứng |
| Build PASS nhưng test JVM khác fail | Compiler, test fork, IDE, container dùng các bản Java khác nhau | Ghi version ở từng process; dùng runtime test khớp ma trận |
| Source dùng preview 24 không biên dịch khi `--release 24` trên JDK 27 | Source 24 không cho phép preview đã thuộc release khác | Migrate cú pháp/API và biên dịch theo release mới, không tái bật preview cũ |

**Phân biệt lỗi:** `UnsupportedClassVersionError` liên quan khả năng **nạp class file**, còn `NoSuchMethodError` có thể xuất hiện dù header class hợp lệ nhưng lời gọi nhị phân không khớp API runtime. Mỗi lỗi có hướng điều tra khác nhau.

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Thực hành A — kiểm tra class file ổn định

1. Tạo `Portable.java` từ mục 2, biên dịch trên JDK 24 (hoặc mới hơn) với `--release 21`.
2. Chạy `javap -verbose Portable` và xác định `65.0`.
3. Nếu có JDK 21 và JDK 24, dùng **từng runtime riêng** để chạy cùng `.class`; kiểm tra không chỉ kết quả đầu ra mà cả đường dẫn Java thực.
4. Biên dịch lại bằng `--release 24`, quan sát `68.0`, rồi giải thích vì sao JVM 21 không thể nạp phiên bản này.

### Thực hành B — thử giới hạn API

1. Biên dịch `Api24.java` chứa `Gatherers.windowFixed` với `--release 21` và ghi nhận lỗi.
2. Biên dịch cùng source với `--release 24` và quan sát `68.0`.
3. Giải thích vì sao việc thêm `--enable-preview` không giải quyết API Gatherers vắng mặt trong Java 21.

### Thực hành C — quan sát preview marker

1. Dùng **đúng JDK 24**, biên dịch `PreviewCtor24.java` cùng `--enable-preview --release 24`.
2. Dùng `javap -verbose` kiểm tra `68.65535`.
3. Thử chạy có/không có `java --enable-preview` trên JVM 24, ghi nhận khác biệt.
4. Trên **môi trường thử nghiệm JDK 25** riêng, quan sát việc JVM không nạp `68.65535`, rồi biên dịch lại source theo Java 25 chuẩn và kiểm tra class mới `69.0`.
5. Nêu lý do không được tự sửa minor `65535` xuống `0`.

### Thực hành D — ma trận CI

Thiết kế một dự án thư viện có chính sách “hỗ trợ runtime Java 21, 24, 27”. Đề xuất:

- Compiler JDK được chọn và `--release` đích.
- Danh sách JVM cần chạy unit/integration tests.
- Quy tắc xử lý một dependency chỉ có class `68.0`.
- Cách phát hiện artifact chứa `68.65535`.
- Cách đánh giá khi nhóm muốn dùng Gatherers trong một module cần hỗ trợ Java 21.

### Câu hỏi tự kiểm tra

- Trong `javac 27 --release 21`, con số 27 và 21 có ý nghĩa độc lập nào?
- Tại sao `--release` đáng tin hơn dùng riêng `--source`/`--target` để build ứng dụng chạy trên Java cũ?
- Vì sao `68.0` có thể chạy trên JDK 27 nhưng `68.65535` bị từ chối?
- Vì sao `--enable-preview` không thể dùng để bật **preview Java 24** ở **JDK 27**?
- Khi một tính năng preview trở thành chuẩn ở JDK sau, việc cần làm với **bytecode** đã build ở bản preview là gì?
- Tại sao class file version đúng vẫn chưa đủ chứng minh runtime API, module và dependencies tương thích?
- Khi build bằng Maven/Gradle, cần kiểm tra những JVM nào ngoài JDK dùng để compile?

## 13. Nguồn chính thức để xác minh theo phiên bản

- [Oracle JDK 24 — `javac` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): `--release`, `--source`, `--target`, `--enable-preview`, giới hạn API nền tảng.
- [Oracle JDK 27 — `javac` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): kiểm chứng quy tắc `--release` vẫn áp dụng trên JDK mới.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cách build và chạy preview bằng **đúng release**.
- [Java Virtual Machine Specification SE 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html): version 68, minor `0`/`65535` và điều kiện nạp preview.
- [Java Virtual Machine Specification SE 27 §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): JVM 27 nhận major 71, không nạp class `M.65535` từ các release cũ.
- [Java Virtual Machine Specification SE 27 §1.5](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html): preview của từng release không thể dùng lẫn nhau.
- [JDK 24 Class-File API — `ClassFileVersion`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html): mô tả rõ `majorVersion`/`minorVersion`, chỉ JVM cùng version có bật preview mới nạp được marker tương ứng.
- [JDK 24 Class-File API — `ClassFile.JAVA_24_VERSION`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): hằng số classfile major `68`.
- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485), [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492), [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): ví dụ đối chiếu API chuẩn và tính năng từ preview thành chuẩn.

**Ghi nhớ để nâng cấp bền vững:** quyết định **runtime tối thiểu** trước khi chọn `--release`; kiểm tra **API + class file + dependency** trong artifact; chỉ dùng preview của **chính release đang biên dịch/chạy**; và khi chuyển sang JDK mới, **biên dịch lại các class `M.65535` sau khi cập nhật source theo trạng thái tính năng mới**. `--release` là công cụ kiểm soát khả năng tương thích ở bước compile, còn ma trận runtime/tests mới kiểm chứng việc triển khai thực tế.
