# Chọn --release phù hợp với ngôn ngữ và API đích

> **Chương:** Môi trường thực hành — **JAVA_VERSION_JAVA23**. Bài học hướng dẫn dùng tùy chọn **`javac --release`** để chọn chính xác mức **ngôn ngữ, bytecode và Java platform API** mà chương trình được phép sử dụng. Trọng tâm là học Java 23 trên một JDK phù hợp, đồng thời xây dựng mã có khả năng biên dịch và chạy trên các JDK hiện hành mà không vô tình gọi API mới hơn môi trường triển khai.

**Cập nhật đến tháng 11/2026:** `--release` vẫn là cách **được Oracle khuyến nghị** để biên dịch cho những bản Java trước phiên bản compiler đang chạy; tài liệu `javac` của JDK 23 và JDK 27 tiếp tục mô tả rõ điều này. `--release 23` bảo vệ trước việc vô tình dùng API sau Java 23. Ngược lại, **JDK 23 không phải JDK mới nhất và không phải bản LTS hiện hành**: Oracle hiện có JDK 27, trong khi JDK 25 là bản LTS mới nhất. Khi chọn môi trường production cần chú ý chính sách hỗ trợ của vendor; chỉ target `23` khi yêu cầu tương thích thực sự cần Java 23. Nếu mức tối thiểu là JDK 21, nên biên dịch `--release 21`; nếu ứng dụng chỉ chạy trên JDK 25 hoặc 27, có thể đặt mức target tương ứng.

## 1. Mục tiêu bài học

Sau bài này bạn có thể:

1. Giải thích `--release N` kiểm soát **ba lớp**: quy tắc cú pháp, phiên bản class file và **API nền tảng** của Java N.
2. Chọn `N` theo **JDK chạy tối thiểu** mà ứng dụng bắt buộc hỗ trợ, chứ không chỉ dựa vào JDK đang cài trên máy.
3. Phân biệt `--release 23` với `--source 23 --target 23`, hiểu rủi ro **`NoSuchMethodError`** dù class file có major version hợp lệ.
4. Biết `javac` của JDK quá cũ **không thể target release trong tương lai**.
5. Dùng `javac --help` để kiểm tra dải release được hỗ trợ, thay vì giả định mọi JDK mới có thể nhắm mọi JDK cũ.
6. Biên dịch và chạy một chương trình Java 23 dùng **những API đã ổn định**; kiểm tra bằng `javap -verbose`.
7. Chủ động viết **negative test** chứng minh API `Process.waitFor(Duration)` mới ở JDK 24 không hợp lệ khi target Java 23.
8. Biết giới hạn của `--release` đối với dependencies, reflection, native libraries, annotation processors và các hành vi runtime.
9. Phân biệt tính năng **chuẩn** Java 23, Javadoc Markdown từ **JEP 467**, với tính năng **preview** cần toolchain/flag riêng.
10. Thiết lập `maven.compiler.release` hoặc `options.release` trong Gradle và kiểm tra CI bằng nhiều JDK.
11. Xử lý các thông báo `invalid target release`, `release version not supported`, `UnsupportedClassVersionError` và lỗi API không tồn tại.
12. Thiết kế ma trận tương thích theo vòng đời support thực tế để tránh giữ Java runtime cũ chỉ vì một bài thực hành.

**Điều kiện:** Có quyền sử dụng `javac`, `java`, `javap` từ một JDK. Để minh họa `--release 23`, dùng **JDK 23 hoặc JDK mới hơn có hỗ trợ target 23**; JDK 25/27 thường là lựa chọn phù hợp cho quá trình học và kiểm thử hiện nay. Không cần thư viện ngoài, Gradle hoặc Maven để chạy ví dụ cơ bản.

## 2. Phân biệt bốn phiên bản thường bị nhầm

Khi phát triển Java, cùng một máy có thể liên quan đến **bốn** phiên bản khác nhau:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Compiler JDK** | `javac 27` | Công cụ thực sự biên dịch source; quyết định tập `--release` mà compiler nhận |
| **Source/language level** | `23` | Quy tắc cú pháp Java được chấp nhận |
| **Platform API level** | `23` | Các lớp/phương thức/constructor Java SE và JDK API **được công bố ở bản 23** mà source được phép gọi |
| **Runtime JDK** | `java 23`, `java 25` hoặc `java 27` | JVM thực sự chạy bytecode và cung cấp thư viện ở thời điểm triển khai |

**Điều cần tránh:** Trên máy cài JDK 27, viết `javac MyApp.java` rồi cho rằng ứng dụng chắc chắn chạy được trên Java 23. Mặc định compiler thường nhắm **phiên bản hiện tại** khi không có `--release`.

~~~mermaid
flowchart TD
    A["JDK dùng để biên dịch<br/>ví dụ javac 27"] --> B["javac --release 23"]
    B --> C["Cú pháp Java <= 23"]
    B --> D["API nền tảng tồn tại trong Java 23"]
    B --> E["Class file target Java 23<br/>major version 67"]
    C --> F["Artifact"]
    D --> F
    E --> F
    F --> G["Test trên JDK tối thiểu 23"]
    G --> H["Test tiếp trên JDK triển khai hiện hành"]
~~~

Sơ đồ là mô hình lựa chọn **mức tương thích biên dịch**; nó không có nghĩa một binary dùng Java 23 API sẽ **tự động** hoạt động trong mọi JDK mới hơn mà không kiểm thử, đặc biệt khi có APIs bị loại, modules, native libraries hoặc dependencies.

### Khi nào chọn release 23?

- Bạn cần **hỗ trợ chạy trên runtime JDK 23** và muốn ngăn source vô tình sử dụng API Java 24+.
- Bạn đang xây tài liệu/thư viện mô tả API **Java 23 đã chuẩn hóa**, không muốn ví dụ phụ thuộc JDK mới hơn.
- Bạn muốn **so sánh bài học Java 23 và Java 24** bằng các ca compile âm/dương có thể tái lập.

