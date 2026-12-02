# Kiểm thử tương thích mã nguồn, nhị phân và hành vi

> Cập nhật ngày 29-11-2026 theo Oracle JDK 27. Một lần nâng JDK hoặc thư viện có thể giữ khả năng biên dịch nhưng làm binary cũ không liên kết được; cũng có thể giữ cả source lẫn binary nhưng thay đổi hành vi lúc chạy. Vì vậy, kiểm thử tương thích cần tách ba lớp: source compatibility, binary compatibility và behavioral compatibility.

Không nên kết luận ứng dụng tương thích chỉ vì `javac` biên dịch thành công hoặc JVM khởi động được. Mã nguồn, class file, dependency, reflection, service provider, dữ liệu serialization và môi trường chạy đều có hợp đồng riêng. Một bộ migration regression tốt phải kiểm tra các hợp đồng này bằng những phép thử độc lập và trên đúng JDK mục tiêu.

## 1. Ba loại tương thích cần kiểm tra

Oracle JDK Release Notes và Java Language Specification phân biệt ba khái niệm:

| Loại | Câu hỏi cần trả lời | Cách kiểm tra chính |
| --- | --- | --- |
| Source compatibility | Source cũ có tiếp tục biên dịch được khi dùng compiler/API mới không? | Biên dịch lại source consumer với `javac --release`, dependency mới và cấu hình build thật |
| Binary compatibility | Class file đã biên dịch trước đó có tiếp tục liên kết với thư viện mới không? | Giữ nguyên binary consumer cũ, thay dependency/runtime rồi chạy integration test; kiểm tra API signature và class-file version |
| Behavioral compatibility | Chương trình có tiếp tục cho kết quả và tác dụng phụ như trước không? | Chạy regression suite, fixture dữ liệu, service loading, reflection và test theo locale/timezone/charset |

Ba loại tương thích liên quan nhưng không thay thế nhau:

- Source compile được không chứng minh binary cũ vẫn chạy; source có thể được biên dịch lại thành descriptor mới.
- Binary liên kết được không chứng minh kết quả nghiệp vụ giống trước; method có thể vẫn tồn tại nhưng đổi logic.
- Kết quả test trên một máy không chứng minh hành vi giống nhau trên máy khác nếu locale, timezone, charset, classpath hoặc module configuration khác nhau.

JLS định nghĩa binary compatibility theo khả năng các binary đã liên kết thành công trước đó tiếp tục liên kết mà không lỗi. Behavioral compatibility rộng hơn vì nó xét ngữ nghĩa thực thi, dữ liệu và tương tác với môi trường.

## 2. Chốt ma trận phiên bản trước khi nâng cấp

Trước khi chạy test, hãy ghi rõ:

- JDK đang dùng ở production và JDK đích, bao gồm vendor, version, build và kiến trúc.
- JDK tối thiểu mà ứng dụng phải hỗ trợ.
- Phiên bản thư viện trực tiếp và gián tiếp, plugin build, annotation processor và agent.
- Phiên bản bytecode của artifact, module path/classpath và các tùy chọn JVM.
- Hệ điều hành, container image, CPU architecture, locale, timezone và encoding.
- Dạng dữ liệu cũ phải tiếp tục đọc: Java Serialization, file, message, database record, cache hoặc format riêng.
- Các SLO và hành vi nghiệp vụ không được thay đổi.

Một ma trận tối thiểu nên có các lượt sau:

| Lượt | Compiler | Runtime | Dependency | Mục tiêu |
| --- | --- | --- | --- | --- |
| Baseline | JDK hiện tại | JDK hiện tại | Dependency hiện tại | Ghi kết quả chuẩn trước nâng cấp |
| Source check | JDK 27 với `--release` theo target | JDK mục tiêu | Dependency mới | Kiểm tra source cũ có biên dịch với API mục tiêu không |
| Binary check | Không biên dịch lại consumer cũ | JDK 27 | Dependency mới | Kiểm tra binary cũ có liên kết và chạy được không |
| Behavioral check | Artifact candidate | JDK 27 | Dependency mới | Kiểm tra kết quả, side effect và tích hợp |
| Environment check | Artifact candidate | JDK 27 | Dependency mới | Chạy trên locale, timezone, charset, OS và container đại diện |

