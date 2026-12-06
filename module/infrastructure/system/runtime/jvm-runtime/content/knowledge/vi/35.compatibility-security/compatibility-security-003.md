# Phân biệt tính năng chính thức, preview, experimental và API nội bộ

Không phải mọi thứ có thể biên dịch hoặc chạy được trên một JDK đều có cùng mức hỗ trợ và cam kết tương thích. Một API được chuẩn hóa trong Java SE có hợp đồng khác với API chỉ được một JDK vendor cung cấp; preview feature được phát hành để lấy phản hồi và có thể thay đổi; incubator module là nơi thử nghiệm API/module; experimental VM option có thể thay đổi theo implementation; còn API nội bộ không có cam kết tương thích dành cho ứng dụng.

Khi một ứng dụng JVM phụ thuộc nhầm vào tính năng chưa ổn định, việc nâng JDK có thể làm build thất bại, thay đổi hành vi hoặc khiến ứng dụng không khởi động. Bài học này cung cấp cách nhận diện từng nhóm, cách bật preview/incubator/diagnostic options, cách phát hiện phụ thuộc nội bộ và quy trình đánh giá trước khi đưa một tính năng vào production.

## 1. Vì sao phải phân biệt mức hỗ trợ?

JDK chứa nhiều lớp thành phần: Java language, Java SE APIs, JVM implementation, tools, vendor extensions và các module phục vụ phát triển/runtime. Chúng không được quản lý theo một chính sách vòng đời duy nhất.

Ví dụ:

- `java.util.concurrent.ExecutorService` là API Java SE đã được chuẩn hóa.
- Một language feature được phát hành ở trạng thái preview cần bật rõ ràng khi compile và run; cú pháp hoặc semantics có thể thay đổi trước khi final.
- `jdk.incubator.vector` là incubator module; API có thể thay đổi hoặc bị loại bỏ qua các JDK release.
- Một HotSpot `-XX` experimental flag là option của implementation; nó không phải Java API chuẩn.
- `jdk.internal.misc.Unsafe` hoặc một package `sun.*` không phải API ứng dụng nên dựa vào như một hợp đồng ổn định.

Nếu không phân biệt, team có thể:

- Dùng preview feature trong production mà quên `--enable-preview` ở runtime.
- Dùng incubator module nhưng không khai báo module hoặc không kiểm tra version compatibility.
- Dựa vào experimental flag chỉ tồn tại ở một build cụ thể.
- Gọi internal API và gặp `IllegalAccessError`, `InaccessibleObjectException` hoặc lỗi khi nâng JDK.
- Hiểu nhầm “public” hoặc “có trong Javadoc” thành “thuộc Java SE và được mọi JDK hỗ trợ giống nhau”.

## 2. Bản đồ các mức hỗ trợ

| Nhóm | Ý nghĩa | Cam kết tương thích | Cách nhận diện |
|---|---|---|---|
| Java SE standard API / language feature chính thức | Thành phần được định nghĩa trong Java SE specification hoặc JLS/JVMS tương ứng. | Có hợp đồng chuẩn và chính sách tương thích của nền tảng; vẫn có thể deprecated hoặc thay đổi theo quy trình chuẩn. | Java SE API Specification, JLS, JVMS và tài liệu release. |
| JDK-specific supported API | API được JDK/vendor công bố và hỗ trợ nhưng không nhất thiết thuộc Java SE. | Theo tài liệu và policy của JDK/vendor; không mặc định portable sang vendor khác. | JDK API docs, module docs và vendor support policy. |
| Preview feature | Tính năng ngôn ngữ/VM/API được phát hành ở trạng thái preview để lấy phản hồi trước khi hoàn thiện. | Có thể thay đổi hoặc bị rút; thường phải bật rõ ràng và chỉ dùng với JDK release tương ứng. | JEP có trạng thái Preview, compiler/runtime yêu cầu `--enable-preview`. |
| Incubator module | Module/API thử nghiệm được đưa vào JDK để thu thập phản hồi và phát triển. | API/module có thể thay đổi hoặc bị loại bỏ; không có cùng cam kết như Java SE API. | Tên module thường có prefix `jdk.incubator`; JEP incubator và module docs. |
| Experimental VM option | Cờ điều khiển một phần implementation/runtime, thường chưa ổn định. | Phụ thuộc JVM implementation/build; có thể đổi hoặc biến mất mà không theo Java SE compatibility contract. | `-XX` flag, `PrintFlagsFinal`, `UnlockExperimentalVMOptions`. |
| Diagnostic VM option | Cờ phục vụ quan sát, phân tích hoặc debug VM. | Thường là công cụ chẩn đoán của implementation; không nên coi là ứng dụng contract. | `UnlockDiagnosticVMOptions`, tài liệu HotSpot diagnostics. |
| Internal API | Package/class/member không phải API công khai được hỗ trợ cho ứng dụng. | Không có cam kết tương thích ứng dụng; có thể bị encapsulate, đổi hoặc xóa. | `sun.*`, `jdk.internal.*` và package nội bộ/vendor-specific. |
| Deprecated API | API vẫn tồn tại nhưng được đánh dấu không còn khuyến nghị. | Có thể còn dùng được hiện tại; mức rủi ro phụ thuộc `forRemoval`, release notes và policy. | `@Deprecated`, Javadoc `since`/`forRemoval`, `jdeprscan`. |