Nếu ứng dụng bắt buộc chạy trên **JDK 21**, chọn `--release 21` thay vì `23`. Nếu ứng dụng triển khai mới trên JDK 25 LTS, không cần đặt `--release 23` chỉ vì dự án đã từng học Java 23.

## 3. Hợp đồng của javac --release

Cú pháp:

~~~shell
javac --release 23 Example.java
~~~

Theo Oracle `javac` manual, `--release N` thực hiện **ba việc cùng lúc**:

1. Biên dịch theo **Java language rules** của bản N, không cho sử dụng cấu trúc cú pháp chỉ xuất hiện sau bản N.
2. Tạo `.class` nhắm **class-file version** của Java N.
3. Kiểm tra source dựa trên **API Java SE và JDK đã được xuất/công bố cho bản N**, không tự sử dụng API mới của compiler JDK.

Đây là khác biệt chính so với cách chỉ đặt `-source` và `-target`.

### Kiểm tra phiên bản hỗ trợ

~~~shell
java --version
javac --version
javac --help
~~~

Phần trợ giúp của `javac` mô tả `--release` và **những version target thực sự được compiler hỗ trợ**. Một compiler JDK 23 **không thể** dùng `--release 24` hoặc `--release 27`. Compiler mới thường hỗ trợ một số bản trước đó, **không phải vô hạn mọi phiên bản trong lịch sử**: đừng hard-code giả định `--release 8` luôn còn được hỗ trợ trong mọi JDK tương lai.

**Không kết hợp `--release` với `--source` hoặc `--target` trong cùng lời gọi**: tài liệu `javac` quy định hai cách cấu hình đó không được dùng cùng nhau.

### API nền tảng không đồng nghĩa mọi dependency

`--release 23` kiểm soát **API nền tảng Java**, không tự xác minh toàn bộ các thư viện bên thứ ba bạn có trong `-classpath` hoặc `--module-path`. Một JAR từ thư viện có thể:

- Được biên dịch với class-file target quá mới.
- Dùng Java 24+ API ở trong implementation.
- Dựa vào native libraries hoặc reflection không tồn tại trên runtime đích.
- Phụ thuộc optional JDK modules không có trong image `jlink` của production.

Vì vậy, `--release` là **điều kiện cần**, không phải kiểm thử tương thích runtime đầy đủ.

## 4. --release khác --source và --target như thế nào?

| Option | Kiểm tra cú pháp | Chọn class-file target | Giới hạn API JDK đúng release |
|---|---|---|---|
| **`--release 23`** | **Có** | **Có** | **Có** |
| `--source 23` | Có | Không tự bảo đảm target mong muốn khi dùng độc lập | **Không** |
| `--target 23` | Không tự giới hạn source như mong muốn khi dùng độc lập | Có | **Không** |
| `--source 23 --target 23` | Có | Có | **Không** |
| Không có cờ | Theo compiler JDK hiện hành | Theo compiler JDK hiện hành | Dùng API của compiler JDK hiện hành |

Trước khi có `--release`, người dùng phải kết hợp `-source`, `-target` và **bootclasspath/system modules** đúng bản JDK đích. Cấu hình sai rất dễ tạo class có bytecode cũ nhưng gọi method mới. Với Java 23/25/27 hiện nay, lựa chọn trực tiếp và đáng tin cậy hơn là **`--release N`**.

### Ví dụ: lỗi bị che giấu bởi source/target

Một compiler **JDK 24 trở lên** biết API `Process.waitFor(Duration)`, vốn mới được thêm vào **Java 24**. Nếu bạn biên dịch:

~~~shell
# Chạy bằng javac từ JDK 24+:
javac --source 23 --target 23 ProcessApiTrap.java
~~~

compiler có thể chấp nhận phương thức mới này vì nó đang **liên kết với API của JDK 24+**, nhưng file `.class` vẫn nhắm major **67** (Java 23). Khi chạy thực sự trên JDK 23 và gọi method, mã có thể lỗi **`NoSuchMethodError`**.

Trong khi đó:

~~~shell
# Cũng chạy bằng javac từ JDK 24+:
javac --release 23 ProcessApiTrap.java
~~~

phải **từ chối ngay ở compile time**, vì JDK 23 chưa có overload `Process.waitFor(Duration)`. Phần thực hành ở mục 7 trình bày source cụ thể.

**Nguyên tắc:** Nếu triển khai trên JDK 23, hãy dùng `--release 23`; **không** chỉ thay `--release` bằng `--source 23 --target 23` vì thấy class file vẫn có major đúng.

## 5. Bảng quyết định theo runtime tối thiểu

| Hỗ trợ runtime tối thiểu | Compiler nên dùng | `--release` | Gợi ý |
|---|---|---|---|
| Java 17 | JDK hiện hành hỗ trợ target 17 | `17` | Không dùng API/feature thêm sau Java 17 |
| Java 21 | JDK 21/25/27 có hỗ trợ target 21 | `21` | Sử dụng các API ổn định đã có ở 21, ví dụ virtual threads |
| **Java 23** | **JDK 23+ có hỗ trợ target 23** | **`23`** | Khóa API/cú pháp ở Java 23; tránh preview trong sản phẩm |
| Java 24 | JDK 24+ có hỗ trợ target 24 | `24` | Dùng Stream Gatherers chuẩn và `Process.waitFor(Duration)` |
| Java 25 | JDK 25+ có hỗ trợ target 25 | `25` | Phù hợp những ứng dụng chỉ chạy trên bản LTS Java 25 |
| Java 27 | JDK 27 | `27` | Dùng API mới nhất khi sản phẩm chấp nhận vòng đời hỗ trợ của bản này |

Các ví dụ compiler JDK là **gợi ý**, không là danh sách mọi toolchain. Kiểm tra phiên bản `javac` và `javac --help` trước khi chọn.

### Quy tắc ưu tiên thực tế