Nếu vừa thay JDK, thư viện, cấu hình module và dữ liệu cùng lúc, khi test thất bại sẽ khó xác định nguyên nhân. Hãy thay đổi theo từng nhóm có kiểm soát và lưu lại lệnh build/run chính xác.

## 3. Dùng `javac --release` để kiểm tra source/API target

Trên JDK 27, `javac --release N` là cách chuẩn để biên dịch code cho một release Java được hỗ trợ. Tùy chọn này đồng thời đặt:

- Quy tắc ngôn ngữ/source level của release N.
- Tập API Java SE và JDK được công bố ở release N.
- Class file target tương ứng release N.

Ví dụ, ứng dụng cần tiếp tục hỗ trợ Java 17 nhưng được build bằng JDK 27:

```bash
javac --release 17 \
      -encoding UTF-8 \
      -d build/classes \
      src/main/java/com/example/App.java
```

Nếu source dùng API chỉ có từ Java 21 trở lên, lệnh trên sẽ báo lỗi ngay cả khi compiler đang chạy trên JDK 27. Đây là điều mong muốn: nó phát hiện source đã vô tình phụ thuộc API mới hơn runtime tối thiểu.

Khi target là Java 27:

```bash
javac --release 27 \
      -encoding UTF-8 \
      -d build/classes \
      src/main/java/com/example/App.java
```

Không ghép `--release` với `--source` hoặc `--target`; các tùy chọn này loại trừ lẫn nhau. Khi hỗ trợ JDK 9 trở lên, `--source` + `--target` riêng lẻ không đủ để giới hạn API mà source có thể gọi. `--release` giải quyết đồng thời source rules, API signatures và bytecode target. Cách cấu hình boot class path cũ cho JDK trước module system không phải cách chuẩn cho JDK hiện đại.

### Lưu ý về `--release` và preview

- Giá trị release phải nằm trong danh sách mà phiên bản `javac` hiện tại hỗ trợ; kiểm tra `javac --help` trên đúng JDK build.
- Không thể dùng `--release 17` để biên dịch source dựa trên preview feature của JDK 27.
- Class file phụ thuộc preview feature bị gắn với đúng release đó; không thể xem nó là artifact portable để chạy trên release khác.
- `--release` kiểm tra compile-time API, không thay thế binary compatibility test với dependency thực tế.

### Kiểm tra cả test và generated source

Không chỉ compile `src/main/java`. Cần compile test source, generated source, module descriptor, annotation processor output và source set riêng của integration test với cùng release mục tiêu. Nếu chỉ production source dùng `--release` còn test source compile bằng API JDK 27 mặc định, test có thể che giấu dependency không tồn tại trên runtime tối thiểu.

## 4. Kiểm tra public API signature trước và sau nâng cấp

Một thư viện được dùng bởi module khác nên xem public/protected API như hợp đồng. Hãy lưu snapshot API của phiên bản phát hành và so sánh với artifact mới.

### Dùng `javap` để xem signature

`javap` thuộc JDK 27, có thể xem public/protected member và JVM descriptor:

```bash
javap -classpath old-library.jar -public -s com.example.PaymentService
javap -classpath new-library.jar -public -s com.example.PaymentService
```

`-public` giới hạn output ở public member; `-protected` bao gồm protected member; `-s` hiển thị descriptor JVM. Khi cần xem modifier, annotation, generic signature và attribute chi tiết hơn, dùng `-v` hoặc `-p` trong môi trường kiểm tra phù hợp.

Ví dụ:

```text
public java.lang.String charge(java.math.BigDecimal);
  descriptor: (Ljava/math/BigDecimal;)Ljava/lang/String;
```

Descriptor là thông tin quan trọng để hiểu binary liên kết tới method nào. Generic type thường bị type erasure; thay đổi generic signature có thể làm source consumer biên dịch lại thất bại dù descriptor JVM không đổi.

### Dùng công cụ API compatibility trong CI

`javap` hữu ích để điều tra và lưu snapshot, nhưng so sánh thủ công không đủ cho thư viện lớn. Có thể tích hợp công cụ chuyên kiểm tra API như japicmp hoặc Revapi vào CI để so sánh public/protected API giữa artifact baseline và candidate.

Các công cụ này không thuộc JDK và cần được pin version như build dependency. Hãy cấu hình rõ:

