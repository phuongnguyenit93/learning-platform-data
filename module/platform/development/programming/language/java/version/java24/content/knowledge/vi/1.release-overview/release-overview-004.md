# Phân loại tính năng chuẩn hóa, preview, incubator và experimental trong Java 24

## 1. Vì sao phải phân loại theo trạng thái?

Java 24 (phát hành ngày **18/03/2025**) giới thiệu những thay đổi đáng giá cho ứng dụng hiện đại: **Stream Gatherers**, **Class-File API**, giảm hiện tượng *pinning* của virtual threads, hỗ trợ tải và liên kết lớp AOT, cùng các thuật toán mật mã hậu lượng tử. Tuy nhiên, không phải tính năng xuất hiện trong một bản JDK đều có cùng cam kết ổn định.

Một đội ngũ có thể dùng `Stream.gather(...)` làm nền tảng cho xử lý dữ liệu lâu dài, nhưng cần cân nhắc kỹ trước khi đưa API `StructuredTaskScope` đang preview hoặc `jdk.incubator.vector` đang incubating vào thư viện công khai. Tương tự, thử nghiệm **Compact Object Headers** trên JDK 24 là một lựa chọn cấu hình JVM có rủi ro khác hẳn việc dùng API chuẩn.

**Mốc thời gian của bài:** trạng thái khi **JDK 24 ra mắt** được đối chiếu với các bản đã phát hành đến **JDK 27 (15/09/2026)**. Java 25 là bản LTS; Java 24 và Java 27 là các bản non-LTS. Khi triển khai sản phẩm, hãy chọn bản JDK đang được nhà cung cấp hỗ trợ và kiểm tra tính năng trên **đúng bản JDK chạy thực tế**. Những nhãn như “preview lần thứ tư” bên dưới là **thông tin lịch sử của JDK 24**, không phải trạng thái mặc định của tính năng ở mọi bản Java sau này.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tính năng đã hoàn thiện** với **preview**, **incubator** và **experimental**; hiểu thêm sự khác nhau giữa *API/language chuẩn Java SE* và *cải tiến triển khai của JDK/HotSpot*.
2. Xác định đúng trạng thái của các JEP thuộc Java 24 tại thời điểm phát hành và tại JDK 27.
3. Biết những tùy chọn biên dịch/chạy cần thiết, cùng giới hạn tương thích khi đổi phiên bản.
4. Chọn chiến lược dùng thử, kiểm thử, triển khai và nâng cấp cho từng nhóm.

## 2. Bốn nhãn chính và hai khái niệm thường bị nhầm

| Nhãn | Ý nghĩa | Cách sử dụng | Mức cam kết phù hợp |
| --- | --- | --- | --- |
| **Final / permanent** (đã hoàn thiện) | Thiết kế đã được chốt cho bản phát hành tương ứng; nếu là tính năng ngôn ngữ hoặc API Java SE thì sử dụng như thành phần chính thức của nền tảng. | Thông thường không cần `--enable-preview`; vẫn phải kiểm tra **phiên bản JDK tối thiểu** và API có được Java SE quy định hay chỉ do nhà cung cấp JDK cung cấp. | Phù hợp làm phụ thuộc lâu dài sau khi kiểm thử tính tương thích. |
| **Preview** | Thiết kế đã đủ hoàn chỉnh để thử nghiệm rộng rãi nhưng chưa vĩnh viễn; cú pháp, API hoặc hành vi có thể thay đổi giữa các phiên bản. | Biên dịch/chạy với `--enable-preview` trên đúng phiên bản hỗ trợ. | Thử nghiệm có kiểm soát, giới hạn phạm vi phụ thuộc, chủ động nâng cấp mã nguồn. |
| **Incubator** | API thử nghiệm được đóng gói để lấy phản hồi trước khi quyết định chuẩn hóa, chỉnh sửa hoặc loại bỏ. | Thường nằm trong module `jdk.incubator.*`; khai báo/module-enable bằng `--add-modules` hoặc `requires` phù hợp. | Dùng khi có lợi ích đo được và chấp nhận bảo trì theo từng bản JDK. |
| **Experimental** | Khả năng thử nghiệm ở mức JVM/GC/JIT hoặc triển khai đặc thù, chưa có cam kết hành vi/cấu hình ổn định. | Với HotSpot, có thể cần `-XX:+UnlockExperimentalVMOptions` và cờ `-XX` cụ thể; còn phụ thuộc bản phân phối. | Thử trong benchmark/staging, quan sát hiệu năng và có kế hoạch quay lui. |