1. Xác định **runtime thấp nhất sẽ thực sự được hỗ trợ**.
2. Xác nhận dependency, framework và build plugins chạy được trên runtime đó.
3. Chọn `--release` bằng **runtime thấp nhất**, không bằng ngày xuất hiện tài liệu.
4. Chỉ nâng `--release` khi công ty **chủ động ngừng hỗ trợ runtime cũ** và đã cập nhật kiểm thử/triển khai.
5. Nếu chỉ cần chạy trên JDK 25 LTS mà không cần 23, đừng giữ API floor 23 vô thời hạn.

**JDK 23 chỉ là một mốc học tập quan trọng**, nhất là Javadoc Markdown; không có lý do bảo mật hoặc vận hành để triển khai một JDK ngừng nhận update thông thường chỉ để giữ số 23.

## 6. Thực hành A: chương trình dùng API ổn định có trước Java 23

Tạo **`ReleaseFloorDemo.java`**:

~~~java
import java.util.List;

/// Minh họa chọn mức API Java khi biên dịch.
///
/// Nội dung dùng **Markdown Javadoc**: công cụ javadoc JDK 23+
/// hỗ trợ chuỗi bình luận bắt đầu bằng ba dấu gạch chéo.
public class ReleaseFloorDemo {

    record Job(String name, int priority) { }

    public static void main(String[] args) {
        List<Job> jobs = List.of(
                new Job("build", 2),
                new Job("test", 3),
                new Job("deploy", 1)
        );

        // List.getFirst() có từ Java 21.
        Job first = jobs.getFirst();

        // Switch expression đã chuẩn trước Java 23.
        String priorityLabel = switch (first.priority()) {
            case 1 -> "low";
            case 2 -> "medium";
            default -> "high";
        };

        System.out.println("first=" + first.name());
        System.out.println("priority=" + priorityLabel);
        System.out.println("count=" + jobs.size());
    }
}
~~~

**Những yếu tố nào được sử dụng?**

- `record` đã chuẩn hóa từ Java 16.
- `switch expression` đã chuẩn hóa từ Java 14.
- `List.getFirst()` (qua Sequenced Collections) xuất hiện từ Java 21.
- **`///` Markdown documentation comments** được `javadoc` hỗ trợ từ **Java 23 (JEP 467)**. Đây là thay đổi **công cụ tài liệu**, không phải một phương thức Java API được gọi khi chạy.

### Biên dịch và chạy với release 23

~~~shell
java --version
javac --version
javac --release 23 -encoding UTF-8 ReleaseFloorDemo.java
java ReleaseFloorDemo
~~~

Kết quả mong đợi:

~~~text
first=build
priority=medium
count=3
~~~

**Vì sao không cần bật preview?** Mọi API/cú pháp sử dụng trong `ReleaseFloorDemo` đều đã ổn định ở thời điểm Java 23. Phần comment `///` được xử lý bởi công cụ Javadoc hiện hành.

### Hạ mục tiêu xuống 21

Trên compiler có hỗ trợ Java 21:

~~~shell
javac --release 21 -encoding UTF-8 ReleaseFloorDemo.java
java ReleaseFloorDemo
~~~

**Mã chương trình này vẫn hợp lệ ở Java 21**, vì `List.getFirst` đã có từ Java 21. Điều đó minh họa rằng **tên chương “Java 23” không bắt buộc chương trình phải nhắm release 23** nếu tính năng cốt lõi đã có từ trước.

Lưu ý riêng: `///` là **comment** đối với `javac`; việc Javadoc Markdown được render như tài liệu Markdown là chức năng của **javadoc tool JDK 23+**, **không có nghĩa `--release 21` biến doclet mới thành doclet Java 21**. Nếu sản phẩm cần tạo Javadoc giống một bản JDK cụ thể, hãy kiểm thử với **chính javadoc tool** được dùng để xuất bản.

### Hạ xuống 17 để thấy giới hạn API

~~~shell
# Negative compile test:
javac --release 17 ReleaseFloorDemo.java
~~~

Source sử dụng `List.getFirst()` — API mới ở Java 21 — nên `--release 17` phải báo lỗi dạng **không tìm thấy phương thức `getFirst()`**. Đây là hành vi kiểm soát API mong muốn, không phải lỗi compiler.

Để dự án hỗ trợ Java 17 thật, phải sửa logic, ví dụ dùng `jobs.get(0)` **sau khi đã kiểm tra danh sách không rỗng**. `getFirst` cũng ném ngoại lệ trên danh sách rỗng, nên thay thế phải tôn trọng hợp đồng lỗi của ứng dụng.

## 7. Thực hành B: bắt lỗi API Java 24 khi target Java 23

Bây giờ tạo **`ProcessApiTrap.java`**:

~~~java
import java.time.Duration;

public class ProcessApiTrap {

    // Chỉ dùng kiểm tra compile; chưa cần tạo process thật.
    static boolean waitUpToOneSecond(Process process)
            throws InterruptedException {
        return process.waitFor(Duration.ofSeconds(1));
    }
}
~~~

Phương thức `Process.waitFor(Duration)` được bổ sung **ở Java 24** (JDK-8336479). `Duration` thì đã có từ lâu: **sự tồn tại của kiểu tham số không có nghĩa overload đã tồn tại ở Java 23**.

### Test bằng javac JDK 24 hoặc mới hơn

~~~shell
# Compile âm: API không tồn tại ở target 23.
javac --release 23 ProcessApiTrap.java
~~~

Kỳ vọng: compiler **không tìm thấy overload** của `Process.waitFor` nhận `Duration`. Một thông báo có thể là:

~~~text
error: no suitable method found for waitFor(Duration)
~~~

Câu chữ có thể khác giữa các bản compiler. Test nên kiểm tra **exit code khác 0** và lỗi tại việc gọi method, không bắt buộc match nguyên văn output.

### Test target 24

~~~shell
javac --release 24 ProcessApiTrap.java
~~~

Kỳ vọng: **biên dịch thành công** trên compiler hỗ trợ release 24. Không cần preview vì `Process.waitFor(Duration)` là API chuẩn.

### Test source/target: cái bẫy