- Artifact baseline là phiên bản thực sự đã phát hành.
- Artifact candidate là JAR vừa build.
- Package/API nào là public contract.
- Mức độ thay đổi nào làm build thất bại: binary incompatible, source incompatible hay thay đổi cần review.
- Cách xử lý API được đánh dấu internal, experimental hoặc chỉ dùng nội bộ.

API checker chỉ phân tích cấu trúc khai báo. Nó không thể chứng minh hành vi method giữ nguyên hoặc mọi class loader/module đều nhìn thấy dependency.

### Các thay đổi thường gây lỗi source hoặc binary

| Thay đổi | Source compatibility | Binary compatibility | Rủi ro |
| --- | --- | --- | --- |
| Xóa hoặc đổi tên public method | Không tương thích | Không tương thích | `NoSuchMethodError` với binary cũ |
| Xóa hoặc đổi tên public field | Không tương thích | Không tương thích nếu binary còn tham chiếu | `NoSuchFieldError` |
| Đổi kiểu trả về hoặc parameter type | Thường không tương thích | Descriptor thay đổi, thường không tương thích | `NoSuchMethodError` hoặc lỗi liên kết tương ứng |
| Đổi checked exception trong `throws` | Source caller có thể phải sửa | Thường vẫn liên kết vì `throws` không nằm trong JVM descriptor | Source rebuild thất bại hoặc hành vi lỗi mới |
| Thêm overload | Có thể gây ambiguous call khi compile lại | Binary cũ thường tiếp tục gọi descriptor cũ | Source cũ có thể không còn compile |
| Đổi generic signature nhưng giữ erasure | Có thể không tương thích source | Có thể vẫn tương thích binary | Compiler/type inference hoặc reflection generic thay đổi |
| Giảm access public/protected | Không tương thích | Có thể gây `IllegalAccessError` | Caller cũ mất quyền truy cập |
| Đổi static thành instance hoặc ngược lại | Không tương thích | Không tương thích | `IncompatibleClassChangeError` |
| Đổi logic nhưng giữ signature | Có thể vẫn compile | Có thể vẫn link | Behavioral regression |

Ví dụ về overload gây lỗi source:

```java
// API cũ
public void send(Object value) {}

// API mới thêm hai overload
public void send(String value) {}
public void send(Integer value) {}
```

Source cũ có lời gọi `send(null)` trước đây chọn `send(Object)`, nhưng sau khi thêm hai overload, lời gọi có thể trở nên mơ hồ. Binary cũ đã biên dịch vẫn chứa descriptor `send(Object)` và không tự đổi thành một lời gọi overload mới.

## 5. Kiểm tra class-file version và preview marker

Mỗi release Java có class-file major version. JVM chỉ nạp class file có version nằm trong phạm vi mà runtime hỗ trợ.

| Java release | Major version |
| --- | ---: |
| Java 8 | 52 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

JDK 27 hỗ trợ class-file major version đến 71. Nếu ứng dụng hoặc dependency được build bằng JDK 27 rồi chạy trên JDK cũ hơn, runtime cũ có thể ném `UnsupportedClassVersionError`.

Kiểm tra version bằng `javap`:

```bash
javap -verbose -classpath build/classes com.example.App
```

Trong output, tìm `major version` và `minor version`. Có thể dùng `javap -verbose path/to/App.class` để kiểm tra một class file cụ thể mà không cần biết classpath.

### Preview minor version

Với class file dùng preview feature từ Java 12 trở lên, minor version là `65535`. Ví dụ class file `71.65535` phụ thuộc preview feature của Java 27 và bị ràng buộc với đúng release đó. Nó cần runtime cùng release và `--enable-preview`; bật preview ở release khác không làm class file này portable.

Nếu sản phẩm phát hành cho nhiều JDK, hãy tránh để preview class file lọt vào artifact production ngoài mục đích đã được xác định. Kiểm tra cả class được sinh bởi compiler, annotation processor, bytecode enhancer, proxy generator và plugin.

## 6. Chạy binary cũ với dependency mới mà không biên dịch lại

Đây là phép thử trực tiếp cho binary compatibility. Không compile lại consumer cũ trước khi chạy, nếu không compiler có thể che mất lỗi liên kết.

Ví dụ quy trình:

1. Compile `Client.class` với `old-library.jar`.
2. Lưu nguyên binary consumer đã compile.
3. Thay `old-library.jar` bằng `new-library.jar` trên runtime classpath/module path.
4. Chạy chính binary cũ với JDK mục tiêu.
5. Thực hiện các đường code thực tế, không chỉ khởi động main class.

```bash
# Build consumer với API cũ
javac -cp old-library.jar -d old-client-classes src/Client.java

# Không compile lại Client.class; chỉ thay dependency lúc chạy
java -cp old-client-classes:new-library.jar com.example.Client
```

Trong môi trường Windows, dấu phân cách classpath là dấu chấm phẩy (`;`); trong ví dụ trên dấu `:` phù hợp với Linux/macOS. Dùng đúng cú pháp theo shell và OS của CI.

### Các lỗi liên kết cần nhận diện

| Error | Nguyên nhân thường gặp |
| --- | --- |
| `NoSuchMethodError` | Method mà binary tham chiếu không còn tồn tại với descriptor cũ |
| `NoSuchFieldError` | Field đã bị xóa, đổi tên hoặc descriptor không còn khớp |
| `AbstractMethodError` | Runtime dispatch tới method abstract nhưng class thực tế không cung cấp implementation phù hợp |
| `IncompatibleClassChangeError` | Thay đổi class/interface hoặc static/instance không tương thích với binary caller |
| `IllegalAccessError` | Member/type không còn truy cập được theo access/module rule |
| `NoClassDefFoundError` | Class cần thiết không có trong runtime linkage path hoặc class initialization trước đó thất bại |
| `UnsupportedClassVersionError` | Class file có major/minor version runtime không hỗ trợ |

`ClassNotFoundException` khác `NoClassDefFoundError`: exception thứ nhất thường xuất hiện từ API tải class tường minh như `Class.forName`, còn error thứ hai xuất hiện khi JVM cần resolve một class trong quá trình liên kết hoặc thực thi.

Lỗi có thể chỉ xuất hiện khi một nhánh code được gọi lần đầu. Vì vậy, integration test phải thực thi method, reflection path, service provider và plugin path có liên quan, thay vì chỉ kiểm tra ứng dụng khởi động thành công.

## 7. Kiểm tra dependency và API nội bộ JDK

Các ứng dụng phụ thuộc vào package nội bộ như `sun.*`, `com.sun.*` hoặc `jdk.internal.*` có rủi ro cao khi nâng JDK. Những package này không phải API công khai được bảo đảm tương thích.

JDK 27 cung cấp `jdeps` để phân tích dependency của class, directory và JAR:

```bash
jdeps --jdk-internals --recursive app.jar
jdeps --missing-deps app.jar
jdeps --api-only --recursive app.jar
```

- `--jdk-internals` tìm tham chiếu đến JDK internal API.
- `--missing-deps` tìm dependency không resolve được trong classpath/module path đã cung cấp.
- `--api-only` giới hạn phân tích ở dependency xuất hiện trong public/protected API signature.

`jdeps` là phân tích tĩnh. Nó không tìm được mọi class được nạp động bằng tên chuỗi, mọi resource lookup hoặc mọi dependency được thêm qua plugin. Kết hợp nó với runtime test, log class loading và test triển khai plugin.

Không dùng package nội bộ JDK làm API thay thế chỉ vì class public tương đương chưa dễ tìm. Hãy chuyển sang API Java SE, API JDK được export chính thức hoặc thư viện được duy trì và có hợp đồng tương thích.

## 8. Reflection, module access và framework

Nâng JDK có thể làm lộ các giả định cũ về reflection. Từ hệ module Java, việc truy cập member private của package thuộc module khác phụ thuộc vào package đó có được `opens` cho module gọi hay không.

Ví dụ:

```java
Field field = LegacyModel.class.getDeclaredField("internalState");

if (field.trySetAccessible()) {
    Object value = field.get(model);
} else {
    throw new IllegalStateException(
            "Module/package không mở quyền reflection cho internalState");
}
```

`trySetAccessible()` trả về `false` nếu không thể suppress access checks. `setAccessible(true)` có thể ném `InaccessibleObjectException` khi module/package không mở quyền cần thiết.

Khi điều tra framework:

- Kiểm tra stack trace để xác định framework đang reflect vào package nào.
- Ưu tiên API public, constructor/factory hoặc extension point chính thức của framework.
- Nếu thật sự cần deep reflection giữa hai module do ứng dụng kiểm soát, khai báo `opens package.name to target.module;` trong `module-info.java`.
- `--add-opens source.module/package=target.module` có thể dùng làm biện pháp chẩn đoán hoặc chuyển tiếp có kiểm soát, nhưng cần đưa cấu hình cần thiết vào deployment manifest và kế hoạch loại bỏ.
- Không dựa vào `--illegal-access` như giải pháp hiện hành; cơ chế này đã bị loại bỏ sau giai đoạn chuyển tiếp của hệ module.

Kiểm thử reflection phải bao gồm cả classpath và module path nếu ứng dụng hỗ trợ hai kiểu triển khai. Framework có thể hoạt động trên unnamed module nhưng thất bại khi chạy trong named module do ranh giới `exports`/`opens` khác nhau.

## 9. Service loading và plugin discovery

Ứng dụng có thể biên dịch và liên kết thành công nhưng vẫn thiếu service provider ở runtime. `ServiceLoader` tìm provider theo cách khác nhau tùy classpath, module path, class loader và module layer.

### Provider trên classpath

JAR provider cần resource:

```text
META-INF/services/com.example.PaymentGateway
```

Nội dung là tên binary fully qualified của từng provider, mỗi tên một dòng:

```text
com.example.payment.stripe.StripeGateway
com.example.payment.bank.BankGateway
```

File cấu hình provider phải được đóng gói trong JAR và mã hóa UTF-8. Kiểm tra artifact thực tế bằng `jar tf` hoặc mở JAR để xác nhận resource có mặt và tên service khớp chính xác.

### Provider trên module path

Module ứng dụng khai báo service mà nó sử dụng:

```java
module com.example.checkout {
    requires com.example.payment.api;
    uses com.example.payment.PaymentGateway;
}
```

Module provider khai báo implementation:

```java
module com.example.payment.stripe {
    requires com.example.payment.api;
    provides com.example.payment.PaymentGateway
        with com.example.payment.stripe.StripeGateway;
}
```

`uses` và `provides` là một phần của module descriptor. Việc chỉ đặt JAR lên module path mà không khai báo đúng service directive có thể khiến provider không được tìm thấy như mong đợi.

### Lỗi runtime của ServiceLoader

Provider được tìm và khởi tạo lazy khi iterator/stream duyệt tới nó. `ServiceConfigurationError` có thể xuất hiện khi provider class không load được, không có constructor/provider method hợp lệ hoặc provider khởi tạo thất bại.

Không dựa vào thứ tự provider giữa các module/layer nếu hợp đồng ứng dụng không quy định thứ tự. Nếu ứng dụng cần một provider cụ thể, hãy cấu hình lựa chọn bằng tên/priority rõ ràng thay vì phụ thuộc thứ tự discovery.

Regression test cần chạy ít nhất:

- Classpath với `META-INF/services`.
- Module path với `uses`/`provides`.
- Module layer hoặc plugin class loader nếu sản phẩm sử dụng.
- Trường hợp thiếu provider, provider trùng, provider khởi tạo lỗi và provider phụ thuộc library khác.

## 10. Serialization compatibility và dữ liệu đã lưu

Binary compatibility của class không đảm bảo serialized data compatibility. Một class vẫn có thể load và link nhưng không đọc được stream cũ do `serialVersionUID`, serialized field, class hierarchy hoặc custom serialization protocol thay đổi.

Với class `Serializable` thông thường, cần kiểm tra:

- `serialVersionUID` được giữ theo serialized form đã phát hành.
- Field name và field type trong stream có còn tương thích không.
- Thay đổi superclass/interface có ảnh hưởng serialized class hierarchy không.
- `writeObject`, `readObject`, `readObjectNoData`, `writeReplace`, `readResolve` và `serialPersistentFields` có đúng chữ ký và logic không.
- Các invariant nghiệp vụ có còn được khôi phục đúng khi field mới nhận giá trị mặc định không.

Ví dụ, thêm field vào class có thể đọc được từ stream cũ, nhưng field mới sẽ nhận `null`, `0` hoặc `false` nếu không có logic khởi tạo phù hợp. Đổi kiểu primitive field hoặc thay đổi hierarchy có thể không tương thích. Giữ UID không tự sửa được mọi thay đổi schema.