Các nhóm này không hoàn toàn loại trừ nhau theo mọi khía cạnh. Một API có thể là JDK-specific và đồng thời deprecated; một preview feature có thể là language feature hoặc API; một VM option có thể vừa diagnostic vừa experimental tùy implementation. Hãy đọc tài liệu cụ thể thay vì suy luận chỉ từ tên.

## 3. API chính thức: Java SE và JDK-specific

### 3.1 Java SE API

Java SE API là phần API được định nghĩa bởi Java Platform, Standard Edition. Các hợp đồng liên quan nằm trong Java SE API Specification, Java Language Specification (JLS) và Java Virtual Machine Specification (JVMS). Ví dụ:

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class StandardApiExample {
    public static CompletableFuture<List<String>> load() {
        return CompletableFuture.completedFuture(
                List.of(Instant.now().toString()));
    }
}
```

Các API trên thuộc Java SE và có hợp đồng được chuẩn hóa. Điều đó hỗ trợ portability giữa các implementation tương thích Java SE, nhưng không có nghĩa mọi API đều bất biến mãi mãi. API có thể được mở rộng, deprecated hoặc thay đổi theo quy trình tương thích của nền tảng.

### 3.2 JDK-specific supported API

JDK có thể cung cấp API được tài liệu hóa nhưng không nằm trong Java SE specification. Một số API phục vụ quản trị, monitoring hoặc tích hợp đặc thù của JDK. Chúng có thể rất hữu ích, nhưng ứng dụng cần chấp nhận rằng portability phụ thuộc vendor/distribution và release.

Ví dụ, một số API trong `com.sun.management` được JDK documentation công bố để cung cấp thông tin quản trị/monitoring. Không nên kết luận toàn bộ namespace `com.sun.*` là internal, cũng không nên kết luận mọi class `com.sun.*` đều là API chuẩn. Kiểm tra Javadoc và module exports của đúng JDK.

### 3.3 “Public” không đồng nghĩa “Java SE standard”

Một class có modifier `public` chỉ nói về access modifier trong Java language. Nó không tự chứng minh class thuộc Java SE API hoặc được nhiều vendor cam kết hỗ trợ.

Tương tự:

- Package nằm trong module được export không nhất thiết thuộc Java SE.
- Có Javadoc không đồng nghĩa có Java SE specification contract.
- Có thể import/compile không chứng minh API sẽ tồn tại ở JDK kế tiếp.
- API chạy được trên một vendor không chứng minh vendor khác có cùng implementation.

Khi đánh giá dependency, cần xác định API thuộc Java SE, JDK-specific supported API hay internal API.

### 3.4 Xác minh API có thuộc Java SE không

Các bước thực tế:

1. Tra Java SE API Specification của release mục tiêu.
2. Kiểm tra package/class trong module documentation và module graph.
3. Đọc Javadoc: API status, deprecation, incubator/preview note và vendor-specific caveat.
4. Kiểm tra JEP nếu API được đưa vào qua một feature process.
5. Build với `javac --release N` để giới hạn compile-time API surface về Java SE release mục tiêu.

`--release` là một hàng rào compile-time hữu ích cho Java SE API compatibility. Nó không tự phát hiện mọi dependency reflection, JNI, service loading hoặc runtime flag ngoài Java SE.

## 4. Preview features

### 4.1 Preview là gì?

Preview feature là một language feature, JVM feature hoặc API được phát hành trong một JDK release để cộng đồng thử nghiệm và gửi phản hồi trước khi tính năng được hoàn thiện. Preview cho phép người dùng đánh giá thiết kế thực tế nhưng báo hiệu rằng hợp đồng chưa phải final.

Một preview feature có thể:

- Thay đổi syntax hoặc semantics ở release kế tiếp.
- Thay đổi API shape, method signature hoặc behavior.
- Được preview lại với thay đổi đáng kể.
- Trở thành feature chính thức (final).
- Không được tiếp tục và bị rút khỏi JDK.

Trạng thái cụ thể phải kiểm tra JEP và release notes. Không suy ra một feature vẫn preview chỉ vì từng là preview ở release trước.

### 4.2 Bật preview khi biên dịch và chạy

Ví dụ minh họa với một JDK release `N` đang hỗ trợ preview:

```bash
javac --release N --enable-preview -d out src/com/example/App.java
java --enable-preview -cp out com.example.App
```

Hoặc compile theo JDK hiện tại:

```bash
javac --enable-preview -d out src/com/example/App.java
java --enable-preview -cp out com.example.App
```

`N` là feature release cụ thể của compiler/runtime đang dùng, không phải một chuỗi có thể để nguyên trong command. Preview được gắn với release tương ứng; compiler chỉ cho phép preview của release hiện tại khi dùng `--release` phù hợp. Không biên dịch bằng preview của JDK N rồi giả định chạy trên JDK N+1 sẽ tương thích.

### 4.3 Compile-time và runtime phải cùng release

Một class file dùng preview feature mang dấu hiệu/version metadata để JVM nhận biết preview usage. Runtime cần được bật preview và phải là release phù hợp. Nếu quên `--enable-preview` khi chạy, JVM có thể từ chối class file với thông báo yêu cầu bật preview.

Ví dụ pipeline:

```text
JDK N javac --enable-preview
          |
          v
       class files
          |
          v
