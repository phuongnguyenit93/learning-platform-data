# Đọc cảnh báo preview, deprecation và API nội bộ bằng `javac -Xlint`

> **Chương:** Cờ tính năng và tương thích — **JAVA_VERSION_JAVA24**  
> **Bối cảnh:** Java 24 đưa vào các API chuẩn như **Stream Gatherers** và **Class-File API**, đồng thời có các API/cú pháp preview, cơ chế incubator và thay đổi JVM. Khi chọn công nghệ, kiểm thử và nâng cấp, phải đọc đúng loại cảnh báo thay vì xem mọi cảnh báo là một lỗi giống nhau.  
> **Mốc thông tin:** 29/11/2026. Các ví dụ gắn với **JDK 24** mô tả cách phân tích mã cần tương thích bản đó; khi xây dựng ứng dụng mới, dùng tài liệu và bộ công cụ của **JDK thực tế triển khai** (JDK 25+ đã chuẩn hóa một số preview của JDK 24). Không coi cấu hình tạm thời ở phiên bản cũ là giải pháp lâu dài.

## 1. Một cảnh báo của Java đang nói điều gì?

`javac` là trình biên dịch Java. Khi phát hiện mã hợp lệ nhưng có rủi ro về tính tương thích, khả năng bảo trì hoặc an toàn, nó có thể phát **warning**. Thông thường, cảnh báo không ngăn tạo `.class` nếu quá trình biên dịch không gặp lỗi; cấu hình `-Werror` có thể yêu cầu biên dịch thất bại khi có cảnh báo. Cần phân biệt ba mức:

| Dạng thông báo | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `Note: ... Recompile with -Xlint:...` | Trình biên dịch thông báo ngắn về nhóm vấn đề có thể xem chi tiết. | Biên dịch lại với đúng khóa `-Xlint` để biết vị trí và API. |
| `warning: [key] ...` | Mã vẫn có thể biên dịch, nhưng xuất hiện vấn đề thuộc nhóm `key`. | Đọc vị trí, nguồn cảnh báo, tính năng/API liên quan và mức ảnh hưởng. |
| `error: ...` | Điều kiện biên dịch không hợp lệ: ví dụ dùng preview khi chưa bật, truy cập package không được export hoặc gọi API không có ở bản đích. | Sửa mã hoặc cấu hình hợp lệ; `-Xlint` không biến lỗi thành mã có thể chạy. |
| `WARNING: ...` trên `java` khi ứng dụng chạy | Cảnh báo do runtime/JVM, thường liên quan native access, `sun.misc.Unsafe` hoặc cơ chế đang bị hạn chế. | Kiểm tra cấu hình runtime và ngăn phụ thuộc vào API không được hỗ trợ; `javac -Xlint` không thay thế kiểm thử chạy thật. |

Thông báo biên dịch thường có dạng sau (nội dung và số dòng thay đổi theo phiên bản JDK):

```text
Example.java:12: warning: [deprecation] oldCall() in Api has been deprecated
        Api.oldCall();
           ^
1 warning
```

Đọc theo thứ tự: **file/dòng** gây ra chẩn đoán → **`[deprecation]`** là nhóm lint → **API cụ thể** và nguyên nhân → **đường di chuyển** sang API được hỗ trợ. Khi lỗi bắt nguồn từ thư viện bên thứ ba, cần xác định ai sở hữu dòng mã hoặc artifact đó trước khi sửa.

## 2. Cách bật và kiểm soát `-Xlint`

Chạy các lệnh sau bằng JDK đã chọn cho dự án:

```bash
java --version
javac --version
javac --help-lint
```

`--help-lint` hiển thị các khóa lint mà **đúng phiên bản `javac` hiện tại** hỗ trợ. Điều này quan trọng khi CI, IDE và máy lập trình viên có JDK khác nhau.