Hãy giữ fixture serialized data được tạo bởi từng phiên bản producer còn được hỗ trợ. Mỗi fixture cần có expected business state sau khi deserialize, không chỉ kiểm tra không ném exception. Nếu dùng `ObjectInputFilter`, cấu hình filter trong test để bảo đảm class hợp lệ vẫn được phép và class ngoài hợp đồng vẫn bị từ chối.

Không dùng dữ liệu serialized từ nguồn không tin cậy làm fixture tùy tiện trong CI. Bảo vệ fixture và chỉ deserialize dữ liệu đã được kiểm soát bằng allow-list phù hợp.

## 11. Kiểm thử behavioral compatibility theo môi trường

Một thay đổi JDK có thể ảnh hưởng kết quả định dạng, parsing hoặc xử lý thời gian dù code vẫn compile và link. Hãy kiểm tra các phụ thuộc môi trường thường bị bỏ qua.

### Locale

Default `Locale` được xác định khi JVM khởi động từ môi trường và các system property như `user.language`, `user.script`, `user.country`, `user.variant` và `user.extensions`. Các API định dạng số, tiền tệ, ngày tháng và resource bundle có thể cho kết quả khác giữa máy developer, CI và production.

Với dữ liệu máy đọc hoặc protocol, chỉ định locale rõ ràng:

```java
String amount = NumberFormat.getNumberInstance(Locale.ROOT)
        .format(new BigDecimal("1234.50"));

DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", Locale.ROOT);
```

Với nội dung hiển thị cho người dùng, dùng locale của user/request một cách tường minh. Đừng dùng default locale toàn JVM để tạo key, file name, decimal string hoặc nội dung protocol.

### Timezone và TZDB

`ZoneId.systemDefault()` phụ thuộc timezone của môi trường. `ZoneRulesProvider` cung cấp quy tắc timezone và dữ liệu TZDB có thể được cập nhật giữa các JDK. JDK 27 chứa IANA timezone database 2026b; khi quy định giờ mùa hè hoặc lịch sử timezone thay đổi, kết quả chuyển đổi local date-time sang instant có thể khác so với runtime cũ.

Hãy dùng `Instant` để lưu thời điểm tuyệt đối, giữ `ZoneId` vùng khi nghiệp vụ cần múi giờ địa lý, và chỉ định timezone rõ ràng khi format hoặc tính lịch:

```java
ZonedDateTime scheduled = LocalDateTime
        .of(2027, 3, 28, 9, 0)
        .atZone(ZoneId.of("Europe/Paris"));

String text = DateTimeFormatter.ISO_ZONED_DATE_TIME.format(scheduled);
```

Không mặc định rằng cùng một `ZoneId` luôn có offset tương lai giống nhau giữa các phiên bản TZDB. Kiểm thử các thời điểm sát DST gap/overlap, ngày chuyển đổi chính sách và dữ liệu lịch sử. Nếu lưu `ZoneId`, runtime khác có thể không có đúng ruleset đã dùng khi ghi; kiểm tra `ZoneRulesException` và quy trình xử lý dữ liệu.

### Charset

Từ JDK 18, UTF-8 là default charset cho các API Java SE dùng default charset trên mọi hệ điều hành theo JEP 400. JDK 17 trở về trước thường phụ thuộc locale/code page của host. Vì vậy, file text cũ được ghi bằng Windows code page hoặc encoding địa phương có thể bị đọc sai khi nâng lên JDK mới.

Đừng dùng default charset cho định dạng lưu trữ hoặc protocol. Chỉ định rõ:

```java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    // đọc dữ liệu UTF-8 đã được quy định trong format
}

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
```

Lưu ý `System.in`, `System.out` và `System.err` có encoding riêng qua `stdin.encoding`, `stdout.encoding`, `stderr.encoding`; chúng không nhất thiết bằng `Charset.defaultCharset()`. Nếu chương trình CLI được dùng bởi script hoặc pipe, cần test encoding của cả hai phía.

`-Dfile.encoding=COMPAT` trên JDK 18 trở lên có thể dùng trong điều tra để tái hiện hành vi default charset cũ; đây không phải cách sửa lâu dài cho dữ liệu không khai báo encoding. Với dữ liệu cũ, xác định encoding thật và đọc bằng charset tường minh.