JDK N java --enable-preview  -> supported preview execution

JDK N+1 java                 -> không được giả định tương thích
```

Đây là lý do preview feature tạo ràng buộc vận hành: cả compile job, test, local development, container entrypoint, production launcher và diagnostic environment đều phải đồng bộ release/flag.

### 4.4 Ví dụ về vòng đời preview

Pattern matching for switch là ví dụ lịch sử của một tính năng được preview trong các JDK trước khi trở thành final ở JDK 21. Cú pháp và semantics được điều chỉnh qua các vòng preview dựa trên phản hồi.

Ví dụ cú pháp ở phiên bản đã final:

```java
static String describe(Object value) {
    return switch (value) {
        case Integer i -> "integer: " + i;
        case String s  -> "string: " + s;
        case null      -> "null";
        default        -> "other";
    };
}
```

Đoạn code trên là cú pháp đã final trong các JDK hỗ trợ pattern matching for switch ở trạng thái chính thức; không cần `--enable-preview` chỉ vì tính năng này từng là preview. Khi đọc một ví dụ từ blog cũ, phải xác định release mà ví dụ được viết và trạng thái feature ở release đang dùng.

### 4.5 Preview API

Một số API cũng có thể được đánh dấu preview. Cần đọc Javadoc và JEP để biết chính xác API nào bị ràng buộc. Đừng tự suy ra từ việc package có tên lạ hoặc một annotation nội bộ. Công cụ compile/runtime và tài liệu release là nguồn xác nhận.

### 4.6 Khi nào dùng preview?

Preview phù hợp khi:

- Team muốn thử nghiệm và đóng góp phản hồi cho thiết kế.
- Có test suite đủ bao phủ để phát hiện thay đổi behavior.
- Có thể nâng cấp compiler/runtime cùng nhau.
- Có khả năng thay thế feature nếu preview bị thay đổi hoặc rút.
- Workload thử nghiệm không tạo rủi ro không kiểm soát cho production.

Không nên đưa preview vào một library công khai có cam kết hỗ trợ nhiều JDK release nếu không có chiến lược versioning rõ ràng. Consumer có thể không bật preview hoặc đang chạy JDK khác.

## 5. Incubator modules

### 5.1 Incubator khác preview

Incubator modules được dùng để thử nghiệm và hoàn thiện API/module. Chúng thường được đặt trong namespace `jdk.incubator.*`, nhưng cần xác minh bằng module documentation và JEP.

Điểm khác biệt khái quát:

| Khía cạnh | Preview feature | Incubator module |
|---|---|---|
| Trọng tâm | Feature ngôn ngữ/VM/API ở trạng thái preview. | API/module đang incubate. |
| Kích hoạt | Thường dùng `--enable-preview` cho release tương ứng. | Thường cần resolve module bằng `--add-modules` hoặc module graph. |
| Ràng buộc release | Preview gắn với release cụ thể. | API/module có thể đổi qua các release; kiểm tra module docs/JEP. |
| Namespace | Không nhất thiết có prefix riêng. | Thường có prefix `jdk.incubator`. |
| Cam kết | Chưa final, có thể thay đổi/rút. | Chưa final, có thể thay đổi/rút. |

Hai trạng thái không nên dùng thay thế nhau. Một incubator module không tự động được bật chỉ bằng `--enable-preview`.

### 5.2 Ví dụ Vector API

Vector API là ví dụ về API từng được phát triển dưới dạng incubator module trong JDK. Tên module và trạng thái phải được kiểm tra ở đúng release; ví dụ minh họa dưới đây dùng module name `jdk.incubator.vector` ở các release có cung cấp module đó.

Compile và run trên classpath:

```bash
javac --add-modules jdk.incubator.vector -d out src/com/example/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out com.example.VectorDemo
```

Nếu dùng `module-info.java`, module ứng dụng có thể khai báo dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Sau đó compile/run với module path phù hợp. Tùy JDK release, compiler/runtime có thể phát warning rằng module đang incubate. Warning đó là tín hiệu cần ghi nhận trong build và production readiness review.

### 5.3 Xem module có tồn tại không

```bash
java --list-modules | grep incubator
java --describe-module jdk.incubator.vector
```

Trên Windows PowerShell có thể dùng:

```powershell
java --list-modules | Select-String incubator
java --describe-module jdk.incubator.vector
```

Nếu module không có trong runtime image, kiểm tra JDK distribution và việc tạo custom runtime bằng `jlink`. Module có thể không được đưa vào image nếu build pipeline loại nó.

### 5.4 Quản lý dependency incubator

Nếu ứng dụng dùng incubator module:

- Pin JDK release/build và kiểm tra trạng thái module ở mỗi lần nâng cấp.
- Ghi rõ compile/runtime module flags hoặc module descriptor.
- Đặt dependency sau abstraction layer để giảm phạm vi ảnh hưởng.
- Có adapter hoặc implementation thay thế nếu API đổi.
- Chạy compatibility tests với candidate JDK trước rollout.
- Theo dõi JEP để biết kế hoạch promote, thay đổi hoặc remove.

Không expose incubator types trực tiếp trong public API của library nếu consumer không thể kiểm soát JDK release.

## 6. Experimental và diagnostic VM options

### 6.1 VM options không phải Java APIs

HotSpot cung cấp nhiều option `-XX:` để cấu hình GC, JIT, memory, diagnostics và implementation. Một số option là product options được hỗ trợ rộng; một số là diagnostic hoặc experimental. Các option này điều khiển implementation và không thuộc Java SE API contract.

Không nên coi một `-XX` flag xuất hiện trong blog, benchmark script hoặc `PrintFlagsFinal` là một phần API ổn định. Hãy kiểm tra đúng JDK/vendor và ghi rõ option classification/support.

### 6.2 Experimental options

HotSpot có thể yêu cầu mở experimental options bằng:

```bash
-XX:+UnlockExperimentalVMOptions
```

Sau đó mới có thể sử dụng một số experimental flags được build đó hỗ trợ. Ví dụ minh họa cấu trúc command:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+SomeExperimentalOption -jar app.jar
```