| Lệnh | Tác dụng |
|---|---|
| `javac Example.java` | Biên dịch với cảnh báo mặc định; có nhóm cảnh báo chỉ được thông báo tóm tắt. |
| `javac -Xlint Example.java` | Bật toàn bộ các cảnh báo lint được khuyến nghị trong JDK đang dùng. |
| `javac -Xlint:all Example.java` | Cách khai báo rõ toàn bộ nhóm lint; thường dùng khi rà soát chất lượng dự án. |
| `javac -Xlint:deprecation,removal,preview Example.java` | Chỉ định những nhóm quan trọng khi nâng JDK. |
| `javac -Xlint:all,-serial Example.java` | Bật toàn bộ trừ nhóm `serial`, có thể hữu ích khi xử lý theo từng đợt; việc tắt nhóm nào cần có lý do cụ thể. |
| `javac -Xdiags:verbose -Xlint:all Example.java` | Hiển thị thông tin chẩn đoán chi tiết hơn để truy nguồn lỗi khó. |
| `javac -Xlint:all -Werror Example.java` | Biến bất kỳ cảnh báo compiler nào còn phát ra thành lỗi build. |

**Chú ý cú pháp:** danh sách khóa được nối bằng dấu phẩy, **không có khoảng trắng** bên trong `-Xlint:deprecation,removal,preview`. Có thể dùng `-Xlint:-deprecation` để tắt riêng một nhóm; đây chỉ là cách điều khiển thông báo, không loại bỏ rủi ro thực tế. Tùy chọn `-deprecation` là cách viết ngắn của `-Xlint:deprecation`.

Đối với mã ổn định tương thích Java 24, biên dịch bằng JDK đủ mới có thể đặt API đích một cách tường minh:

```bash
javac --release 24 -Xlint:all MyService.java
```

`--release 24` kiểm tra cú pháp, bytecode và tập API được cung cấp ở mức release 24, giúp ngăn vô tình dùng API chỉ có ở bản mới hơn. Đây là công cụ kiểm tra **biên dịch**, không thay cho chạy thử trên JVM/bản phân phối đích. Khi sản phẩm chuyển sang Java 25 hoặc 27, đổi `--release` theo baseline thật và kiểm thử trên runtime tương ứng.

## 3. Các khóa cảnh báo cần biết khi nâng cấp JDK

| Khóa `-Xlint:<key>` | Cảnh báo thuộc loại nào? | Cách hiểu và xử lý |
|---|---|---|
| `preview` | Dùng cú pháp/API preview của phiên bản đang biên dịch. | Kiểm tra `--enable-preview`, vòng đời JEP, sự thay đổi API ở bản mới và quy định dùng preview trong sản phẩm. |
| `deprecation` | Dùng phần tử có `@Deprecated`, nhưng **chưa** đánh dấu `forRemoval=true`. | Xác định API thay thế, lập kế hoạch di chuyển; không suy ra API sẽ bị xóa ở một ngày cụ thể. |
| `removal` | Dùng API có `@Deprecated(forRemoval=true)`. | Ưu tiên cao hơn vì API có ý định loại bỏ; xem release notes và thời điểm loại bỏ thực tế. |
| `dep-ann` | Có thẻ Javadoc `@deprecated` nhưng thiếu annotation `@Deprecated`. | Sửa khai báo API do mình duy trì; đây **khác** cảnh báo khi gọi một API deprecated. |
| `incubating` | Sử dụng module incubator của JDK. | Xác nhận module có trên JDK chạy thực tế, quản lý `--add-modules` và phiên bản API. |
| `restricted` | Gọi phương thức được đánh dấu restricted, ví dụ các thao tác native access cần kiểm soát. | Rà soát lý do dùng native, quyền module và cảnh báo runtime; không chỉ tắt lint. |
| `module`, `exports`, `opens` | Vấn đề về ranh giới Java Platform Module System (JPMS). | Kiểm tra `module-info.java`, module đọc được, package export/open; không đồng nghĩa có một khóa phát hiện mọi API nội bộ. |
| `unchecked`, `rawtypes` | Chuyển đổi generic không được kiểm tra hoặc dùng raw type. | Sửa type-safety, kiểm thử dữ liệu; đặc biệt hữu ích khi thư viện nâng phiên bản. |
| `options`, `path` | Tùy chọn compiler hoặc đường dẫn classpath/module path có vấn đề. | Sửa lệnh build hoặc môi trường, thường là nợ cấu hình hơn là lỗi nghiệp vụ. |