Hai phân biệt bổ sung rất quan trọng:

- **“JEP đã được tích hợp” không đồng nghĩa “API Java SE đã được chuẩn hóa”.** Ví dụ, JEP 491 cải thiện triển khai virtual threads của HotSpot và có thể dùng ngay trong JDK 24; nó không thêm một API Java SE mới cần học. JEP 483 cũng là chức năng AOT của JDK, không phải một kiểu cú pháp Java mới.
- **“Deprecated”, “warning”, “disabled” và “removed” là trạng thái tương thích/chuyển đổi**, không phải các cấp độ incubator. Chúng mô tả thứ cần sửa hoặc ngừng dựa vào khi nâng cấp, chẳng hạn Security Manager hay phương thức truy cập bộ nhớ trong `sun.misc.Unsafe`.

```mermaid
flowchart TD
    A[Muốn sử dụng một tính năng Java 24] --> B{Nó thuộc nhóm nào?}
    B -->|Final| C[Kiểm tra yêu cầu phiên bản và tính tương thích]
    B -->|Preview| D[Bật preview; khóa phiên bản; kiểm thử khi nâng cấp]
    B -->|Incubator| E[Thêm module; cô lập phụ thuộc; chuẩn bị thay đổi API]
    B -->|Experimental| F[Kiểm tra JVM/vendor; benchmark; có đường quay lui]
    C --> G[Triển khai sau khi qua kiểm thử]
    D --> H[Theo dõi trạng thái JEP ở bản JDK đích]
    E --> H
    F --> H
```

## 3. Bản đồ đầy đủ các JEP của JDK 24

Các bảng dưới đây **phân loại theo trạng thái lúc JDK 24 phát hành**. Cột bên phải giúp tránh áp dụng nhầm hướng dẫn của năm 2025 cho môi trường JDK mới.

### 3.1. API và thuật toán đã hoàn thiện, dùng không cần preview