~~~shell
# Dùng javac JDK 24+:
javac --source 23 --target 23 ProcessApiTrap.java
~~~

Kỳ vọng: đoạn mã này có thể **biên dịch thành công**, dù overload không có ở JDK 23, vì `--source`/`--target` không khóa library API của compiler đang chạy.

Nếu chạy một phương thức như `waitUpToOneSecond` trên JDK 23, khi chạm lời gọi đó JVM có thể ném **`NoSuchMethodError`**. Lỗi được trì hoãn từ lúc compile sang lúc chạy — chính là lý do nên dùng `--release`.

**Không chạy demo này trên JDK 23 rồi kết luận rằng JDK 23 bị lỗi:** Source là **negative example** dùng một API tương lai. Nếu muốn sản phẩm thật hỗ trợ 23, sửa sang overload đã có từ trước:

~~~java
import java.util.concurrent.TimeUnit;

// Trong một method đang có Process process:
boolean exited = process.waitFor(1, TimeUnit.SECONDS);
~~~

`waitFor(long, TimeUnit)` là API chuẩn còn được hỗ trợ ở JDK 23–27. Không gọi nó là legacy đã bị xóa.

## 8. Kiểm tra class file version bằng javap

`--release` còn tác động lên class file được tạo. Bảng major version thường dùng:

| Java target | Class-file major version |
|---|---:|
| Java 17 | **61** |
| Java 21 | **65** |
| **Java 23** | **67** |
| Java 24 | **68** |
| Java 25 | **69** |
| Java 27 | **71** |

Trên một JDK có `javap`:

~~~shell
javac --release 23 ReleaseFloorDemo.java
javap -verbose ReleaseFloorDemo
~~~

Trong output tìm:

~~~text
major version: 67
~~~

Tương tự, biên dịch `--release 21` sẽ tạo class file major **65** nếu source/API hợp lệ.

### Class version nói được gì và không nói được gì?

- **Có:** Mức bytecode tối thiểu mà JVM cần hiểu để load class.
- **Không:** Chứng minh mọi Java API được gọi thực sự tồn tại trên runtime đích, **nếu** bạn dùng `--source/--target` thay vì `--release`.
- **Không:** Xác nhận dependencies có class version phù hợp.
- **Không:** Chứng minh cấu hình module, certificate providers, native library, serialization hoặc OS tương thích.

Với class target `23` không dùng preview, chạy trên JVM Java **23 trở lên** là hướng tương thích dự kiến, nhưng vẫn cần thử trên **runtime thấp nhất** và trên bản runtime sản phẩm thực sự sử dụng.

### Lỗi class file quá mới

Nếu biên dịch bằng compiler JDK 27 **không có `--release`** rồi chạy class đó trên Java 23, có thể gặp:

~~~text
java.lang.UnsupportedClassVersionError:
  ... has been compiled by a more recent version of the Java Runtime
~~~

Đó là **bytecode incompatibility**. Nó **khác** `NoSuchMethodError` (class load được nhưng method được gọi không có ở runtime).

## 9. Quy tắc đặc biệt đối với preview của Java 23

Java 23 giới thiệu/thử nghiệm một số feature chưa final. **Preview không phải một “mức --release” độc lập**.

Trên đúng **JDK 23**, nếu source thật sự dùng một **preview language/VM feature được cung cấp trong release 23**, phải biên dịch và chạy:

~~~shell
# Chỉ cho source sử dụng preview của chính JDK 23:
javac --enable-preview --release 23 PreviewExample.java
java --enable-preview PreviewExample
~~~

`PreviewExample.java` ở đây là **placeholder**, không phải file được tạo trong bài này. Chỉ sử dụng lệnh này cho feature preview có **JEP của JDK 23** mà dự án đang cố ý thử nghiệm, không dùng cho `ReleaseFloorDemo` hoặc API đã chuẩn.

### Không thể “mở lại preview 23” trên JDK 27

Một lệnh như sau **không phải đường nâng cấp được hỗ trợ**:

~~~shell
# Lệnh sai mục đích trên JDK 27:
javac --enable-preview --release 23 PreviewExample.java
~~~

Flag `--enable-preview` của javac **chỉ áp dụng cho preview của chính compiler release đang dùng**. Muốn thử preview **Java 23**, dùng đúng toolchain **JDK 23** trong môi trường được cô lập, có kiểm soát; muốn nâng sản phẩm lên 25/27, phải đọc JEP mới và **migrate sang API/cú pháp hiện hành**, không giữ các preview binaries cũ.

### Bytecode preview gắn chặt với phiên bản

Class dùng preview Java 23 có thể được đánh dấu:

~~~text
major version: 67
minor version: 65535
~~~

Theo JVM Specification, class file preview của Java 23 **không thể load trên JDK khác**, kể cả khi JDK khác được bật `--enable-preview`. Điều này khác class file Java 23 **thông thường** có minor version `0`, vốn được thiết kế để chạy trên các runtime mới hơn theo quy tắc tương thích chung.

**Lựa chọn lâu dài:** Không phát hành một library cho nhiều JVM bằng preview class files của JDK 23. Đến 2026, ưu tiên dùng **phiên bản final còn hỗ trợ** của tính năng — ví dụ Stream Gatherers đã final trong **JDK 24 (JEP 485)**, thay vì giữ `JEP 473` preview của JDK 23.

## 10. Ví dụ riêng về Javadoc Markdown của Java 23

**JEP 467 — Markdown Documentation Comments** đã được chuẩn hóa trong **JDK 23**. Một class có thể có:

~~~java
/// **Bộ lọc** dùng để chuẩn hóa tên.
///
/// - Nhận chuỗi đầu vào.
/// - Trả về chuỗi không có khoảng trắng ở đầu/cuối.
///
/// @param name tên cần chuẩn hóa
public record NormalizedName(String name) {

    public NormalizedName {
        name = name.strip();
    }
}
~~~

Tạo file `NormalizedName.java` và thử tạo tài liệu bằng công cụ **Javadoc JDK 23+**:

~~~shell
javadoc -d docs NormalizedName.java
~~~

`///` là **Javadoc comment syntax** được doclet mới hiểu theo CommonMark, không cần `--enable-preview`. Ví dụ này **không sử dụng API Java 24+**.

### Vì sao --release không thay thế việc chọn tool cho Javadoc?

- `javac --release 23` kiểm soát **language classfile/API** của source được biên dịch.
- `javadoc` là **công cụ sinh tài liệu**: khả năng render `///` phụ thuộc phiên bản doclet.
- `--release` không tự cài đặt JDK 23, và không làm mọi build tool dùng đúng `javadoc` bạn dự kiến.
- Khi publish tài liệu từ một dự án multi-JDK, kiểm tra **JDK toolchain cho Javadoc task** riêng.

Đây là một cách phân biệt **công cụ của JDK 23 đã ổn định** với **API runtime của Java 23** mà người học dễ bỏ qua.

## 11. Đọc version của java và javac đúng cách

Có thể cài nhiều JDK trên cùng máy. Một lỗi rất phổ biến là `java --version` in một bản, còn `javac --version` in bản khác.

~~~shell
java --version
javac --version
javac --help
~~~

Trên Bash/Linux/macOS:

~~~bash
command -v java
command -v javac
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
~~~

Trên Windows PowerShell:

~~~powershell
Get-Command java
Get-Command javac
Write-Output "JAVA_HOME=$env:JAVA_HOME"
~~~

**Không suy ra đường dẫn `JAVA_HOME` luôn quyết định cả `java` và `javac`**: thứ tự `PATH`, IDE, build daemon, wrapper và containers có thể chọn toolchain khác.

### Nguyên tắc xác minh

| Câu hỏi | Cách kiểm |
|---|---|
| Compiler là bản nào? | `javac --version` |
| Runtime là bản nào? | `java --version` |
| Compiler hỗ trợ target N? | `javac --help` |
| Class file có major nào? | `javap -verbose MyClass` |
| Build tool dùng compiler nào? | Build tool toolchain report / build logs |
| Container production chạy JDK nào? | Chạy `java --version` **trong đúng image/container** |
| Test JDK thấp nhất có chạy không? | Thực thi artifact/integration suite trên chính runtime đó |

**Đừng dựa vào tên folder hoặc tag Docker image chung chung** nếu yêu cầu tái lập nghiêm ngặt: ghi rõ vendor, full version, architecture và image digest khi cần.

## 12. Maven: cấu hình mức API được hỗ trợ

Khi dùng Maven Compiler Plugin, dự án thường khai báo target qua **`maven.compiler.release`**.

Ví dụ một phần file `pom.xml`:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>release-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
~~~

**Đây là mẫu cấu hình**, không phải một Maven project đầy đủ đã qua kiểm thử. Tùy phiên bản plugin và Maven đang dùng, bạn có thể cần thêm cấu hình dependency/plugin versions và JDK toolchain.

### Vì sao không chỉ đặt source/target?

~~~xml
<!-- Không ưu tiên cho dự án cần khóa API Java 23: -->
<maven.compiler.source>23</maven.compiler.source>
<maven.compiler.target>23</maven.compiler.target>
~~~

Hai property này tương ứng `--source/--target`, **không khóa Java platform API** giống `maven.compiler.release`. Với compiler JDK 27, dự án có thể vô tình biên dịch mã gọi Java 24+ API dưới class version 23.

### Hai yếu tố phải xác minh

1. Maven/Compiler Plugin đang thực sự dùng `javac` từ JDK nào? `JAVA_HOME`, toolchains.xml, Maven daemon/IDE có thể ảnh hưởng.
2. Test runner chạy bằng **JDK nào**? Test pass trên JDK 27 chưa chứng minh artifact dùng được trên JDK 23.

**Không tự coi Maven compiler release là một runtime switch**: Nó không hạ JVM đang chạy Maven hay tự tải mọi runtime để test.

## 13. Gradle: toolchain và options.release là hai khái niệm

Ví dụ `build.gradle.kts` của một dự án Java:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.encoding = "UTF-8"
}
~~~

Ví dụ minh họa **compiler toolchain JDK 27**, nhưng **source/API/class target Java 23**. Chúng không mâu thuẫn: compiler mới có thể dùng `--release` để tạo artifact cho runtime cũ nếu bản compiler hỗ trợ target đó.

**Không nhầm:**

- `java.toolchain.languageVersion`: chọn **JDK dùng để biên dịch và các công cụ theo build configuration**.
- `options.release`: chọn **source/API/bytecode level** của `JavaCompile` task.
- JVM chạy Gradle daemon, JVM chạy tests và JVM chạy production là những cấu hình **khác nhau**, cần xác minh riêng.

Nếu chỉ hỗ trợ JDK 25 LTS, hãy đặt `options.release.set(25)`; nếu bắt buộc hỗ trợ Java 21, đặt `21`. Không giữ `23` chỉ vì copy ví dụ.

### Đừng chỉ nhìn build xanh

Một Gradle build pass với toolchain 27 và release 23 **không chứng minh** các dependencies bên thứ ba đã hỗ trợ Java 23. Hãy chạy `test`/integration suite trên runtime tối thiểu, hoặc cấu hình test matrix với các JDK tương ứng.

## 14. Kiểm thử trên runtime tối thiểu và runtime mới

Một build tốt có thể phân biệt:

- **Compile floor**: mã không được dùng API mới hơn target.
- **Runtime floor**: artifact và dependencies thực sự chạy trên JVM tối thiểu.
- **Runtime current**: cùng artifact hoạt động trên JVM đang dùng để triển khai/vận hành.
- **Preview policy**: artifact production không chứa class files phụ thuộc preview cũ.