Ngoài các khóa trên, `javac --help-lint` còn liệt kê các nhóm khác như `processing`, `overrides`, `this-escape` và `serial`. Khi nâng cấp, có thể bắt đầu bằng các khóa liên quan trực tiếp tới migration, sau đó chạy `-Xlint:all` để có bức tranh rộng hơn.

> **Ba ngộ nhận thường gặp:** `-Xlint:preview` **không bật** preview; `-Xlint:deprecation` **không liệt kê riêng** các cảnh báo `forRemoval=true`; và **không tồn tại** khóa chuẩn `-Xlint:internal` để kiểm hết mọi API nội bộ. Để rà soát API nội bộ cần kiểm tra JPMS, classpath và thêm `jdeps`.

## 4. Đọc cảnh báo `preview`: tính năng chưa chốt của JDK đích

### 4.1. Tách quyền sử dụng và chẩn đoán

Một preview feature được phát hành để nhận phản hồi và có thể tiếp tục thay đổi. Để **biên dịch mã dùng preview trên chính JDK 24**, cần `--enable-preview` kết hợp với `--release 24` (hoặc `-source 24`). Để **chạy class đã biên dịch bằng preview**, dùng `java --enable-preview` trên JVM tương thích **cùng phiên bản**:

```bash
# Chỉ dùng JDK 24 để thực hành preview JDK 24
javac --enable-preview --release 24 -Xlint:preview Preview24.java
java --enable-preview Preview24
```

**Ví dụ `Preview24.java`:** `ScopedValue` là *Fourth Preview* ở JDK 24 và đã trở thành **API chuẩn trong JDK 25** (JEP 506). Vì vậy ví dụ này minh họa cách đọc warning ở JDK 24 nhưng cũng chỉ ra đường nâng cấp còn hữu ích hiện nay.

```java
public class Preview24 {
    private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .run(() -> System.out.println(REQUEST_ID.get()));
    }
}
```

Với JDK 24, `-Xlint:preview` giúp hiển thị nơi tham chiếu API preview thay vì chỉ thấy dòng `Note: ... uses preview features`. Một số chẩn đoán có thể là cảnh báo hoặc thông báo của compiler tùy cách tính năng được sử dụng. Nếu bỏ `--enable-preview` trong khi mã thực sự dùng preview, có thể gặp **compile error** thay vì warning.

**Điểm cập nhật:** Trên **JDK 25+**, `ScopedValue` đã chuẩn; mã dùng API chuẩn không cần bật preview chỉ vì `ScopedValue`. Ngược lại, **Structured Concurrency** và **Primitive Types in Patterns/`switch`** vẫn ở vòng preview trong JDK 27, nên khi thử chúng trên JDK 27 phải dùng **cú pháp/API JDK 27**, không sao chép ví dụ preview từ JDK 24. `--enable-preview` chỉ cho phép preview của **release hiện tại của compiler**, không phải cờ cho phép mọi preview cũ.

### 4.2. Một ví dụ điển hình với incubator

`Stream Gatherers` và `Class-File API` **đã chuẩn từ JDK 24**, không cần preview flag. `Vector API` thì khác: ở JDK 24 nó thuộc module incubator `jdk.incubator.vector`, và vẫn đang incubating ở JDK 27.