## 12. Kiểm tra các thay đổi hành vi từ JDK release notes

Mỗi release JDK có thể có behavioral incompatibility hoặc thay đổi mặc định. Khi nâng nhiều release, đừng chỉ đọc release notes của release cuối cùng. Hãy kiểm tra các thay đổi từ JDK hiện tại đến JDK đích theo từng release và migration guide.

Quy trình tham khảo trên JDK 27:

1. Đọc Oracle JDK 27 Migration Guide và Significant Changes.
2. Đọc consolidated release notes cho từng release trung gian mà ứng dụng đi qua.
3. Tìm mục source, binary, behavioral compatibility và removed/deprecated APIs.
4. Kiểm tra cờ JVM cũ, internal API, default charset, locale/timezone data, security policy, TLS provider và serialization.
5. Chạy `jdeps`, compile source và binary test trước khi chạy behavioral suite.
6. Ghi lại từng thay đổi có ảnh hưởng, cách kiểm tra và quyết định giữ/sửa.

JDK 27 release notes mô tả ba loại incompatibility source, binary và behavioral. Migration Guide cũng khuyến nghị thử chạy ứng dụng trên JDK mới trước, sau đó nâng dependency, compile khi cần và chạy `jdeps`; khi ứng dụng khởi động được, vẫn phải kiểm tra kỹ test để bảo đảm behavior không đổi.

## 13. Xây dựng migration regression suite

Một migration suite nên có các nhóm test độc lập để biết chính xác lớp tương thích nào bị hỏng.

| Nhóm test | Input | Điều kiện pass |
| --- | --- | --- |
| Source compile | Source cũ, test source, generated source | Biên dịch được bằng JDK 27 với `--release` mục tiêu |
| API signature | Baseline JAR và candidate JAR | Không có API break ngoài thay đổi đã được chấp thuận |
| Binary linkage | Binary consumer cũ + dependency mới | Load/link và thực thi các đường code quan trọng không có linkage error |
| Class-file version | Toàn bộ class trong artifact/dependency | Major/minor version phù hợp runtime tối thiểu; không có preview marker ngoài chủ đích |
| Reflection | Framework, plugin, serializer, DI/ORM | Member cần truy cập được qua public API hoặc module `opens` hợp lệ |
| Service loading | Classpath/module path/plugin layer | Provider được tìm đúng, khởi tạo được, lỗi được phát hiện rõ |
| Serialization | Fixture từ các producer version cũ | Deserialize và khôi phục đúng state nghiệp vụ; filter vẫn từ chối class ngoài allow-list |
| Locale/timezone | Locale và TZDB đại diện | Kết quả parsing/formatting/tính lịch đúng theo policy |
| Charset | UTF-8 và fixture legacy encoding | Byte/text không bị mojibake hoặc thay đổi ngoài hợp đồng |
| End-to-end | Workload nghiệp vụ thật | SLO, dữ liệu, side effect và tích hợp giữ đúng kỳ vọng |

### Kiểm thử source và binary song song

Với mỗi thư viện nội bộ:

1. Compile một consumer source sạch với API candidate.
2. Chạy binary consumer đã build từ baseline với API candidate mà không rebuild.
3. Chạy consumer mới với API candidate.
4. So sánh lỗi compile, linkage error và kết quả nghiệp vụ.

Ba lượt này giúp phân biệt lỗi source, binary và behavioral. Nếu chỉ chạy consumer mới, có thể bỏ sót binary cũ còn được triển khai ở một service khác.

### Kiểm thử dữ liệu và side effect

Regression suite cần kiểm tra không chỉ return value mà còn:

- Database writes, transaction boundary và schema mapping.
- Message key, ordering, retry và idempotency.
- File format, encoding, newline và tên file.
- Serialization/deserialization, cache key và persisted state.
- Service provider được chọn, plugin lifecycle và class loader.
- Log/metrics/trace labels nếu chúng là hợp đồng vận hành.
- Threading, scheduling, timeout và resource cleanup.

Khi test snapshot, chỉ snapshot phần output ổn định theo hợp đồng. Không nên khóa chặt toàn bộ stack trace, timestamp, locale-specific text hoặc thứ tự provider nếu các yếu tố đó không được quy định.