`SomeExperimentalOption` chỉ là placeholder, không phải flag thật. Tên, kiểu, giá trị mặc định và khả năng tồn tại của experimental flag phụ thuộc JDK build. Không copy command này vào production mà không xác minh.

### 6.3 Diagnostic options

Một số HotSpot diagnostic options yêu cầu:

```bash
-XX:+UnlockDiagnosticVMOptions
```

Diagnostic options thường hỗ trợ quan sát/kiểm tra implementation. Chúng có thể làm tăng overhead, tạo output lớn hoặc thay đổi behavior đo được. Không bật một tập diagnostic flags chỉ cho candidate mà quên baseline.

### 6.4 Xem flag có tồn tại và giá trị nào đang hiệu lực

```bash
java -XX:+PrintFlagsFinal -version
```

Với process đang chạy:

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
```

Có thể lọc output theo tên flag trong shell. Đọc cả type, value và origin nếu output cung cấp. Một flag có thể không xuất hiện vì build không hỗ trợ, option bị loại, hoặc command cần unlock. Kiểm tra `java -XX:+PrintFlagsFinal -version` trên đúng executable thay vì dùng output của máy khác.

### 6.5 Experimental flag có thể thay đổi nhanh

Một experimental flag có thể:

- Đổi tên hoặc kiểu giá trị.
- Thay đổi default.
- Chuyển thành product option.
- Bị thay thế bằng option khác.
- Bị loại bỏ mà không có compatibility promise như Java SE API.
- Chỉ tồn tại ở một vendor build hoặc platform.

Nếu phải dùng, ghi JDK vendor/build, flag, giá trị hiệu lực, lý do, owner và kế hoạch gỡ bỏ. Không để cờ thử nghiệm trở thành cấu hình vô chủ.

### 6.6 Không nhầm diagnostic flag với supported production interface

`jcmd`, JFR và diagnostic flags rất hữu ích cho vận hành, nhưng command/event availability vẫn có thể phụ thuộc JDK/vendor. Nếu một automation phụ thuộc diagnostic command cụ thể, hãy kiểm thử trên mọi runtime mục tiêu và có fallback. Đừng dùng internal VM flag như một API điều khiển nghiệp vụ.

## 7. API nội bộ của JDK

### 7.1 Internal API là gì?

Internal APIs là các package/class/member dùng cho implementation của JDK hoặc thành phần nội bộ, không được công bố như API ứng dụng ổn định. Những namespace thường cần cảnh giác gồm:

- `sun.*`
- `jdk.internal.*`
- Các package nội bộ khác không được tài liệu hóa như supported API.
- Một số package vendor-specific hoặc implementation-specific.

Không nên đánh giá chỉ bằng prefix. Có namespace `com.sun.*` chứa API được tài liệu hóa; ngược lại một API có thể không ổn định dù tên package trông công khai. Kiểm tra module export, Javadoc, Java SE specification và vendor support policy.

### 7.2 Vì sao internal API hấp dẫn?

Internal APIs đôi khi cung cấp:

- Khả năng low-level không có public equivalent ở thời điểm cũ.
- Hiệu năng hoặc quyền truy cập trực tiếp vào runtime internals.
- Hook cho framework/agent.
- Workaround cho bug hoặc behavior chưa được public API hỗ trợ.

Lợi ích ngắn hạn có thể đi kèm chi phí nâng cấp lớn: implementation có thể đổi, access bị chặn hoặc behavior khác giữa vendor.

### 7.3 Strong encapsulation từ JPMS

Từ Java 9, module system tạo ranh giới module và package exports/opens. JEP 403 tiếp tục strong encapsulation của JDK internals trong JDK 17. Code trước đây truy cập reflection vào JDK internals có thể gặp:

- `IllegalAccessError` khi truy cập type/member không được export.
- `InaccessibleObjectException` khi deep reflection không được package mở.
- Warning hoặc lỗi liên quan module access tùy release và đường truy cập.

Việc code từng chạy trên JDK cũ không chứng minh nó dùng supported API. Encapsulation làm lộ rõ dependency vốn đã mong manh.

### 7.4 `--add-exports` và `--add-opens`

Hai option thường được dùng như workaround tạm thời, nhưng có semantics khác nhau.

**`--add-exports`** mở một package của module nguồn cho module đích truy cập các public types/members trong package đó theo module access rules:

```bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -jar app.jar
```

**`--add-opens`** mở package cho deep reflection ở runtime, cho phép reflective access tới non-public members theo điều kiện liên quan:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
```