```bash
# Với mã VectorDemo.java có import jdk.incubator.vector.*
javac --add-modules jdk.incubator.vector -Xlint:incubating VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

`--add-modules` đưa module incubator vào phạm vi biên dịch/chạy; `-Xlint:incubating` giúp nhận diện phụ thuộc chưa ổn định. Không lấy `--enable-preview` thay cho `--add-modules`: hai cơ chế phục vụ mục đích khác nhau.

## 5. Đọc cảnh báo `deprecation` và `removal`

### 5.1. Hai mức nguy cơ khác nhau

Annotation `@Deprecated` hỗ trợ các thuộc tính:

- `since`: phiên bản mà tác giả khai báo phần tử được deprecated. Ví dụ `since="24"` là metadata, **không phải** ngày tự động xóa API.
- `forRemoval=false` (mặc định): API không được khuyến nghị dùng mới, nhưng chưa công bố ý định loại bỏ bằng annotation này.
- `forRemoval=true`: API được đánh dấu **deprecated for removal**; vẫn phải kiểm tra phiên bản cụ thể để biết nó đã bị xóa hay chưa.

`javac -Xlint:removal` được **bật mặc định** trong JDK 24. Do đó có thể thấy cảnh báo removal ngay cả khi chưa thêm `-Xlint`; deprecation thông thường thường chỉ hiện một ghi chú tóm tắt nếu không bật `-Xlint:deprecation`.

### 5.2. Ví dụ tái tạo được bằng API tự định nghĩa

Tạo file `DeprecationDemo.java`:

```java
class AccountApi {
    @Deprecated(since = "24")
    static String oldLabel() {
        return "old";
    }

    @Deprecated(since = "24", forRemoval = true)
    static String retiringLabel() {
        return "retiring";
    }

    static String label() {
        return "current";
    }
}

public class DeprecationDemo {
    public static void main(String[] args) {
        System.out.println(AccountApi.oldLabel());
        System.out.println(AccountApi.retiringLabel());
    }
}
```

Biên dịch:

```bash
javac -Xlint:deprecation,removal DeprecationDemo.java
```

Kết quả mẫu, đã rút gọn:

```text
DeprecationDemo.java:...: warning: [deprecation] oldLabel() in AccountApi has been deprecated
DeprecationDemo.java:...: warning: [removal] retiringLabel() in AccountApi has been deprecated and marked for removal
2 warnings
```

Cách xử lý trong ví dụ là thay các lời gọi cũ bằng `AccountApi.label()`, rồi biên dịch lại. Trong dự án thật, xem API documentation, mục `@deprecated` hoặc release notes để biết **giải pháp thay thế có tương đương hành vi hay không**; không đổi máy móc khi liên quan serialization, security hoặc cấu trúc dữ liệu.

**Không đồng nhất deprecated với đã xóa:** một API có thể còn hoạt động nhiều release sau khi được đánh dấu deprecated; ngược lại, sau khi đã **removed**, không thể dùng `-Xlint:-removal` để khôi phục class/method không còn tồn tại.

### 5.3. Có nên dùng `@SuppressWarnings`?

Nếu đang duy trì một adapter chuyển tiếp với hạn di chuyển và đã kiểm thử, có thể giới hạn suppression vào một method:

```java
class LegacyBridge {
    @SuppressWarnings("deprecation")
    static String readOldFormat() {
        return AccountApi.oldLabel();
    }
}
```

Ví dụ này chỉ tắt warning `deprecation` tại vùng mã được annotation. `removal` là **nhóm riêng**, có thể dùng `@SuppressWarnings("removal")` nhưng chỉ sau khi có giải trình chặt chẽ. Suppression không cải thiện API, không làm chương trình tương thích với bản JDK đã xóa phần tử, và không ngăn cảnh báo JVM khi chạy. Khi làm việc với vendor/JDK mới, nên xem lại danh mục các khóa hợp lệ bằng `javac --help-lint`.

## 6. API nội bộ: vì sao chỉ `-Xlint` là chưa đủ?

### 6.1. Phân biệt API chuẩn, API JDK công khai và API nội bộ

Ví dụ có **API chuẩn** `java.lang.classfile` (Class-File API chuẩn từ JDK 24), **API JDK công khai được tài liệu hóa** ngoài đặc tả Java SE và **API nội bộ không cam kết tương thích** như một số package `jdk.internal.*` hoặc `sun.*`. Không xác định API nội bộ chỉ bằng tiền tố `com.sun`: phải xét **module nào export package, tài liệu API và cam kết hỗ trợ**.

Mã minh họa **không nên đưa vào sản phẩm**:

```java
// InternalDemo.java — ví dụ chỉ để quan sát lỗi JPMS
import sun.security.x509.X500Name;