## 14. Quy trình nâng cấp và tiêu chí chấp nhận

Một quy trình thực tế có thể chia thành các bước:

1. **Inventory:** liệt kê runtime, build tool, dependency, agent, plugin, API nội bộ và dữ liệu lưu trữ.
2. **Compile:** dùng JDK 27 với `--release` tương ứng runtime tối thiểu; xử lý warning/error source.
3. **API review:** so sánh signature baseline/candidate và phân loại thay đổi source/binary.
4. **Binary test:** chạy binary cũ với thư viện mới; xử lý linkage errors và class-file version.
5. **Runtime integration:** test reflection, module boundaries, ServiceLoader, class loader và plugin.
6. **Data compatibility:** chạy fixture serialization và dữ liệu lưu trữ lịch sử.
7. **Behavior matrix:** chạy locale, timezone, charset, OS, container và timezone database đại diện.
8. **End-to-end:** chạy migration regression suite, load test và kiểm tra SLO.
9. **Canary:** triển khai một phần traffic, theo dõi error rate, latency, logs và dữ liệu thực tế.
10. **Rollback:** giữ artifact, JDK image và cấu hình trước nâng cấp; xác minh khả năng quay lại mà không làm mất hoặc biến đổi dữ liệu.

Chỉ chấp nhận nâng cấp khi:

- Source consumer được hỗ trợ compile với `--release` mục tiêu.
- Binary consumer cũ được hỗ trợ link/run hoặc có kế hoạch rebuild được phê duyệt.
- API break được ghi nhận và có versioning/migration plan.
- Không có class-file version hoặc preview dependency ngoài chủ đích.
- Reflection, ServiceLoader và module path hoạt động như deployment thật.
- Fixture dữ liệu cũ được đọc đúng hoặc đã có migration rõ ràng.
- Behavioral regression suite đạt và SLO không suy giảm ngoài ngưỡng đã định.
- Có kế hoạch rollback và kiểm chứng dữ liệu sau rollback.

## 15. Những ngộ nhận cần tránh

- **“`--release` chứng minh binary compatibility.”** Không. Nó kiểm tra source/API target và tạo bytecode target; binary cũ cần được chạy riêng với dependency mới.
- **“JAR build được trên JDK 27 thì chạy được trên mọi JDK cũ.”** Không. Class-file major version và API được gọi phải nằm trong phạm vi runtime đích.
- **“API signature không đổi nghĩa là hành vi không đổi.”** Không. Method có thể giữ descriptor nhưng đổi semantics, exception hoặc side effect.
- **“Thêm overload luôn an toàn.”** Binary cũ có thể vẫn link, nhưng source cũ có thể trở nên ambiguous khi compile lại.
- **“JVM khởi động thành công là migration pass.”** Không. Nhiều linkage, reflection, service loading hoặc serialization path chỉ lỗi khi được sử dụng.
- **“Locale/timezone/charset là cấu hình ngoài ứng dụng.”** Chúng ảnh hưởng trực tiếp parsing, formatting, lịch và dữ liệu byte/text.
- **“Giữ `serialVersionUID` là đủ.”** Không. Field type, hierarchy và custom serialization protocol vẫn có thể không tương thích.
- **“`--add-opens` giải quyết triệt để reflection.”** Không. Đây chỉ là cấu hình mở package; cần xác định API/module contract và thu hẹp quyền mở.

## Tài liệu tham khảo

- [Oracle JDK 27 Release Notes — Kinds of Compatibility](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html)
- [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html)
- [Oracle JDK 27 — `javac` Command and `--release`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Java Language Specification, Java SE 27 — Chapter 13: Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se27/html/jls-13.html)
- [Java Virtual Machine Specification, Java SE 27 — Class File Versions](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html)
- [Oracle JDK 27 — `javap` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html)
- [Oracle JDK 27 — `jdeps` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [Oracle Java SE 27 — `AccessibleObject`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Oracle Java SE 27 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html)
- [Oracle Java SE 27 — `ModuleDescriptor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.html)
- [Oracle Java SE 27 — `Locale`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html)
- [Oracle JDK 27 — Supported Encodings and Default Charset](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html)
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)
- [Oracle JDK 27 — Release Notes and IANA Time Zone Data](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