`ALL-UNNAMED` áp dụng cho code nằm trong unnamed modules (ví dụ classpath). Trong ứng dụng modular, có thể chỉ định module đích cụ thể thay vì mở cho tất cả.

Các option trên không biến internal API thành API được hỗ trợ. Chúng chỉ nới module boundary cho một launch cụ thể; dependency vẫn có thể hỏng khi implementation thay đổi.

### 7.5 `--illegal-access` không phải giải pháp hiện đại

Option `--illegal-access` từng được dùng trong giai đoạn chuyển tiếp để kiểm soát một số truy cập reflection legacy. Từ JDK 17, strong encapsulation được áp dụng và option này không còn khôi phục hành vi mở rộng như trước. Không dựa vào `--illegal-access=permit` như một cách mở mọi internal package trên JDK hiện đại.

Nếu một ứng dụng cần `--add-opens`, hãy ghi rõ dependency, target module/package, phạm vi, owner và issue thay thế. Mục tiêu là xóa workaround sau khi thư viện được cập nhật.

### 7.6 Internal API và native/unsafe access

Các API low-level như `sun.misc.Unsafe`, `jdk.internal.misc.Unsafe` hoặc internal native hooks không nên được coi là contract ổn định. Một số API có thể có public replacement ở JDK mới, ví dụ VarHandle, Foreign Function & Memory API hoặc các API concurrency/memory chính thức. Hãy chọn replacement theo đúng use case và release mục tiêu.

Không thay một internal API bằng một API khác chỉ vì tên tương tự. So sánh semantics, memory ordering, lifetime, alignment, safety và compatibility.

## 8. Deprecated API không đồng nghĩa preview hay internal

`@Deprecated` đánh dấu API không còn được khuyến nghị. Nó có thể vẫn là public Java SE API hoặc JDK-specific API. Deprecation không tự động có nghĩa API đã bị xóa.

Ví dụ:

```java
@Deprecated(since = "21", forRemoval = true)
public void oldOperation() {
    // legacy behavior
}
```

Các thông tin cần đọc:

- `since`: release bắt đầu deprecated.
- `forRemoval`: có dự kiến loại bỏ hay không theo declaration hiện tại.
- Javadoc replacement: API nào được khuyến nghị.
- Release notes/JEP: lịch sử và thay đổi liên quan.

Deprecated API có thể vẫn hoạt động trong release hiện tại nhưng tạo migration debt. Hãy lập kế hoạch thay thế, kiểm tra behavior tương đương và theo dõi warning ở compile/test.

## 9. Công cụ nhận diện dependency không ổn định

### 9.1 `jdeps --jdk-internals`

`jdeps` phân tích dependency ở mức class/package/module. Để tìm tham chiếu tới JDK internal APIs:

```bash
jdeps --jdk-internals app.jar
```

Kết quả có thể nêu class phụ thuộc, internal API và module liên quan. `jdeps` chủ yếu phân tích dependency tĩnh; nó có thể không phát hiện tên class được tạo từ string, reflection động, JNI lookup hoặc bytecode sinh ở runtime.

### 9.2 `jdeprscan`

Để tìm việc sử dụng deprecated APIs:

```bash
jdeprscan app.jar
```

Có thể chọn release mục tiêu bằng option được tool hỗ trợ:

```bash
jdeprscan --release 21 app.jar
```

Kiểm tra `jdeprscan --help` của JDK đang dùng vì supported releases/options phụ thuộc tool version. Kết quả cần được triage: deprecated API có thể vẫn được hỗ trợ trong runtime hiện tại nhưng cần migration plan.

### 9.3 `javap` và `jar`

`javap` giúp xem class file, bytecode, descriptor và access flags:

```bash
javap -classpath app.jar -p -c com.example.SomeClass
javap -classpath app.jar -v com.example.SomeClass
```

`jar` có thể hiển thị module descriptor:

```bash
jar --describe-module --file app.jar
```

Các công cụ này giúp hiểu artifact thực tế, nhưng không tự xác định toàn bộ contract/support status của mọi dependency.

### 9.4 Kiểm tra compile-time API bằng `--release`

Khi build code hướng tới Java SE release cụ thể:

```bash
javac --release 17 -d out src/com/example/App.java
```

`--release 17` giới hạn language/API/platform target phù hợp với Java SE 17 và tạo class file tương thích release mục tiêu theo compiler support. Nó giúp phát hiện dùng API Java SE mới hơn release target.

Nó không đảm bảo:

- Dependency bên thứ ba không dùng internal APIs.
- Reflection hoặc JNI chỉ truy cập API có trong target.
- Runtime flags tương thích.
- Vendor-specific APIs có trên mọi vendor.
- Behavior giống nhau trên mọi JDK implementation.

### 9.5 Scan dependency graph và source

Kết hợp:

- `jdeps` trên application JAR và dependency JAR.
- `jdeprscan` trên artifact.
- Static analysis/grep cho `sun.`, `jdk.internal.`, `setAccessible`, `MethodHandles`, `Unsafe`, `Class.forName` và native loading.
- Dependency inventory/SBOM để xác định thư viện chịu trách nhiệm.
- Runtime tests để phát hiện reflective/dynamic access không thể thấy qua static scan.