~~~mermaid
flowchart TD
    A["Quy định minimum supported Java"] --> B["Chọn javac hiện hành"]
    B --> C["javac --release N"]
    C --> D{"Compile thành công?"}
    D -->|"Không"| E["Sửa cú pháp/API mới hơn N<br/>hoặc nâng minimum runtime có chủ đích"]
    D -->|"Có"| F["Kiểm classfile major / dependencies"]
    F --> G["Chạy test trên runtime thấp nhất"]
    G --> H{"Đạt functional/integration tests?"}
    H -->|"Không"| I["Sửa dependency, module, native<br/>hoặc runtime assumptions"]
    H -->|"Có"| J["Chạy tiếp trên JDK triển khai hiện hành"]
    J --> K["Cập nhật kết quả CI và phát hành"]
~~~

### Ma trận ví dụ

| Build/Runtime | Dự kiến | Ý nghĩa |
|---|---|---|
| JDK 27 compiler, `--release 23`, source ổn định | Compile thành công | Đã khóa ngôn ngữ/API nền tảng đến 23 |
| JDK 23 runtime, artifact ổn định target 23 | Chạy được nếu phụ thuộc và cấu hình tương thích | Xác minh runtime floor |
| JDK 27 runtime, artifact target 23 | Thường chạy được; vẫn phải test | Kiểm soát regression khi nâng VM |
| JDK 27 compiler, `--release 21`, mã dùng `List.getFirst` | Compile thành công | API có từ Java 21 |
| JDK 27 compiler, `--release 17`, mã dùng `List.getFirst` | Compile thất bại | API không có ở 17 |
| JDK 27 compiler, `--release 23`, mã gọi `Process.waitFor(Duration)` | Compile thất bại | API chỉ có từ 24 |
| JDK 27 compiler, `--release 24`, mã gọi `Process.waitFor(Duration)` | Compile thành công | API nền tảng đã có ở 24 |
| JDK 23 compiler, `--release 24` | Compile thất bại | Compiler không biết release tương lai |

**Lưu ý nguồn hỗ trợ:** JDK 23 là release trong quá khứ; nếu không có runtime JDK 23 được nhà cung cấp hỗ trợ, hãy dùng test môi trường phù hợp hoặc cân nhắc **nâng minimum runtime**. Không tự cài một JDK không được vá lỗ hổng vào sản phẩm chỉ để tick ô trong bảng.

## 15. Kiểm thử command line trên Bash và PowerShell

### 15.1. Bash (Linux/macOS)

Đặt các tệp Java ví dụ trong một thư mục thực hành:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

java --version
javac --version

# Test dương.
javac --release 23 -encoding UTF-8 ReleaseFloorDemo.java
java ReleaseFloorDemo

# Test âm: JDK 24+ phải từ chối API được thêm từ Java 24
# khi target là 23.
if javac --release 23 ProcessApiTrap.java; then
    echo "ERROR: release 23 accepted API introduced in Java 24"
    exit 1
else
    echo "PASS: newer API rejected by --release 23"
fi
~~~

**Điều kiện:** Script này dùng compiler **JDK 24 trở lên có hỗ trợ release 23**. Nếu dùng compiler JDK 23, test âm cũng fail vì API chưa có ở compiler, nhưng không minh họa sự khác biệt `--source/--target` khi compiler mới hơn.

Nếu có tests riêng chạy trên JDK 23, thực hiện trong **một job/container test riêng** theo chính sách hỗ trợ, không trộn runtime cũ vào production host.

### 15.2. Windows PowerShell

~~~powershell
java --version
javac --version

javac --release 23 -encoding UTF-8 ReleaseFloorDemo.java
if ($LASTEXITCODE -ne 0) {
    throw "Expected release 23 compilation to succeed"
}

java ReleaseFloorDemo
if ($LASTEXITCODE -ne 0) {
    throw "ReleaseFloorDemo failed"
}

javac --release 23 ProcessApiTrap.java
if ($LASTEXITCODE -eq 0) {
    throw "Unexpected: Java 24 API accepted for release 23"
}

Write-Output "PASS: Java 24 API rejected for target 23"
~~~

**Các lệnh âm cố ý làm compiler trả nonzero**; không được gắn chúng vào production startup. Nếu dùng PowerShell phiên bản khác, vẫn nên kiểm tra `$LASTEXITCODE` của external program thay vì chỉ dựa vào `$?`.

## 16. Nguyên tắc xử lý preview khi nâng Java 23 → 25/27

### Các feature theo phiên bản

| Ví dụ | Trạng thái tại Java 23 | Trạng thái hiện hành cần biết |
|---|---|---|
| **Javadoc Markdown `///` (JEP 467)** | **Final/standard** từ JDK 23 | Tiếp tục hỗ trợ trên JDK 25–27, không cần preview |
| **Stream Gatherers** | **Second Preview — JEP 473** | **Final trong JDK 24 — JEP 485** |
| **Các preview feature khác của JDK 23** | Chỉ dùng với JDK 23 và `--enable-preview` khi đúng JEP | Đọc JEP/release notes hiện hành; có thể đã đổi hoặc bị rút |
| **Records, pattern matching for switch, virtual threads** | Đã chuẩn hóa từ các JDK trước 23 | Có thể dùng mà không cần preview nếu `--release` đủ cao |

### Nguyên tắc chọn phiên bản

1. Dùng **API đã final** nếu đang xây ứng dụng mới.
2. Không giữ JVM/compiler flags `--enable-preview` trong bản phát hành chỉ vì một hướng dẫn Java 23 cũ yêu cầu chúng.
3. Nếu có mã preview JDK 23, **migrate source** sang trạng thái API được hỗ trợ ở JDK đích rồi biên dịch lại.
4. Xác nhận các công cụ `javadoc`, IDE language level và annotation processors phù hợp, không chỉ `javac`.
5. Không dựa vào preview class files chạy cross-release: chúng bị ràng buộc chặt với Java release đã tạo ra.

**Không suy diễn từ `--release 23` rằng có thể tự động dùng mọi preview từng có trong Java 23**. Với công việc production năm 2026, nên bám API stable và toolchain được bảo trì.

## 17. Những điều --release KHÔNG bảo đảm