public class InternalDemo {
    X500Name internalCertificateName;
}
```

```bash
javac --release 24 -Xlint:all InternalDemo.java
```

Ở JDK có JPMS như JDK 24, trường hợp này thường bị từ chối với dạng `package sun.security.x509 is not visible` vì module `java.base` **không export** package đó cho mã ứng dụng. Đây là **lỗi truy cập module**, không phải warning `[deprecation]` mà bật thêm lint là sửa được.

Tùy chọn `--add-exports java.base/sun.security.x509=ALL-UNNAMED` có thể được dùng khi **chẩn đoán phụ thuộc mã cũ**, nhưng nó mở tạm ranh giới đóng gói, không biến package thành API ổn định. Ngoài ra, khi dùng `--release` cho JDK có module system, `javac` không cho dùng `--add-exports` để mở thêm các package hệ thống. **Ưu tiên API công khai** như `java.security.cert` đối với chứng thư X.509.

Tương tự, không nên phụ thuộc vào `com.sun.tools.javac.*` để phân tích cú pháp hoặc bytecode: các package triển khai javac này là nội bộ. Dùng Java Compiler API (`javax.tools`) hoặc Class-File API (`java.lang.classfile`) tùy nhu cầu.

### 6.2. Dùng `jdeps` để phát hiện liên kết tới JDK internals

`jdeps` phân tích **bytecode đã biên dịch**. Sau khi có artifact:

```bash
# Ví dụ: kiểm tra một JAR ứng dụng đã xây dựng
jdeps --jdk-internals application.jar
```

Với JAR đa phiên bản (multi-release), chọn phiên bản class cần kiểm tra:

```bash
jdeps --multi-release 24 --jdk-internals application.jar
```

Kết quả có thể chỉ ra tên class phụ thuộc vào JDK internal API và hướng dẫn thay thế được biết. Nếu có thư viện bên thứ ba, cung cấp classpath/module path cần thiết để phân giải phụ thuộc. `jdeps` không thấy toàn bộ truy cập bằng reflection theo chuỗi, code sinh động, native code hoặc mọi đường đi runtime; do đó **không có kết quả** không đồng nghĩa ứng dụng hoàn toàn không dùng internals.

`jdeprscan` bổ sung góc nhìn khác: tìm sử dụng **Java SE APIs đã deprecated** từ các class/JAR:

```bash
jdeprscan application.jar
jdeprscan --for-removal application.jar
```

`jdeprscan` chỉ bao phủ deprecated API do **Java SE** định nghĩa và cần classpath đủ để phân tích; nó **không kiểm** mọi deprecation của thư viện bên thứ ba và không thay `jdeps --jdk-internals`. Muốn xem cảnh báo từ các API do chính thư viện bên thứ ba gắn `@Deprecated`, biên dịch nguồn tương ứng với `-Xlint:deprecation,removal`.

### 6.3. Phân biệt cảnh báo của `javac` và `java`

Trong JDK 24 có hai thay đổi dễ bị nhận lầm là cùng một cảnh báo lint:

| Nguồn | Hiện tượng | Công cụ đọc/khắc phục |
|---|---|---|
| **JEP 498 — `sun.misc.Unsafe`** | Khi ứng dụng **gọi các phương thức truy cập bộ nhớ liên quan**, JVM phát warning runtime (mặc định ở JDK 24), vì các phương thức không được hỗ trợ này đã được đánh dấu để loại bỏ. | Dùng kiểm thử runtime, `jdeps`, theo dõi thư viện phụ thuộc; dần thay bằng `VarHandle` hoặc Foreign Function & Memory API khi tương ứng. |
| **JEP 472 — JNI/FFM native access** | Việc tải/link native library hoặc gọi phương thức restricted có thể tạo cảnh báo runtime theo module chưa được cấp quyền. | Rà soát JNI/FFM; chỉ cấp `--enable-native-access` cho module cần thiết và kiểm thử theo chính sách của JDK hiện dùng. |
| **`-Xlint:restricted`** | Chẩn đoán **lúc biên dịch** về việc gọi restricted methods. | Xem API/caller cụ thể và thiết kế tích hợp native, sau đó vẫn phải kiểm tra log runtime. |

Ở **JDK 24–27**, `--illegal-native-access=warn` vẫn là chế độ mặc định cho native access chưa được cho phép; tương lai mặc định có thể chuyển sang `deny`. Có thể chủ động thử môi trường kiểm thử với:

```bash
# Thử kiểm tra khả năng tương thích trước khi chế độ deny thành mặc định
java --illegal-native-access=deny -jar application.jar
```

Nếu ứng dụng thực sự cần JNI/FFM, cấp quyền có chọn lọc bằng `--enable-native-access=ten.module` (thay `ten.module` bằng module thật) và lập tài liệu yêu cầu vận hành. Với ứng dụng thuần classpath, `ALL-UNNAMED` tồn tại nhưng mở quyền rộng cho tất cả mã không đặt tên module; nên cân nhắc di chuyển thư viện cần native access sang module path để giới hạn phạm vi. **Không dùng cờ tắt warning như một giải pháp di chuyển API nội bộ.**

## 7. Kết hợp lint với kiểm thử khi nâng cấp Java 24

### 7.1. Quy trình kiểm tra theo từng vòng

1. **Xác nhận công cụ**: ghi lại `java --version`, `javac --version`, vendor và phiên bản JDK trong CI/IDE. Với ứng dụng mới, chọn bản JDK còn được nhà cung cấp hỗ trợ; Java 24 là một mốc phát hành **non-LTS**, không nên giữ JDK đã hết bản vá chỉ để chạy preview cũ.
2. **Phân loại nguồn**: mã chính, mã sinh tự động, annotation processor, bytecode instrumentation, thư viện JAR và native dependency. Không gán tất cả cảnh báo của dependency cho đội phát triển ứng dụng.
3. **Bật lint có mục tiêu**: khởi đầu với `preview,deprecation,removal,incubating,restricted,unchecked`; chạy `-Xlint:all` để biết thêm nợ kỹ thuật khác.
4. **Đánh giá mức độ ưu tiên**: lỗi compile và API đã bị xóa → xử lý trước; `removal`/internal/restricted → ưu tiên cao; preview/incubator → quyết định chấp nhận rủi ro theo phiên bản; deprecation thông thường → có lộ trình.
5. **Kiểm tra binary artifacts**: chạy `jdeps --jdk-internals`, `jdeprscan` trên JAR và kiểm tra dependency tree ở công cụ build; cảnh báo có thể tới từ bytecode bên ngoài mã nguồn của mình.
6. **Chạy trên JDK đích**: test nghiệp vụ, migration, serialization, native access, log stderr và cả khả năng khởi động. Lint không thay được kiểm tra thời gian chạy.
7. **Bảo vệ nâng cấp**: thêm compiler flags vào cấu hình Maven/Gradle hoặc CI chung, ghi nhận baseline warnings; chỉ dùng `-Werror` khi đội ngũ kiểm soát được các cảnh báo có liên quan và đã có chính sách xử lý.

### 7.2. Chính sách build tham khảo

Dành cho source **chỉ dùng API đã chuẩn hóa** và có baseline Java 24:

```bash
javac --release 24 -Xlint:deprecation,removal,preview,incubating,restricted,unchecked MyService.java
```

Nếu đã dọn sạch cảnh báo và cần chặn hồi quy:

```bash
javac --release 24 -Xlint:all -Werror MyService.java
```

Hai lệnh trên minh họa **mức API Java 24**, dùng cho chương trình thực tế có file `MyService.java`. Khi biên dịch trên JDK 25/26/27, `--release 24` chỉ hỗ trợ **mã chuẩn của Java 24**; không dùng nó để kích hoạt preview cũ. Dự án triển khai JDK 25+ nên lựa chọn `--release 25` hoặc mức thực sự cần hỗ trợ thay vì cố định 24.

Với mã đang nghiên cứu một preview **trên JDK 24**, sử dụng lệnh riêng:

```bash
javac --enable-preview --release 24 -Xlint:preview Preview24.java
```

Không tùy tiện đưa `-Werror` vào nhánh thử nghiệm preview nếu chính sách chưa xác định cách xử lý warning preview. Không bỏ mọi cảnh báo chỉ để “build xanh” vì sẽ che mất nợ tương thích.

### 7.3. Bảng chẩn đoán nhanh

| Thông báo gặp phải | Điều cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| `Note: Recompile with -Xlint:preview for details` | JDK nào biên dịch? JEP ở JDK đó là preview hay đã chuẩn? | Bật `-Xlint:preview` để xác định vị trí; nếu preview cần `--enable-preview` và cùng release, hoặc nâng sang API chuẩn khi có. |
| `[deprecation]` | Tác giả API khuyến nghị thay bằng gì? Có `forRemoval` không? | Di chuyển dần, kiểm thử hành vi; có thể tạm giới hạn suppression nếu được quản lý. |
| `[removal]` | Release notes xác nhận API bị loại bỏ ở bản nào? | Ưu tiên loại bỏ trước khi chuyển runtime; không dựa vào suppression. |
| `[incubating]` | Module và API còn tồn tại ở JDK đích? | Kiểm tra `--add-modules`, API version, viết adapter/tách phần thử nghiệm. |
| `[restricted]` hoặc `WARNING: A restricted method...` | Đây là warning compiler hay runtime? Module nào gọi native? | Kiểm tra log chạy, giới hạn native access và thư viện phụ thuộc. |
| `package ... is not visible` | Package thuộc module nào? Có được export không? | Ưu tiên API chuẩn/công khai; không cố mở internal package trong production. |
| `internal proprietary API` | Có đang dùng `sun.*`/API triển khai chưa được hỗ trợ? | Quét `jdeps --jdk-internals`, tìm API thay thế và cập nhật dependency. |
| Cảnh báo `sun.misc.Unsafe` chỉ xuất hiện khi chạy | Đường code/library nào gọi memory-access methods? | Kiểm thử runtime và cập nhật library; áp dụng `VarHandle` hoặc FFM API nếu phù hợp. |
| `-Werror` làm CI thất bại | Những cảnh báo nào mới xuất hiện? Lint baseline có đổi? | Đọc toàn bộ warning, sửa nguyên nhân hoặc điều chỉnh chính sách có lý do; đừng tắt toàn bộ lint. |

## 8. Bài thực hành tự kiểm tra

**Bài 1 — Đọc deprecation và removal:** Tạo `DeprecationDemo.java` ở mục 5, biên dịch với `javac -Xlint:deprecation,removal`, ghi nhận mỗi warning chỉ tới method nào. Đổi lời gọi sang `AccountApi.label()` và kiểm tra cảnh báo biến mất.

**Bài 2 — Phân biệt preview với incubator:** Trên môi trường JDK 24 độc lập, thử `Preview24.java` với `--enable-preview --release 24 -Xlint:preview`. Trên JDK 25+, biên dịch lại ví dụ Scoped Values như API chuẩn; đối chiếu với yêu cầu `--add-modules` riêng của Vector API. Không chạy binary preview của JDK 24 trên JDK khác rồi coi kết quả là bằng chứng tương thích.

**Bài 3 — Tìm JDK internals:** Chạy `jdeps --jdk-internals` trên một JAR do dự án sở hữu, đối chiếu với `jdeprscan --for-removal`. Giải thích vì sao hai lệnh trả các nhóm rủi ro khác nhau và vì sao kết quả âm tính vẫn cần kiểm thử reflection/native.

**Bài 4 — Nâng chất lượng CI:** Chọn các khóa lint phù hợp, lập bảng `file/owner/khóa cảnh báo/giải pháp/JDK mục tiêu`, sửa những vấn đề có thể kiểm chứng và chỉ sau đó thử `-Werror`. Chú ý thử nghiệm runtime để bắt cảnh báo JNI và `sun.misc.Unsafe` ngoài phạm vi `javac`.

## 9. Ghi nhớ để áp dụng trên JDK hiện nay

Một quy tắc thực hành hiệu quả là **xác định nguồn cảnh báo trước khi quyết định cách sửa**:

- **`preview` / `incubating`:** tính năng chưa chốt; cần chọn đúng JDK, đúng flag và theo dõi trạng thái JEP. Không bật preview cho Stream Gatherers hoặc Class-File API vì chúng đã chuẩn từ Java 24.
- **`deprecation` / `removal`:** tín hiệu về vòng đời API; phải ưu tiên di chuyển từ API có kế hoạch loại bỏ, nhưng không nhầm `forRemoval=true` với việc đã bị xóa.
- **API nội bộ và restricted/native:** là vấn đề tương thích và tính toàn vẹn ở cả thời điểm biên dịch lẫn chạy. Kết hợp `javac`, `jdeps`, `jdeprscan` và bài test runtime, tránh lệ thuộc mã nội bộ đã lỗi thời.

Những cảnh báo này còn đặc biệt hữu ích khi nâng cấp các dịch vụ Java 24 có sử dụng virtual threads, AOT, thư viện bytecode, Stream Gatherers hoặc các thuật toán mật mã hậu lượng tử: warning cho biết **nơi có rủi ro về API/cấu hình**, còn sự đúng đắn nghiệp vụ, hiệu năng và bảo mật vẫn phải được xác minh bằng kiểm thử chuyên biệt.

## 10. Tài liệu chính thức

1. [Oracle JDK 24 — The `javac` Command: `-Xlint`, `--help-lint`, `--release`, `-Werror`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html).
2. [Oracle JDK 27 — The `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — đối chiếu danh mục lint trên JDK mới.
3. [Oracle JDK 24 — Notifications and Warnings](https://docs.oracle.com/en/java/javase/24/core/notifications-and-warnings.html) — tách deprecation với removal.
4. [Oracle JDK 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html).
5. [Oracle JDK 27 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html).
6. [Oracle JDK 24 — The `jdeps` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — `--jdk-internals`.
7. [Oracle JDK 24 — The `jdeprscan` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html).
8. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JEP 472 và JEP 498.
9. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) và [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).
10. [OpenJDK — JDK 24](https://openjdk.org/projects/jdk/24/), [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [JEP 489 — Vector API](https://openjdk.org/jeps/489), [JEP 498 — Unsafe warnings](https://openjdk.org/jeps/498).

> **Giới hạn kiểm chứng:** Các lệnh ví dụ cần chạy với JDK, project và dependency đúng theo tình huống. Nội dung giải thích trạng thái từng tính năng tại JDK 24 để phục vụ nâng cấp nhưng ưu tiên API và hành vi còn hợp lệ đến tháng 11/2026; tài liệu JDK đích luôn là nguồn quyết định cho cờ dòng lệnh và tương thích.