| JEP | Nội dung | Ý nghĩa ứng dụng và lưu ý hiện hành |
| --- | --- | --- |
| **[484](https://openjdk.org/jeps/484)** | **Class-File API** (`java.lang.classfile`) chính thức | Đọc, tạo, biến đổi tệp `.class` qua API được hỗ trợ. Phù hợp cho compiler, công cụ phân tích bytecode, instrumentation. API có từ JDK 24; không cần thư viện bytecode nội bộ của JDK. |
| **[485](https://openjdk.org/jeps/485)** | **Stream Gatherers** chính thức | Bổ sung `Stream.gather(...)`, `Gatherer`, `Gatherers` cho các phép biến đổi trung gian như chia cửa sổ, tích lũy tuần tự và xử lý đồng thời có giới hạn. Có từ JDK 24 và không cần bật preview. |
| **[496](https://openjdk.org/jeps/496)** | **ML-KEM** (mã hóa/đóng gói khóa hậu lượng tử) | JDK 24 bổ sung triển khai thuật toán phù hợp **NIST FIPS 203** qua hạ tầng mật mã Java; sử dụng API mật mã chính thức. Phải kiểm tra provider và giao thức tích hợp thực tế, không mặc định rằng mọi hệ thống đã dùng TLS hậu lượng tử. |
| **[497](https://openjdk.org/jeps/497)** | **ML-DSA** (chữ ký số hậu lượng tử) | JDK 24 bổ sung triển khai theo **NIST FIPS 204**. Cần xem yêu cầu tương thích khóa/chữ ký, provider, hệ thống PKI và giao thức trước khi thay thế thuật toán hiện có. |

**Phân biệt mức chuẩn:** Class-File API và Stream Gatherers là API của nền tảng Java SE 24. ML-KEM/ML-DSA là các **thuật toán mật mã được chuẩn hóa bởi NIST** và được triển khai trong JDK qua API mật mã Java; không suy ra rằng mọi bản phân phối Java đều cấu hình cùng một cryptographic provider hoặc mặc định bật thuật toán đó trong mọi giao thức.

### 3.2. Cải tiến JDK/HotSpot đã tích hợp, không phải preview API

| JEP | Nội dung | Cách hiểu đúng |
| --- | --- | --- |
| **[475](https://openjdk.org/jeps/475)** | **Late Barrier Expansion for G1** | Điều chỉnh cách HotSpot/JIT triển khai rào cản bộ nhớ của G1. Không có API mới để lập trình viên gọi; đánh giá tác động bằng benchmark GC/JIT. |
| **[483](https://openjdk.org/jeps/483)** | **Ahead-of-Time Class Loading & Linking** | Cải thiện startup bằng cache lớp đã tải/liên kết. Đây là cơ chế AOT của HotSpot, không phải “biên dịch toàn bộ Java sang native” hay bảo đảm mọi workload đều khởi động nhanh hơn. Tùy chọn AOT tiếp tục được cải tiến ở các JDK kế tiếp. |
| **[491](https://openjdk.org/jeps/491)** | **Synchronize Virtual Threads without Pinning** | Giảm đáng kể tình trạng virtual thread bị giữ trên carrier thread khi chặn trong vùng `synchronized`. Không phải lời cam kết loại bỏ *mọi* nguyên nhân pinning; vẫn cần quan sát thực tế (ví dụ native/foreign calls). |
| **[493](https://openjdk.org/jeps/493)** | **Linking Run-Time Images without JMODs** | Cải tiến quy trình xây dựng/link runtime image của JDK; chủ yếu liên quan tooling và phân phối runtime, không thêm API ứng dụng. |

Nhóm này thường có giá trị ngay cả khi mã nguồn không thay đổi. Tuy vậy, tính sẵn có và hiệu quả của tối ưu HotSpot vẫn chịu ảnh hưởng của bản phân phối, CPU, cấu hình JVM và workload.

### 3.3. Các tính năng **preview trong Java 24**

| JEP Java 24 | Loại preview | Trạng thái đã xác nhận ở **JDK 27** |
| --- | --- | --- |
| **[488](https://openjdk.org/jeps/488)** — Primitive Types in Patterns, `instanceof`, and `switch` (lần 2) | Ngôn ngữ | **Vẫn preview**, lần 5 theo [JEP 532](https://openjdk.org/jeps/532). Cú pháp và quy tắc kiểu cần kiểm tra trên phiên bản đang dùng. |
| **[492](https://openjdk.org/jeps/492)** — Flexible Constructor Bodies (lần 3) | Ngôn ngữ | **Đã final ở JDK 25** theo [JEP 513](https://openjdk.org/jeps/513). Không còn cần preview trên JDK 25+. |
| **[494](https://openjdk.org/jeps/494)** — Module Import Declarations (lần 2) | Ngôn ngữ | **Đã final ở JDK 25** theo [JEP 511](https://openjdk.org/jeps/511). Có thể dùng `import module ...;` trên JDK 25+. |
| **[495](https://openjdk.org/jeps/495)** — Simple Source Files and Instance Main Methods (lần 4) | Ngôn ngữ | **Đã final ở JDK 25**, đổi tên thành **Compact Source Files and Instance Main Methods**, theo [JEP 512](https://openjdk.org/jeps/512). Một số chi tiết API I/O đã thay đổi; xem hướng dẫn JDK đích. |
| **[478](https://openjdk.org/jeps/478)** — Key Derivation Function API | Thư viện mật mã | **Đã final ở JDK 25** theo [JEP 510](https://openjdk.org/jeps/510). Dùng API của bản đang chạy thay vì sao chép ví dụ preview cũ. |
| **[487](https://openjdk.org/jeps/487)** — Scoped Values (lần 4) | Thư viện đồng thời | **Đã final ở JDK 25** theo [JEP 506](https://openjdk.org/jeps/506). Hữu ích để truyền ngữ cảnh có phạm vi rõ ràng qua lời gọi và tác vụ con. |
| **[499](https://openjdk.org/jeps/499)** — Structured Concurrency (lần 4) | Thư viện đồng thời | **Vẫn preview**, lần 7 ở JDK 27 theo [JEP 533](https://openjdk.org/jeps/533); các vòng preview đã thay đổi API, không áp dụng máy móc ví dụ JDK 24 lên JDK 27. |

Như vậy, một bài viết Java 24 mô tả `ScopedValue`, `import module` hay `Flexible Constructor Bodies` là “đang preview” **chỉ đúng khi đặt trong bối cảnh JDK 24**. Trong dự án hiện sử dụng JDK 25 hoặc mới hơn, cần gọi đúng trạng thái **final** của các tính năng này.

### 3.4. Tính năng **incubator trong Java 24**

| JEP | Trạng thái Java 24 | Trạng thái JDK 27 | Hệ quả |
| --- | --- | --- | --- |
| **[489](https://openjdk.org/jeps/489)** — Vector API | **Ninth Incubator**, module `jdk.incubator.vector` | **Twelfth Incubator**, [JEP 537](https://openjdk.org/jeps/537) | Phù hợp thử tăng tốc SIMD cho đoạn tính toán nặng; tiếp tục phụ thuộc module incubator, đo lợi ích và kiểm tra mã khi đổi JDK. |

Tên module có thể ổn định qua nhiều bản nhưng nhãn **incubating** vẫn có ý nghĩa: nhóm phát triển chưa cam kết API trở thành một phần vĩnh viễn của Java SE. Không nên coi việc dùng `--add-modules` là tương đương `--enable-preview`.

### 3.5. Tính năng **experimental trong Java 24**

| JEP | Trạng thái Java 24 | Diễn biến đến JDK 27 |
| --- | --- | --- |
| **[404](https://openjdk.org/jeps/404)** — Generational Shenandoah | **Experimental** trong các bản dựng có Shenandoah tương ứng | **Đã được hoàn thiện ở JDK 25** qua [JEP 521](https://openjdk.org/jeps/521). Sự hiện diện của Shenandoah phụ thuộc bản phân phối JDK; không mặc định Oracle JDK và mọi OpenJDK build đều có cùng bộ GC. |
| **[450](https://openjdk.org/jeps/450)** — Compact Object Headers | **Experimental**, thử trên HotSpot bằng cờ experimental | **Tính năng chính thức, opt-in ở JDK 25** ([JEP 519](https://openjdk.org/jeps/519)); **bật mặc định ở JDK 27** ([JEP 534](https://openjdk.org/jeps/534)). Không dùng nguyên hướng dẫn bật cờ JDK 24 cho JDK 27. |

Đây là hai ví dụ rõ nhất cho thấy trạng thái **gắn với phiên bản**. Với Compact Object Headers, trên **JDK 24** muốn thử cần `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`; trên **JDK 25–26** tính năng là lựa chọn opt-in và không còn cần unlock experimental; trên **JDK 27** cấu hình mặc định đã thay đổi. Vì vậy, phải đo lại heap, throughput và latency khi đổi JDK ngay cả khi mã nguồn giữ nguyên.

### 3.6. Các JEP về tương thích, cảnh báo, vô hiệu hóa hoặc loại bỏ

| JEP | Thay đổi đưa vào JDK 24 | Điều cần làm ngày nay |
| --- | --- | --- |
| **[472](https://openjdk.org/jeps/472)** — Prepare to Restrict the Use of JNI | Cảnh báo khi dùng native access không được cấp quyền phù hợp; hướng tới *integrity by default*. | Kiểm kê JNI/FFM; cấp `--enable-native-access` chọn lọc; kiểm tra `--illegal-native-access=deny` trong CI/staging. **JDK 27 vẫn mặc định cảnh báo**, còn `deny` được định hướng trở thành mặc định trong tương lai. |
| **[479](https://openjdk.org/jeps/479)** — Remove the Windows 32-bit x86 Port | Loại bỏ cổng Windows x86 32-bit khỏi nguồn và quy trình build JDK. | Lựa chọn hệ điều hành/kiến trúc được bản JDK đích hỗ trợ; tránh thiết kế đường nâng cấp mới dựa trên port này. |
| **[486](https://openjdk.org/jeps/486)** — Permanently Disable the Security Manager | Không còn bật được cơ chế Security Manager; API bị định hướng loại bỏ. | Không tạo giải pháp bảo mật mới dựa vào `SecurityManager`; sử dụng quyền hệ điều hành, container, cách ly tiến trình và chính sách dịch vụ. |
| **[490](https://openjdk.org/jeps/490)** — ZGC: Remove the Non-Generational Mode | Loại bỏ chế độ ZGC không phân thế hệ, giữ Generational ZGC. | Loại bỏ cờ JVM/cấu hình chỉ dành cho non-generational ZGC; đo lại GC trên JVM mới. |
| **[498](https://openjdk.org/jeps/498)** — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe` | Cảnh báo lúc chạy khi dùng các phương thức truy cập bộ nhớ không được hỗ trợ. | Di chuyển sang **VarHandle** hoặc **Foreign Function & Memory API**, kiểm tra cả thư viện phụ thuộc. Cảnh báo vẫn là tín hiệu cần xử lý trong các bản JDK sau. |
| **[501](https://openjdk.org/jeps/501)** — Deprecate the 32-bit x86 Port for Removal | Đánh dấu port x86 32-bit còn lại để loại bỏ. | **JDK 25 đã loại bỏ port x86 32-bit** theo [JEP 503](https://openjdk.org/jeps/503). Không lập kế hoạch hỗ trợ JDK mới trên cổng đã bị loại bỏ. |

Các dòng trong bảng này không phải lời mời sử dụng API/cờ cũ: mục tiêu là nhận diện những phụ thuộc cần **thay thế** khi nâng cấp.

## 4. Bật tính năng đúng cách trên từng phiên bản

### 4.1. Final: sử dụng trực tiếp, nhưng phải khai báo JDK tối thiểu

Ví dụ **Stream Gatherers** chạy với JDK 24+ mà không cần preview:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class BatchOrders {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(101, 102, 103, 104, 105)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(batches); // [[101, 102], [103, 104], [105]]
    }
}
```

```bash
javac --release 24 BatchOrders.java
java BatchOrders
```

`--release 24` là lựa chọn khi biên dịch bằng JDK có khả năng biên dịch cho Java 24 (ví dụ JDK 24 hoặc mới hơn); nó chặn vô tình dùng API của bản Java cao hơn. **Không thể** kỳ vọng mã gọi `Gatherers` chạy trên JDK 21 chỉ vì `Stream` đã tồn tại từ Java 8.

Đối với Class-File API, thao tác đọc tệp `.class` cũng là API chính thức từ JDK 24:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;

public class InspectBytecode {
    public static void main(String[] args) throws Exception {
        var model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println(model.thisClass());
    }
}
```

Ví dụ cần đối số là đường dẫn tệp `.class` đã có; trong ứng dụng thực tế phải xử lý lỗi I/O và tệp bytecode không hợp lệ.

### 4.2. Preview: bật đúng cả lúc biên dịch lẫn lúc chạy

Ví dụ tính năng **Module Import Declarations**, vốn preview trên JDK 24 và đã final từ JDK 25:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> members = List.of("Mai", "Lan");
        System.out.println(members);
    }
}
```

Khi **thực sự chạy JDK 24**:

```bash
javac --enable-preview --release 24 ModuleImportDemo.java
java --enable-preview ModuleImportDemo
```

Trên **JDK 25+**, tính năng này đã final, vì vậy có thể biên dịch/chạy bình thường với phiên bản target tương ứng (ví dụ `javac --release 25 ...`). Không mang nguyên tệp `.class` có preview của JDK 24 sang chạy trên JDK 25/27 rồi kỳ vọng tương thích: **hãy biên dịch lại và kiểm tra API/cú pháp trên JDK đích**. Đối với những tính năng **vẫn preview ở JDK 27** như primitive patterns và Structured Concurrency, tiếp tục dùng `--enable-preview` **với phiên bản 27** và thử lại theo tài liệu JEP 27.

Trong Maven/Gradle hoặc IDE, cấu hình toolchain, `--release`/`sourceCompatibility` và cờ runtime/test phải nhất quán; bật preview ở compiler mà quên JVM chạy unit test là một lỗi cấu hình phổ biến. Chỉ bật preview cho module thực sự cần, tránh để cờ lan ra toàn hệ thống.

### 4.3. Incubator: thêm module riêng, không tự động trở thành preview

Ví dụ **Vector API** với JDK 24:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorDemo {
    public static void main(String[] args) {
        VectorSpecies<Integer> species = IntVector.SPECIES_128;
        int[] left = {1, 2, 3, 4};
        int[] right = {10, 20, 30, 40};
        int[] result = new int[4];

        IntVector.fromArray(species, left, 0)
                .add(IntVector.fromArray(species, right, 0))
                .intoArray(result, 0);

        System.out.println(Arrays.toString(result)); // [11, 22, 33, 44]
    }
}
```

```bash
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

Với dự án modular, cũng có thể cần `requires jdk.incubator.vector;` trong `module-info.java`. Cảnh báo sử dụng incubator là bình thường. Ví dụ chỉ minh họa API; trong thực tế phải xử lý phần đuôi mảng, kiểm tra CPU hỗ trợ và đo throughput so với cách tính vô hướng. **Đến JDK 27 API này vẫn là incubator**, do đó vẫn cần quản lý phụ thuộc và kiểm thử nâng cấp.

### 4.4. Experimental: đây là cờ JVM, không phải cú pháp Java

Ví dụ chỉ dành cho **HotSpot JDK 24** khi muốn benchmark Compact Object Headers:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

Với **JDK 27**, Compact Object Headers đã là mặc định, nên không áp dụng cờ unlock experimental ở trên như một thủ tục bắt buộc. Việc đổi GC hoặc tùy chọn tối ưu JVM cần đối chiếu danh sách cờ của **đúng runtime/vendor** và chỉ quyết định sau khi đo bộ nhớ, thông lượng, độ trễ, CPU và pause time. Đừng suy từ số liệu benchmark của một phiên bản sang phiên bản khác.

## 5. Phân loại theo quyết định kỹ thuật thực tế

| Nhu cầu | Tính năng liên quan | Quyết định thực tế |
| --- | --- | --- |
| Chia các bản ghi thành lô/cửa sổ để xử lý dữ liệu | Stream Gatherers **final từ JDK 24** | Dùng trực tiếp nếu baseline >= 24; kiểm thử trường hợp stream rỗng, batch cuối thiếu phần tử, thứ tự phần tử. |
| Phân tích/biến đổi bytecode trong công cụ build | Class-File API **final từ JDK 24** | Ưu tiên API được hỗ trợ và xác định phạm vi bytecode phiên bản có thể đọc/ghi. |
| Xây dựng request context trong dịch vụ nhiều virtual threads | Scoped Values **final từ JDK 25** | Dùng API final của JDK 25+; đánh giá phạm vi binding, khả năng truyền vào child tasks và tương tác với framework. |
| Chạy nhiều tác vụ con và hủy đồng bộ khi thất bại | Structured Concurrency **preview đến JDK 27** | Có thể đánh giá trong nhánh thử nghiệm với JDK bị khóa phiên bản; tránh xuất API preview ra hợp đồng ổn định của thư viện. |
| Tối ưu phép toán ma trận/mảng lớn | Vector API **incubator đến JDK 27** | Benchmark trên phần cứng thật; cô lập mô-đun để thuận tiện thay đổi hoặc thay thế. |
| Giảm footprint của ứng dụng nhiều object | Compact Object Headers | JDK 24 experimental, JDK 25–26 opt-in, JDK 27 mặc định; đo lại tại mỗi đợt nâng JDK. |
| Tăng khả năng mở rộng của ứng dụng virtual-thread dùng `synchronized` | JEP 491 **đã tích hợp ở JDK 24** | Nâng runtime, quan sát pinning và điểm chặn thực tế; không cần viết API mới. |
| Chuẩn bị tích hợp mật mã hậu lượng tử | ML-KEM/ML-DSA trong JDK 24+ | Xác minh provider, tương thích giao thức, quản trị khóa, hiệu năng và yêu cầu vận hành; không nhầm hỗ trợ thuật toán với bật toàn bộ TLS hậu lượng tử. |
| Rút ngắn startup qua AOT | JEP 483 và các cải tiến AOT về sau | Đánh giá chi phí tạo cache/huấn luyện và cách đóng gói triển khai trên **phiên bản JDK đích**. |
| Chuẩn bị nâng cấp ứng dụng dùng JNI/Unsafe/Security Manager | JEP 472, 486, 498 | Ưu tiên loại bỏ kỹ thuật lỗi thời; dùng công cụ nhận diện phụ thuộc, thử chế độ deny cho native access trong môi trường kiểm thử. |

### Một ví dụ lập kế hoạch nâng cấp

Giả sử dịch vụ xử lý giao dịch đang ở **JDK 21 LTS** và muốn dùng Java 24 vì Stream Gatherers, virtual threads, ML-KEM và AOT. Cách lập kế hoạch có thể là:

1. **Chọn baseline được hỗ trợ**: nếu triển khai mới trong năm 2026, cân nhắc **JDK 25 LTS** và chính sách hỗ trợ của vendor, thay vì đóng đinh ứng dụng lâu dài ở JDK 24 non-LTS.
2. **Tách các thay đổi ít rủi ro**: Stream Gatherers, Class-File API và cải tiến virtual-thread của JDK 24 đều có thể dùng không cần preview trên runtime đủ mới. Chọn đoạn code có lợi ích rõ ràng để chuyển trước.
3. **Đánh giá riêng tính năng chưa final**: không bắt dịch vụ chính phụ thuộc vào Structured Concurrency hay Vector API nếu kế hoạch nâng JDK không chấp nhận thay đổi API. Nếu buộc phải dùng, đưa việc biên dịch và chạy thử trên phiên bản JDK tiếp theo vào tiêu chí phát hành.
4. **Xác minh bảo mật và tương thích**: rà JNI/FFM, `sun.misc.Unsafe`, cấu hình Security Manager, GC flags, dependencies và provider mật mã. Cập nhật các thành phần vẫn gọi API không được hỗ trợ.
5. **Benchmark trước/sau**: đo startup, thời gian warmup, heap, GC pauses, CPU, throughput, p95/p99 latency và load-test khi concurrent; kiểm tra riêng ảnh hưởng của Compact Object Headers hoặc AOT thay vì quy tất cả thay đổi hiệu năng cho Java 24.

## 6. Những ngộ nhận cần tránh

**“Java 24 có tính năng này thì nó đã ổn định.”** Sai: JDK 24 đồng thời có tính năng final, preview, incubator và experimental. Trạng thái nằm ở **JEP và phiên bản**, không nằm ở tên module Java 24.

**“Preview nghĩa là mã sẽ chạy trên mọi phiên bản sau đó nếu thêm `--enable-preview`.”** Sai: preview có thể đổi chữ ký API, tên package, cú pháp và class-file version; thông thường phải **biên dịch lại** và đối chiếu JEP của phiên bản đích.

**“Incubator chỉ là preview API viết cách khác.”** Sai: incubator được cung cấp qua module riêng (chẳng hạn `jdk.incubator.vector`) và cần cấu hình module; preview là cơ chế khác, dùng `--enable-preview`.

**“Experimental là một phần bắt buộc của Java SE.”** Sai: đó thường là cơ chế triển khai JDK/HotSpot, phụ thuộc cờ JVM, kiến trúc và nhà cung cấp. Đặc biệt các lựa chọn GC không đồng nhất giữa mọi bản phân phối.

**“Tối ưu virtual threads trong Java 24 xóa bỏ hoàn toàn vấn đề pinning.”** Sai: JEP 491 xử lý phần lớn tình huống liên quan `synchronized`, không có nghĩa mọi thao tác native hoặc blocking đều tự động vô hại.

**“Hỗ trợ ML-KEM/ML-DSA tức là mọi kết nối TLS đã chống lượng tử.”** Sai: thuật toán ở lớp mật mã còn cần được tích hợp, thương lượng và triển khai bởi giao thức, provider và hệ thống ngang hàng. JDK 27 có thêm các bước tích hợp TLS hậu lượng tử, nhưng điều đó không thay đổi bản chất của JEP 496/497 trong JDK 24.

**“Cờ JVM của Java 24 dùng nguyên cho Java 27.”** Sai: ví dụ Compact Object Headers chuyển từ experimental sang final rồi thành mặc định; port x86 32-bit bị loại bỏ, và các cờ GC cũng có thể thay đổi.

## 7. Gợi ý kiểm tra trước khi đưa tính năng vào dự án

1. Xác nhận `java -version` và `javac -version`, bản phân phối JDK, hệ điều hành/kiến trúc, phiên bản thấp nhất được hỗ trợ và mức hỗ trợ của nhà cung cấp.
2. Mở **JEP của chính phiên bản đang chạy**: phân biệt *final Java SE API*, *JDK implementation*, *preview*, *incubator*, *experimental* và *migration warning*.
3. Đưa cờ `--enable-preview`, `--add-modules`, `-XX` hoặc `--enable-native-access` vào cấu hình build/test/deploy đúng môi trường, nếu tính năng thực sự cần.
4. Kiểm tra thư viện bên thứ ba, plugin bytecode, thư viện native, hình thức đóng gói ứng dụng và image runtime; dùng `jdeps --jdk-internals` để rà phụ thuộc vào API JDK nội bộ khi phù hợp.
5. Chạy unit/integration/load test và benchmark trên **JDK đích**, theo dõi chức năng, memory, CPU, latency và cảnh báo runtime. Với preview/incubator/experimental, cần có chủ sở hữu nâng cấp và phương án quay lui.

## 8. Tài liệu gốc để đối chiếu

- [Oracle — JDK 24 Release Notes (18/03/2025)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): phân loại từng tính năng trong bản phát hành Java 24.
- [Oracle — JDK 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): xác nhận Module Import Declarations, Compact Source Files và Flexible Constructor Bodies đã final.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): trạng thái Scoped Values, KDF, runtime và migration.
- [Oracle — JDK 27 Release Notes (15/09/2026)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): trạng thái primitive patterns, Structured Concurrency, Vector API và Compact Object Headers mới nhất tại mốc bài viết.
- [Oracle — Preview Features (Java 24)](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): nguyên tắc preview và cờ biên dịch/chạy.
- [Oracle — Java 24 Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html), [Class-File API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html), [Vector module](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html): API và ví dụ chính thức.
- [Oracle — Restricted Methods (JDK 27)](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): yêu cầu native access và chế độ `warn`/`deny` đang áp dụng.

**Ghi nhớ:** Phân loại đúng là xác định **trạng thái của tính năng tại một phiên bản cụ thể**, sau đó xem nó thuộc **cam kết Java SE** hay là một **cơ chế do JDK/HotSpot cung cấp**. Với Java 24, ưu tiên nắm vững các API đã hoàn thiện; với dự án hiện hành, sử dụng trạng thái và tài liệu của bản JDK đang được vận hành.