| Điều `--release` làm được | Điều cần kiểm thử riêng |
|---|---|
| Giới hạn cú pháp Java | Hành vi runtime, performance, GC, CPU quota |
| Giới hạn class-file target | JAR bên thứ ba có bytecode vượt version không |
| Giới hạn API Java nền tảng | Reflection, JNI/FFM, native libs và provider |
| Ngăn code gọi API được thêm sau target tại compile time | Thư viện runtime có dùng API mới trong implementation không |
| Cung cấp API signatures mục tiêu | Runtime image `jlink` có đủ modules không |
| Giúp phát hiện Java 24-only methods khi target 23 | Container/OS có đủ file, network, charset, certificates không |
| Xác định target của những source đang biên dịch | Plugin/annotation processor có tự chạy trên compiler JDK không |
| Đảm bảo code mới không dùng syntax future release | Mức hỗ trợ bảo mật của một bản JDK đã hết vòng đời update |

### Đặc biệt với dependencies

Một JAR có classfile major `67` vẫn có thể:

- Dùng reflection để tìm một method chỉ tồn tại ở Java 24.
- Phụ thuộc native library không có trên máy khách.
- Dùng một JDK-specific module không có trong runtime tùy biến.
- Cố tải một implementation class được tạo bởi bản JDK mới hơn.
- Thực hiện ký/giải mã với provider hoặc thuật toán mà runtime JDK 23 không hỗ trợ.

**Không dùng `--release` làm chứng nhận rằng toàn bộ ứng dụng đã tương thích; nó chỉ kiểm tra phần của compiler dưới hợp đồng được công bố.**

## 18. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `error: release version 23 not supported` | `javac` từ JDK cũ hơn 23 hoặc compiler không hỗ trợ target 23 | Kiểm tra `javac --version`/`--help`, chọn JDK toolchain phù hợp |
| `invalid target release: 23` | Toolchain/plugin gọi compiler quá cũ hoặc cấu hình build sai | Chọn compiler có hỗ trợ target, kiểm tra Maven/Gradle JVM |
| `no suitable method found for waitFor(Duration)` với `--release 23` | Đúng: method chỉ có từ JDK 24 | Dùng `waitFor(long, TimeUnit)` hoặc nâng minimum target |
| `--release 23` kết hợp `--source 23` bị lỗi | Hai cấu hình không được dùng cùng nhau | Chỉ giữ `--release 23` |
| `UnsupportedClassVersionError` trên Java 23 | Class được tạo bằng target mới hơn 23 | Biên dịch lại với `--release 23`, kiểm dependencies |
| `NoSuchMethodError` trên Java 23 nhưng bytecode major 67 | `--source/--target` không khóa Java platform API, hoặc dependency mismatched | Dùng `--release`, test runtime floor |
| `NoClassDefFoundError` trên JDK nhỏ | Missing dependency/module, runtime tùy biến | Kiểm tra classpath/module path, `jlink` image |
| `package sun.* is not visible` | Dùng JDK internals trái hợp đồng | Sửa sang API public; không dùng `--add-exports` để phá `--release` |
| Preview code của JDK 23 không compile trên JDK 27 | Preview đã đổi/mất và không thể bật preview cũ | Migrate source sang feature final ở JDK mới |
| `UnsupportedClassVersionError` dù bật `--enable-preview` | Preview class file gắn release khác | Biên dịch lại trên JDK đích, không reuse binary |
| Javadoc Markdown không hiển thị | `javadoc` tool quá cũ hoặc build task dùng doclet khác | Dùng javadoc JDK 23+, kiểm config |
| Mã `List.getFirst()` lỗi với `--release 17` | API mới từ JDK 21 | Dùng API tương thích 17 hoặc nâng floor |
| Build Maven/Gradle xanh, production fail | Test chạy JDK cao hơn minimum hoặc dependencies không tương thích | CI matrix chạy trên runtime tối thiểu |
| `javap` in major 67 nhưng runtime vẫn lỗi | Major chỉ kiểm bytecode format, không kiểm mọi method/dependency | Kiểm Java API links, runtime logs và jars |
| `java --version` và `javac --version` không khớp | PATH/JAVA_HOME/toolchain khác nhau | Chỉ định JDK tools và runtime image rõ ràng |
| `--release 23` fail trên JDK tương lai | Compiler đã thôi hỗ trợ bản target cũ | Dùng toolchain bảo trì có hỗ trợ target hoặc nâng runtime floor |

## 19. Checklist chọn release cho dự án thực tế

### Trước khi biên dịch

- [ ] Xác nhận **runtime tối thiểu thực sự** phải hỗ trợ.
- [ ] Kiểm tra **JDK vendor/build** của `javac`, không chỉ `java`.
- [ ] Dùng `javac --help` để chắc rằng compiler nhận target release.
- [ ] Chọn **`--release N`** thay vì chỉ `--source N --target N`.
- [ ] Không bật preview nếu ứng dụng không dùng feature preview còn hiệu lực.
- [ ] Kiểm dependency versions, bytecode level và requirements của plugins.
- [ ] Với `javadoc`, dùng tool hỗ trợ Markdown `///` khi tài liệu cần tính năng đó.

### Sau khi biên dịch

- [ ] Dùng `javap -verbose` xác nhận major version với module/class đại diện.
- [ ] Chạy **unit/integration tests trên runtime thấp nhất** theo chính sách support.
- [ ] Chạy tiếp trên JDK hiện hành sẽ được triển khai để phát hiện regression.
- [ ] Kiểm tra reflection, native libs, JDK-specific modules và security providers.
- [ ] Chạy negative compile tests cho các API mới hơn floor (ví dụ `Process.waitFor(Duration)`).
- [ ] Với preview, xác minh không có preview class files trong artifacts hỗ trợ nhiều runtime.
- [ ] Ghi kết quả CI theo **vendor/JDK full build**, classfile target, test matrix.

### Trước khi phát hành