Không dùng grep đơn lẻ làm bằng chứng đầy đủ. Một package name trong comment hoặc string không nhất thiết là dependency; một dynamic class name không xuất hiện trực tiếp trong source lại có thể là dependency thật.

## 10. Tác động tới tương thích

### 10.1 Source compatibility

Source compatibility hỏi source code có biên dịch được bằng compiler/release mới không. Preview syntax, API bị xóa hoặc language changes có thể làm source không compile.

### 10.2 Binary compatibility

Binary compatibility hỏi class files đã biên dịch có link/chạy được với runtime/library mới không. Thay method descriptor, class hierarchy hoặc access có thể gây `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, `IllegalAccessError` hoặc `UnsupportedClassVersionError`.

### 10.3 Behavioral compatibility

Một chương trình có thể compile và link thành công nhưng behavior khác do semantics, default, timing, ordering, exception, charset, locale, security policy hoặc concurrency behavior thay đổi.

### 10.4 Module/reflection compatibility

JPMS encapsulation có thể làm reflection vào package nội bộ thất bại dù source code không thay đổi. `--add-opens` có thể tạm khôi phục access nhưng không giải quyết compatibility dài hạn.

### 10.5 Operational compatibility

Preview runtime flags, incubator module, GC experimental options hoặc diagnostic commands có thể làm startup script, container image và production launcher phụ thuộc release cụ thể. Cần test toàn bộ deployment path, không chỉ unit tests.

### 10.6 Native compatibility

JNI/native library phụ thuộc ABI, OS, architecture và JDK implementation. Việc thay JDK/vendor có thể làm thay đổi native loading, symbol resolution hoặc runtime assumptions. Kiểm thử trên đúng target OS/architecture.

## 11. Quy trình đưa một tính năng chưa final vào thử nghiệm

1. **Xác định loại tính năng:** preview, incubator, experimental flag, diagnostic option hay internal API.
2. **Đọc JEP/tài liệu đúng release:** xác nhận trạng thái, mục tiêu, giới hạn và migration notes.
3. **Xác định phạm vi thử nghiệm:** module/service nào dùng, có public API nào bị ảnh hưởng không.
4. **Pin JDK:** vendor, version, build và architecture.
5. **Bật đúng cơ chế:** `--enable-preview`, `--add-modules`, unlock option hoặc module access tạm thời theo yêu cầu cụ thể.
6. **Tạo adapter boundary:** tránh để type chưa ổn định lan qua public interfaces.
7. **Viết test:** compile, unit, integration, compatibility, serialization và performance tests.
8. **Chạy trên release target:** kiểm tra compiler/runtime flags, container image và launch scripts.
9. **Ghi rủi ro và owner:** người chịu trách nhiệm nâng cấp, thay thế hoặc rollback.
10. **Định kỳ rà soát:** kiểm tra JEP status và release notes mỗi lần nâng JDK.
11. **Loại bỏ trước khi hết nhu cầu:** migrate sang final API hoặc implementation thay thế.

## 12. Chiến lược cô lập dependency chưa ổn định

### 12.1 Adapter/facade

Nếu một thành phần cần incubator API hoặc JDK-specific API, bọc nó sau interface nội bộ:

```java
public interface VectorMath {
    float dotProduct(float[] left, float[] right);
}
```

Implementation có thể dùng incubator Vector API; implementation khác dùng scalar Java SE. Phần còn lại của ứng dụng chỉ phụ thuộc interface ổn định.

### 12.2 Multi-release JAR hoặc module-specific implementation

Với library cần hỗ trợ nhiều JDK, có thể dùng multi-release JAR hoặc build artifacts riêng để chọn implementation theo runtime release. Cần test class loading và packaging kỹ; không để consumer vô tình nạp class file không tương thích.

### 12.3 Feature flag và fallback

Tính năng experimental có thể được bật cho canary hoặc non-critical workload. Fallback phải thực sự độc lập; nếu cả hai path cùng phụ thuộc internal API thì feature flag không tạo compatibility boundary.

### 12.4 Không expose preview type qua public contract

Nếu public method nhận/trả type từ preview/incubator API, mọi consumer bị kéo theo release/flag đó. Ưu tiên dùng Java SE types hoặc domain types của library làm boundary, rồi chuyển đổi ở adapter.

## 13. Ví dụ thực hành: đánh giá một dependency trước khi nâng JDK

Giả sử một thư viện serialization hoạt động trên JDK cũ nhưng phát sinh warning/lỗi module access trên JDK mới.

### Bước 1: xác định lỗi

Các thông báo có thể gặp:

```text
IllegalAccessError
InaccessibleObjectException
WARNING: ... uses internal proprietary API
```

Mỗi lỗi có nguyên nhân khác nhau. `IllegalAccessError` thường liên quan access/linkage; `InaccessibleObjectException` thường xuất hiện khi deep reflection bị module encapsulation chặn; warning internal API báo dependency không ổn định.

### Bước 2: tìm dependency

```bash
jdeps --jdk-internals application.jar
jdeps --jdk-internals library.jar
jdeprscan application.jar
```

Nếu dependency được nạp động, chạy integration test với logging/tracing phù hợp và kiểm tra runtime stack trace.

### Bước 3: tìm replacement

- Kiểm tra phiên bản library mới đã loại internal API chưa.
- Tra Java SE API tương đương.
- Kiểm tra release notes và migration guide.
- Nếu không có replacement, đánh giá có nên giữ dependency/vendor lock hay thay library.

### Bước 4: workaround tạm thời có kiểm soát

Nếu buộc phải dùng `--add-opens`:

- Chỉ mở package cần thiết.
- Chỉ mở cho module đích cụ thể nếu có thể.
- Ghi issue, owner và thời hạn gỡ bỏ.
- Kiểm tra security review vì mở package làm giảm encapsulation.
- Không dùng `ALL-UNNAMED` rộng hơn mức cần thiết nếu có thể tránh.

### Bước 5: test và rollout

Chạy test trên đúng JDK target, staging, canary và production-like workload. Kiểm tra startup, serialization compatibility, performance, logs và warning. Xóa workaround khi library mới không còn cần nó.

## 14. Ví dụ thực hành: preview feature trong build pipeline

Một team thử preview feature trên JDK release `N`.

```bash
# Compile bằng đúng JDK N
javac --release N --enable-preview -d out src/com/example/PreviewDemo.java

# Test/run bằng đúng JDK N và bật preview
java --enable-preview -cp out com.example.PreviewDemo
```

Pipeline cần kiểm tra:

- Maven/Gradle compiler options có bật preview cho đúng release.
- Test JVM cũng bật preview.
- IDE/compiler local dùng cùng feature release.
- Container runtime dùng cùng JDK release.
- Production launcher không vô tình chạy thiếu flag.
- Dependency/public API không yêu cầu consumer dùng preview ngoài ý muốn.

Nếu team nâng từ JDK N lên N+1, không chỉ đổi base image. Cần đọc JEP của feature: syntax/API có thay đổi không, feature đã final hay bị rút, có cần sửa source và bỏ `--enable-preview` không.

## 15. Ví dụ thực hành: experimental HotSpot flag

Giả sử một thử nghiệm GC cần một experimental option trên một build HotSpot cụ thể.

Quy trình an toàn:

1. Chạy `java -XX:+PrintFlagsFinal -version` để kiểm tra option tồn tại và giá trị.
2. Đọc tài liệu/release note của đúng build.
3. Xác định có cần `-XX:+UnlockExperimentalVMOptions` không.
4. Lưu `VM.command_line` và `VM.flags` từ process thật.
5. Chạy baseline không có flag và candidate có flag trong cùng điều kiện.
6. Thu GC log, JFR, throughput, latency, CPU và memory.
7. Chạy lại trên JDK patch/build kế tiếp để xác định độ bền của option.
8. Nếu flag biến mất hoặc semantics đổi, dừng rollout và chọn cấu hình được hỗ trợ.

Không gắn experimental flag vào mọi service chỉ vì một benchmark đơn lẻ cho kết quả tốt. Cần owner, phạm vi, compatibility plan và rollback.

## 16. Chính sách dependency cho production

Một policy thực tế có thể phân loại dependency:

| Phân loại | Production policy gợi ý | Kiểm tra khi nâng JDK |
|---|---|---|
| Java SE standard API | Chấp nhận theo support lifecycle của JDK. | Compile/test với `--release`, compatibility suite và release notes. |
| JDK-specific supported API | Chấp nhận có điều kiện nếu vendor/runtime được pin. | Kiểm tra vendor docs, module và fallback. |
| Preview feature | Chỉ dùng khi có exception/owner và release pin rõ ràng. | Revalidate JEP status; compile/run với release phù hợp. |
| Incubator module | Giới hạn phạm vi, adapter và kế hoạch migration. | Kiểm tra module presence, API changes và warning. |
| Experimental VM flag | Chỉ dùng cho workload có owner, evidence và rollback. | Xác minh flag/default/semantics trên build mới. |
| Diagnostic option | Dùng theo nhu cầu vận hành, đo overhead. | Kiểm tra command/event support và automation fallback. |
| Internal API | Tránh trong application/library contract; exception cần review. | Scan bằng jdeps, migrate và test module access. |
| Deprecated API | Có migration backlog, ưu tiên `forRemoval=true`. | `jdeprscan`, compiler warnings và replacement tests. |

Policy cần cân bằng portability và nhu cầu kỹ thuật. Một hệ thống gắn với một vendor có thể chấp nhận JDK-specific API nếu đã đánh giá support contract; một library phát hành rộng nên ưu tiên Java SE APIs và tránh kéo consumer vào preview/internal dependencies.

## 17. Checklist review một dependency hoặc feature

### Nhận diện

- [ ] Đây là Java SE API, JDK-specific API, preview, incubator, experimental, diagnostic, internal hay deprecated?
- [ ] Có JEP hoặc tài liệu chính thức mô tả trạng thái không?
- [ ] Tính năng thuộc release/build nào và cần flag/module nào?
- [ ] API có được export/documented và hỗ trợ bởi vendor mục tiêu không?

### Tương thích

- [ ] Source compatibility đã được kiểm tra?
- [ ] Binary/class file version và linkage đã được kiểm tra?
- [ ] Behavioral/serialization/reflection compatibility đã được kiểm tra?
- [ ] Runtime flags, module options và container launcher đồng bộ?
- [ ] Có phụ thuộc native/JNI hoặc architecture-specific không?

### Vận hành và bảo trì

- [ ] Có adapter/facade để giới hạn phạm vi dependency?
- [ ] Có fallback hoặc kế hoạch thay thế nếu feature đổi/bị rút?
- [ ] Có owner, issue và thời hạn review?
- [ ] Có test trên candidate JDK/vendor/build?
- [ ] Có thể loại bỏ workaround/flag khi thư viện cập nhật?

## 18. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Public class nghĩa là Java SE API. | `public` là access modifier; cần kiểm tra specification và support status. |
| Có Javadoc nghĩa là API ổn định giữa mọi vendor. | JDK-specific API có thể được tài liệu hóa nhưng không thuộc Java SE. |
| Preview chỉ cần bật khi compile. | Compile và runtime phải bật preview phù hợp release. |
| Class file preview của JDK N chạy trên JDK N+1. | Không giả định; preview gắn với release cụ thể. |
| Incubator module và preview feature là một. | Chúng có cơ chế và cách kích hoạt khác nhau. |
| `--enable-preview` bật mọi incubator module. | Incubator module thường cần được resolve bằng module options/module descriptor. |
| Experimental flag là một phần Java API. | Đây là option của VM implementation, không phải Java SE contract. |
| Diagnostic option luôn an toàn cho production benchmark. | Nó có thể có overhead và behavior phụ thuộc build. |
| `sun.*` và `com.sun.*` đều luôn internal. | Phải kiểm tra từng package/API; một số `com.sun.*` được hỗ trợ, một số không. |
| `--add-opens` biến internal API thành supported API. | Nó chỉ nới module access, không tạo compatibility guarantee. |
| `--illegal-access=permit` mở lại tất cả trên JDK mới. | Cơ chế chuyển tiếp cũ không còn là giải pháp cho JDK hiện đại. |
| Deprecated nghĩa là đã bị xóa. | Deprecated API có thể còn tồn tại; `forRemoval` và release notes cho biết rủi ro. |
| `jdeps` phát hiện mọi reflection động. | Static dependency analysis không thấy mọi class name/runtime access động. |
| `--release` đảm bảo toàn bộ dependency portable. | Nó chủ yếu kiểm soát compile-time Java SE API target; không bao phủ mọi runtime/dynamic dependency. |

## 19. Những điểm cần ghi nhớ

- Java SE API được chuẩn hóa trong Java SE/JLS/JVMS; JDK-specific supported API có thể được tài liệu hóa nhưng không nhất thiết portable giữa vendor.
- `public`, có Javadoc hoặc compile được không tự chứng minh API là Java SE hoặc có compatibility guarantee.
- Preview feature chưa final, có thể thay đổi/rút và cần `--enable-preview` khi compile lẫn run trên release phù hợp.
- Incubator module là API/module đang thử nghiệm; thường cần `--add-modules` hoặc module dependency và không đồng nghĩa preview.
- Experimental/diagnostic VM options là implementation-specific; kiểm tra bằng đúng JDK build và không coi là application contract.
- Internal APIs như nhiều package `sun.*`/`jdk.internal.*` không có cam kết tương thích ứng dụng; đánh giá từng package thay vì chỉ dựa prefix.
- JPMS strong encapsulation làm lộ dependency nội bộ; `--add-exports` và `--add-opens` là workaround access, không biến internal API thành supported API.
- `--illegal-access` không phải giải pháp mở rộng quyền truy cập trên JDK hiện đại.
- Deprecated API vẫn có thể tồn tại; đọc `since`, `forRemoval`, Javadoc và migration notes.
- Dùng `jdeps --jdk-internals`, `jdeprscan`, `javap`, `jar --describe-module` và `javac --release` để phát hiện một phần dependency; bổ sung runtime tests cho reflection/JNI/dynamic loading.
- Cô lập feature chưa ổn định sau adapter, pin JDK, ghi owner/rollback và rà soát mỗi lần nâng cấp.

Khi đánh giá một feature, trước tiên xác định nó thuộc hợp đồng Java SE, JDK-specific API, preview, incubator, experimental option hay internal API. Sau đó kiểm tra release, cách kích hoạt, compatibility surface và khả năng thay thế. Chỉ đưa dependency chưa final vào production khi phạm vi được cô lập, runtime được pin, có owner và có đường migration. Đối với internal API, ưu tiên public replacement thay vì dựa vào module-opening flags như một cam kết dài hạn.

## 20. Tài liệu tham khảo

- [Java SE Specifications](https://docs.oracle.com/javase/specs/) — Java Language Specification, JVM Specification và Java SE API Specification.
- [JEP 12: Preview Features](https://openjdk.org/jeps/12) — mô hình preview feature.
- [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — mô hình incubator module.
- [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — strong encapsulation trong JDK 17.
- [JEP 261: Module System](https://openjdk.org/jeps/261) — JPMS, exports, opens và module options.
- [jdeps tool documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html) — phân tích dependency và JDK internals.
- [jdeprscan tool documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html) — phát hiện deprecated APIs.
- [javac tool documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html) — `--release` và `--enable-preview`.