- [ ] Không hứa “hỗ trợ Java 23” nếu không có khả năng kiểm thử/duy trì runtime đó.
- [ ] Có kế hoạch nâng minimum JDK khi phiên bản cũ hết support.
- [ ] Phân biệt **JDK chọn để build** với **JDK sẽ chạy sản phẩm**.
- [ ] Không dùng `--release` để che một dependency runtime không tương thích.
- [ ] Đánh giá SLO và bảo mật trên runtime triển khai cuối cùng.

## 20. Bài tập thực hành

1. **Ba lớp kiểm soát:** Viết bằng lời vì sao `--release 23` chặt chẽ hơn `--source 23 --target 23`.
2. **Baseline:** Chạy `ReleaseFloorDemo.java` với `--release 23`. Ghi lại output.
3. **Target 21:** Biên dịch cùng code với `--release 21`. Vì sao vẫn hợp lệ?
4. **Target 17:** Chạy negative compile với `--release 17`. Tìm method bị compiler từ chối và bản Java giới thiệu nó.
5. **API trap:** Biên dịch `ProcessApiTrap.java` bằng `--release 23` trên JDK 24+. Giải thích nguyên nhân lỗi.
6. **Đổi target:** Chạy `--release 24` với `ProcessApiTrap.java`. Mốc API nào đã thay đổi?
7. **Source/target trap:** Dùng `--source 23 --target 23` với `ProcessApiTrap.java`. Tại sao biên dịch thành công có thể tạo lỗi runtime trên JDK 23?
8. **Classfile:** Dùng `javap -verbose` để so major 65 và 67 cho cùng source hợp lệ ở hai targets.
9. **Preview:** Giải thích vì sao `--enable-preview --release 23` hợp lệ chỉ khi dùng đúng JDK 23 và không nên chuyển nguyên binary sang JDK 27.
10. **Javadoc:** Tạo HTML docs từ `///` bằng javadoc JDK 23+; phân biệt thay đổi tool với Java platform API.
11. **Toolchain:** Trên máy có nhiều JDK, kiểm tra `java`, `javac`, `JAVA_HOME` và path. Vì sao có thể không trùng?
12. **Maven:** Cấu hình `maven.compiler.release=23` và xác minh test JVM có đúng bản thấp nhất.
13. **Gradle:** Cấu hình toolchain JDK 27 nhưng `options.release=23`. Giải thích ý nghĩa của từng mục.
14. **Dependency:** Một thư viện có bytecode major 71. Ứng dụng target 23 có dùng được trên JDK 23 không? Cần thay thư viện thế nào?
15. **Reflection:** Một thư viện dùng `Class.forName` để gọi Java 24 API. Vì sao `--release 23` có thể không phát hiện?
16. **CI:** Thiết kế build matrix với một compiler JDK mới và ít nhất hai runtime JDK hợp lệ. Ghi trường hợp compile âm.
17. **Nâng floor:** Một sản phẩm không còn hỗ trợ runtime Java 23 và đã chuyển sang JDK 25. Bạn có nên giữ `--release 23`? Nêu lợi/hại.
18. **Rà soát tính cập nhật:** Phân loại `///` Javadoc, Stream Gatherers và các preview của Java 23 theo trạng thái năm 2026.

**Tiêu chí hoàn thành:** Bạn chọn được **`--release` theo JDK chạy tối thiểu**, giải thích ràng buộc syntax/classfile/API, chứng minh `--release 23` ngăn gọi `Process.waitFor(Duration)` (API Java 24), phân biệt preview Java 23 với API chuẩn và thiết lập được kiểm thử **compile + runtime**.

## 21. Tài liệu tham khảo chính thức và còn áp dụng

1. Oracle, [`javac` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `--source`, `--target`, hạn chế API và dải target được hỗ trợ.
2. Oracle, [`javac` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release` vẫn được khuyến nghị; giao diện compiler hiện hành.
3. Oracle, [Preparing for Migration — JDK 23](https://docs.oracle.com/en/java/javase/23/migrate/preparing-migration.html) — ưu tiên `--release` thay vì `-source/-target`.
4. Oracle, [Preparing for Migration — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — cách chọn toolchain và rà soát khi nâng cấp.
5. OpenJDK, [JEP 247: Compile for Older Platform Versions](https://openjdk.org/jeps/247) — nền tảng kỹ thuật của `--release`.
6. Oracle, [Preview Features — Java 23](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html) — preview phải dùng đúng JDK tại compile và runtime.
7. Oracle, [Preview Features — Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — quy tắc preview còn áp dụng.
8. Oracle, [Java Virtual Machine Specification `1.5.1 — Java 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html) — classfile preview minor 65535 và ràng buộc runtime release.
9. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — Javadoc Markdown đã final ở JDK 23.
10. Oracle, [Markdown in Documentation Comments — JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — cú pháp `///` và Markdown Javadoc.
11. Oracle, [`Process` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Process.html) — `waitFor(Duration)` có `Since: 24`.
12. OpenJDK, [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — API gatherers final từ JDK 24, không cần preview.
13. Oracle, [Java Downloads](https://www.oracle.com/java/technologies/downloads/) — xác minh JDK hiện hành và bản LTS đang được cung cấp.
14. Oracle, [`javap` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javap.html) — đọc class-file metadata với `-verbose`.
15. Oracle, [`List` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html) — `getFirst()` trong `SequencedCollection` từ Java 21.
16. Oracle, [`java` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — cách chạy class, source-file mode và preview.

> **Ghi nhớ:** `javac --release N` kiểm soát **cú pháp Java N + classfile target N + API nền tảng Java N**, nên phù hợp hơn `--source N --target N` khi xây artifact chạy trên JVM cũ. Với bài Java 23, **`--release 23`** giúp phát hiện Java 24-only API ngay tại compile time; nhưng nếu sản phẩm tối thiểu chỉ cần Java 21 hoặc đã nâng lên Java 25, hãy chọn đúng floor đó. **Javadoc Markdown từ Java 23 là tính năng chuẩn; preview của Java 23 không được giữ nguyên binary cho JDK mới.**
