# Nhận diện xung đột dependency và tài nguyên `mockito-extensions`

Trong dự án Java, một unit test dùng Mockito có thể biên dịch thành công nhưng thất bại ngay khi tạo mock. Ví dụ: lỗi `NoSuchMethodError`, không nạp được `MockMaker`, không mock được lớp `final`, hoặc Byte Buddy không thể khởi tạo cơ chế instrument class. Nguyên nhân không nhất thiết nằm ở câu lệnh `when(...)` hay `verify(...)`: đôi khi **các thư viện trong test runtime không tương thích**, hoặc classpath chứa **nhiều tài nguyên cấu hình plugin Mockito**.

Bài học thuộc chương **Công cụ và môi trường** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Mục tiêu là xác định được dependency thực sự đang chạy, hiểu file `mockito-extensions/org.mockito.plugins.MockMaker`, tìm bản sao trùng lặp và sửa cấu hình tối thiểu để có môi trường unit test ổn định. Những kiểm tra này giúp ta tiếp tục sử dụng mock, stub, fake, spy, stubbing, argument matcher, `verify` và `ArgumentCaptor` để kiểm thử tương tác đúng mức, thay vì phải đổi cách viết test chỉ vì môi trường lỗi.

## 1. Hai nguồn lỗi cần phân biệt

### 1.1. Xung đột dependency

Một bài test có thể dùng nhiều thư viện cùng lúc:

| Thành phần | Vai trò trong môi trường kiểm thử |
| --- | --- |
| `org.mockito:mockito-core` | API và engine Mockito, gồm tạo mock, stubbing và xác minh tương tác |
| `org.mockito:mockito-junit-jupiter` | Tích hợp Mockito với JUnit Jupiter qua `MockitoExtension` |
| `net.bytebuddy:byte-buddy` | Sinh và biến đổi bytecode cho cơ chế tạo mock |
| `net.bytebuddy:byte-buddy-agent` | Hỗ trợ Java instrumentation khi cơ chế mock yêu cầu agent |
| `org.objenesis:objenesis` | Hỗ trợ khởi tạo đối tượng theo một số cơ chế mocking |
| JUnit Jupiter / JUnit Platform | Chạy test, xử lý annotation và extension của JUnit 5 |

`mockito-core` khai báo các dependency bắc cầu phù hợp với bản phát hành của nó. Lỗi có thể xuất hiện nếu dự án hoặc thư viện khác ép phiên bản Byte Buddy quá cũ, nếu nhiều artifact Mockito bị lệch phiên bản, hoặc nếu runtime lấy class từ một JAR khác với JAR đã dùng khi biên dịch.

**Điểm quan trọng:** dependency được khai báo không nhất thiết là dependency được sử dụng. Gradle có cơ chế chọn phiên bản sau khi giải quyết xung đột; Maven có quy tắc giải quyết dependency riêng. Vì vậy, phải kiểm tra **dependency đã được resolve trên test runtime classpath**, không chỉ đọc vài dòng `build.gradle` hoặc `pom.xml`.

### 1.2. Xung đột tài nguyên cấu hình Mockito

Mockito có cơ chế plugin. Một cấu hình thường gặp nằm tại đường dẫn classpath chính xác:

```text
mockito-extensions/org.mockito.plugins.MockMaker
```

File này hướng dẫn Mockito sử dụng cách tạo mock nào. Nó có thể xuất hiện trong `src/test/resources`, thư mục tài nguyên đã build, hoặc bên trong JAR của thư viện test. Nếu nhiều bản sao cùng nằm trên classpath, Mockito có thể chọn một bản khác dự kiến, tùy thứ tự tìm tài nguyên của class loader.

Hai vấn đề này có thể xảy ra độc lập hoặc đồng thời. Ví dụ: một `MockMaker` đúng vẫn có thể khởi tạo thất bại vì Byte Buddy không tương thích với Java runtime; ngược lại, tất cả phiên bản JAR đều hợp lệ nhưng một file cấu hình cũ lại chọn sai cơ chế mock.

## 2. Hiểu đúng tài nguyên `mockito-extensions`

Đối với dự án Gradle hoặc Maven có cấu trúc nguồn chuẩn, file cấu hình dành riêng cho test thường được đặt tại:

```text
src/test/resources/
└── mockito-extensions/
    └── org.mockito.plugins.MockMaker
```

Tên file là `org.mockito.plugins.MockMaker`, **không có đuôi `.txt` hay `.properties`**. Đây là cấu hình riêng của Mockito; không nên nhầm với quy ước `META-INF/services/...` của Java `ServiceLoader`.

Nội dung file có thể là một trong các định danh sau:

| Nội dung file | Cơ chế | Điều cần biết |
| --- | --- | --- |
| `mock-maker-inline` | Inline mock maker | Thường hỗ trợ mock lớp/phương thức `final`, static và constructor trong môi trường JVM phù hợp |
| `mock-maker-subclass` | Subclass mock maker | Tạo lớp con; không mock được lớp `final` theo cơ chế thông thường |
| `mock-maker-proxy` | Proxy mock maker | Chỉ mock interface, không phụ thuộc cơ chế sinh lớp như Byte Buddy |
| Tên lớp triển khai `MockMaker` | Plugin tùy chỉnh | Phải kiểm tra thư viện chứa triển khai đó và tính tương thích |

Từ **Mockito 5**, inline mock maker là lựa chọn mặc định trong các môi trường JVM thông thường. Với những bản Mockito cũ hơn, việc bật inline có thể đòi hỏi cấu hình hoặc artifact riêng. Vì thế **không nên tự thêm `mockito-inline` theo một hướng dẫn cũ** nếu dự án đang dùng Mockito 5; hãy kiểm tra phiên bản đang chạy và cách cấu hình hiện tại trước.

Ví dụ, muốn chủ động dùng subclass mock maker trong một dự án cần hạn chế instrumentation, file trên có thể chỉ chứa một dòng:

```text
mock-maker-subclass
```

Việc chọn subclass có đánh đổi rõ ràng: một test cần mock lớp `final`, static method hoặc constructor có thể không còn chạy. Không nên dùng cách này như biện pháp chữa chung cho mọi lỗi liên quan đến Byte Buddy.

### Nếu có nhiều file cùng tên thì sao?

Giả sử classpath của test chứa:

```text
build/resources/test/mockito-extensions/org.mockito.plugins.MockMaker
legacy-test-helper.jar!/mockito-extensions/org.mockito.plugins.MockMaker
```

File thứ nhất ghi `mock-maker-subclass`, file thứ hai ghi `mock-maker-inline`. Mockito chỉ sử dụng một tài nguyên được chọn theo thứ tự tìm kiếm của class loader; thứ tự này có thể khác giữa Gradle, Maven, IDE hoặc các test runner. Bởi vậy, **cùng một test đôi khi chạy ở máy này nhưng lỗi ở máy khác**.

Có nhiều bản sao **chưa tự động chứng minh đây là nguyên nhân lỗi**: các file có thể cùng nội dung và vẫn hoạt động. Tuy nhiên, đây là dấu hiệu cần điều tra và nên loại bỏ cấu hình trùng lặp không có chủ đích.

Một trường hợp khác: không tìm thấy file `MockMaker` nào. Điều này **không có nghĩa Mockito bị cấu hình sai**; Mockito có cơ chế mặc định tùy phiên bản. Chỉ nên tạo file khi thực sự cần chọn một plugin khác mặc định.

## 3. Nhận diện nguyên nhân từ triệu chứng

| Triệu chứng | Hướng điều tra đầu tiên | Không nên vội kết luận |
| --- | --- | --- |
| `NoSuchMethodError`, `AbstractMethodError`, `IncompatibleClassChangeError` | API lúc biên dịch và class được nạp khi chạy có khớp phiên bản không | Test viết sai assertion |
| `NoClassDefFoundError` / `ClassNotFoundException` liên quan Mockito hoặc Byte Buddy | Dependency có mặt trên `testRuntimeClasspath` không, có bị exclude không | Chỉ thiếu import Java |
| `Could not initialize plugin: interface org.mockito.plugins.MockMaker` | Đọc **chuỗi nguyên nhân sâu nhất** trong stack trace; kiểm tra plugin và Byte Buddy/JDK | Chắc chắn có hai file `MockMaker` |
| `Could not initialize inline Byte Buddy mock maker` hoặc lỗi attach agent | Phiên bản Mockito–Byte Buddy–JDK, giới hạn instrumentation của JVM | Cần thay mọi mock thành spy |
| Không mock được lớp `final` | Mock maker nào đang được chọn, phiên bản Mockito và điều kiện JVM | Mockito luôn không hỗ trợ `final` |
| `MockitoExtension` không tìm thấy | Có `mockito-junit-jupiter` đúng scope và đúng phiên bản không | Bản thân `@Mock` bị hỏng |
| Chạy test trong IDE khác với command line | So sánh JDK, runtime classpath, tài nguyên `mockito-extensions` và runner | IDE chắc chắn có lỗi |

Khi đọc stack trace, bắt đầu từ ngoại lệ bên ngoài để biết điểm thất bại, sau đó tìm các dòng `Caused by:` và **nguyên nhân gốc**. Ví dụ, thông báo chung về `MockMaker` có thể bọc một lỗi agent attach, một class Byte Buddy không tồn tại hoặc lỗi phiên bản bytecode của JDK.

## 4. Kiểm tra dependency thực sự được tải

### 4.1. Với Gradle

Trên Windows, có thể chạy các lệnh sau trong thư mục dự án. Thay `:app` bằng module chứa bài test; với dự án một module có thể bỏ tiền tố `:app:`:

```powershell
.\gradlew.bat :app:dependencies --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency mockito-junit-jupiter --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency byte-buddy-agent --configuration testRuntimeClasspath
```

Đọc kết quả theo ba câu hỏi:

1. **Phiên bản nào đã được chọn?** Có thể nhiều thư viện cùng yêu cầu các phiên bản khác nhau nhưng Gradle chỉ chọn một phiên bản cho một module trong cấu hình đó.
2. **Ai kéo dependency này vào?** `dependencyInsight` cho biết các đường phụ thuộc và lý do chọn phiên bản.
3. **Có lệnh ép phiên bản hoặc loại trừ dependency không?** Kiểm tra các khai báo `force`, `strictly`, constraints hoặc exclusions liên quan khi có bằng chứng.

Không chỉ xem `testCompileClasspath`: lỗi xảy ra khi test chạy phải được phân tích trên **`testRuntimeClasspath`**. Nếu dự án có source set riêng như `integrationTest`, hãy xem runtime classpath của đúng source set đó.

### 4.2. Với Maven

Các lệnh kiểm tra tương ứng:

```powershell
mvn dependency:tree -Dscope=test
mvn help:effective-pom
```

`dependency:tree` cho thấy cây phụ thuộc mà Maven giải quyết; `help:effective-pom` giúp nhận ra phiên bản hoặc `dependencyManagement` kế thừa từ parent POM. Hãy đối chiếu `org.mockito`, `net.bytebuddy`, `org.objenesis` và các thư viện JUnit trên đường chạy test.

### 4.3. Kiểm tra JDK thực thi bài test

```powershell
java -version
.\gradlew.bat -version
mvn -version
```

Những lệnh trên hỗ trợ nhận biết Java của terminal hoặc build tool, nhưng **JDK chạy test có thể khác** nếu dự án dùng toolchain, IDE run configuration hoặc test task tùy chỉnh. Khi nghi ngờ, in ngay trong test:

```java
System.out.println("Java runtime: " + System.getProperty("java.version"));
System.out.println("Java vendor: " + System.getProperty("java.vendor"));
```

Mockito 5 yêu cầu Java 11 trở lên. Trên các JDK mới hoặc môi trường hạn chế attach agent, inline mocking còn phụ thuộc khả năng instrumentation của runtime. Với Java 21 trở lên, có thể xuất hiện cảnh báo về agent nạp động; **cảnh báo không mặc nhiên đồng nghĩa test đã thất bại**. Nếu việc attach bị từ chối, hãy đọc root cause và dùng cách cấu hình Java agent được tài liệu của đúng phiên bản Mockito/JDK hướng dẫn, thay vì thay dependency một cách ngẫu nhiên.

## 5. Tìm mọi bản sao `MockMaker` trên classpath của test

Một cách chẩn đoán đáng tin cậy là liệt kê tài nguyên qua chính class loader đang chạy unit test. Có thể thêm **tạm thời** một test JUnit 5 như sau rồi xóa test chẩn đoán khi xử lý xong:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.CodeSource;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class MockitoClasspathDiagnosticsTest {
    @Test
    void listMockMakerResources() throws IOException {
        String resourcePath =
            "mockito-extensions/org.mockito.plugins.MockMaker";

        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = Mockito.class.getClassLoader();
        }

        List<URL> resources = Collections.list(loader.getResources(resourcePath));
        System.out.println("Java: " + System.getProperty("java.version"));
        System.out.println("MockMaker resources: " + resources.size());

        for (URL url : resources) {
            System.out.println("Resource: " + url);
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(url.openStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println("  " + line);
                }
            }
        }

        CodeSource source = Mockito.class.getProtectionDomain().getCodeSource();
        System.out.println("Mockito from: "
            + (source == null ? "unknown" : source.getLocation()));
    }
}
```

Đoạn test trên **chỉ đọc** classpath và in URL/nội dung tài nguyên; nó không tự thay cấu hình mock maker. Tùy vào class loader của framework hoặc IDE, đường đi tìm tài nguyên có thể khác; nếu test runner tùy chỉnh nhiều class loader, cần so sánh cả class loader thực tế nạp Mockito.

Diễn giải đầu ra:

- **0 tài nguyên:** Mockito đang dùng cơ chế mặc định hoặc plugin được chọn theo cấu hình khác; không tự động coi là lỗi.
- **1 tài nguyên:** kiểm tra nội dung file và nguồn của nó có đúng chủ đích không.
- **Từ 2 tài nguyên trở lên:** đối chiếu từng URL và nội dung; xác định bản sao nào do project tạo, bản nào được đóng gói trong JAR phụ thuộc.

Ví dụ đầu ra đáng chú ý:

```text
MockMaker resources: 2
Resource: file:/.../build/resources/test/mockito-extensions/org.mockito.plugins.MockMaker
  mock-maker-subclass
Resource: jar:file:/.../legacy-test-helper.jar!/mockito-extensions/org.mockito.plugins.MockMaker
  mock-maker-inline
```

Đây là hai cấu hình có chủ đích khác nhau; phải làm rõ cái nào phù hợp với bài test trước khi xóa hoặc chuyển. Nếu nội dung là tên lớp plugin tùy chỉnh, kiểm tra JAR cung cấp triển khai đó. Nếu một JAR xuất hiện bất ngờ, dùng dependency tree để truy ngược nguồn.

Có thể xem file nằm trong một JAR bằng công cụ JDK:

```powershell
jar tf path-to-test-helper.jar | Select-String 'mockito-extensions/org.mockito.plugins.MockMaker'
```

Tên file bên trong JAR và thư mục resource đều phải khớp chính xác, kể cả chữ hoa, chữ thường và dấu chấm trong `org.mockito.plugins.MockMaker`.

## 6. Sửa lỗi theo đúng nguyên nhân

### Trường hợp A: các artifact Mockito không cùng phiên bản

Chọn một dòng phiên bản Mockito nhất quán. Với Gradle Groovy DSL, có thể dùng Mockito BOM để đồng bộ các **artifact thuộc Mockito**:

```groovy
dependencies {
    // Thay <mockito-version> bằng phiên bản có thật đã chọn cho dự án.
    testImplementation platform('org.mockito:mockito-bom:<mockito-version>')
    testImplementation 'org.mockito:mockito-core'
    testImplementation 'org.mockito:mockito-junit-jupiter'
}
```

Với Maven, ý tưởng tương tự là import BOM trong `dependencyManagement`:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.mockito</groupId>
      <artifactId>mockito-bom</artifactId>
      <version>${mockito.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Ở ví dụ Maven, `${mockito.version}` phải được khai báo trong POM hoặc parent POM. Test vẫn cần các dependency thực tế (chẳng hạn `mockito-core`, `mockito-junit-jupiter`) với scope `test`. BOM quản lý phiên bản; nó **không tự thêm** các dependency đó vào dự án. Nếu chưa dùng JUnit 5, cần cấu hình JUnit và test runner tương ứng riêng.

BOM Mockito giúp đồng bộ các module Mockito, nhưng không bảo đảm mọi dependency khác trong hệ sinh thái như Byte Buddy đều hợp lệ khi dự án đang ép phiên bản độc lập. Nếu `dependencyInsight` hoặc `dependency:tree` cho thấy Byte Buddy bị thay bằng bản không tương thích, xử lý **quy tắc ép phiên bản cụ thể gây lỗi**, sau đó kiểm tra lại cây phụ thuộc. Không nên ép "bản mới nhất" cho mọi thư viện khi chưa xác định tính tương thích.

### Trường hợp B: JAR hoặc file cũ chọn nhầm MockMaker

Kiểm tra danh sách tài nguyên ở mục 5, sau đó:

1. Xác định mock maker cần thiết cho bài test (có dùng `final`, static hoặc constructor mocking không; JVM có hỗ trợ instrumentation không).
2. Xác định nguồn từng file: `src/test/resources`, `build/resources/test`, một dependency test helper hoặc JAR tích hợp cũ.
3. Giữ đúng **một cấu hình có chủ đích** khi cần cấu hình riêng; bỏ file cũ khỏi source hoặc sửa dependency gây xung đột.
4. Xây dựng lại tài nguyên test từ nguồn đã sửa; kiểm tra lại danh sách URL sau khi build.

Không nên sửa trực tiếp file sinh ra trong `build/resources/test` hoặc `target/test-classes`, vì lần build sau sẽ ghi đè. Hãy sửa tài nguyên nguồn trong `src/test/resources` hoặc dependency chứa nó. Cũng nên tránh đóng gói file cấu hình test của một module thành cấu hình mặc định cho mọi consumer của thư viện dùng chung.

### Trường hợp C: inline mock maker không khởi tạo được

Đừng chỉ thấy `MockitoInitializationException` hoặc `Could not initialize inline Byte Buddy mock maker` rồi lập tức chuyển sang subclass maker. Hãy kiểm tra:

- Phiên bản Mockito, Byte Buddy và JDK thực sự đang chạy có tương thích không.
- Root cause có nhắc tới attach agent, instrumentation, Java class file version hoặc quyền của JVM không.
- Test đang chạy trên JVM thông thường, Android, container hoặc môi trường có hạn chế agent không.
- Test có thật sự cần mock lớp `final`, static method hay constructor không.

Khi môi trường yêu cầu cấu hình agent tường minh, hãy áp dụng hướng dẫn `-javaagent` dành cho **bản Mockito/JDK đang dùng** tại test task. Chuyển sang `mock-maker-subclass` chỉ phù hợp nếu các giới hạn chức năng của subclass maker chấp nhận được và đó là chủ đích thiết kế.

### Trường hợp D: MockitoExtension hoặc test runner không được tìm thấy

Đối với JUnit 5, `@ExtendWith(MockitoExtension.class)` cần artifact `mockito-junit-jupiter` trên test classpath. Ví dụ cấu trúc test:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingServiceTest {
    @Mock
    ShippingGateway gateway;

    @Test
    void handlesShipment() {
        // Viết test với dependency gateway đã được Mockito khởi tạo.
    }
}
```

Đây là ví dụ về cách đăng ký extension, với `ShippingGateway` là interface của ứng dụng. Nếu chỉ dùng `Mockito.mock(...)` để tạo mock thủ công, test không nhất thiết cần `MockitoExtension`. Khi gặp lỗi không tìm thấy `MockitoExtension`, hãy kiểm tra artifact và scope của nó trước khi điều tra file `MockMaker`.

## 7. Tình huống thực hành: mock lớp `final` thất bại

Xem test chẩn đoán nhỏ sau, sử dụng JUnit 5 và Mockito:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class FinalRateProvider {
    String currentRate() {
        return "real";
    }
}

class FinalRateProviderTest {
    @Test
    void mocksFinalClassWhenEnvironmentSupportsInlineMocking() {
        FinalRateProvider provider = mock(FinalRateProvider.class);
        when(provider.currentRate()).thenReturn("stubbed");

        assertEquals("stubbed", provider.currentRate());
    }
}
```

Giả sử test này thành công trên máy cá nhân nhưng thất bại trong CI. Hãy xử lý theo thứ tự:

1. Lưu thông báo lỗi và root cause ở CI. Nếu báo không mock được `final`, kiểm tra mock maker đang hoạt động. Nếu báo agent attach hoặc class file version, kiểm tra JDK và Byte Buddy trước.
2. So sánh `testRuntimeClasspath` giữa máy cá nhân và CI, cùng phiên bản Java chạy test.
3. Liệt kê mọi file `mockito-extensions/org.mockito.plugins.MockMaker` trong hai môi trường và đối chiếu nội dung.
4. Nếu CI nhận `mock-maker-subclass` từ một test helper cũ, loại bỏ cấu hình cũ hoặc chọn cơ chế mock được dự án thực sự cần.
5. Chạy lại test chẩn đoán và bộ unit test liên quan. Xóa mã chẩn đoán khỏi bộ test chính nếu nó chỉ được thêm tạm thời để điều tra môi trường.

**Giới hạn của bài test trên:** nó chứng minh việc mock một lớp `final` có chạy được trong môi trường hiện tại hay không. Nếu thất bại, nó **không tự chứng minh** nguyên nhân là tài nguyên trùng lặp; phải kết hợp với stack trace và các bước kiểm tra dependency.

## 8. Không để việc sửa môi trường làm test dễ vỡ

Khi lỗi do dependency hoặc plugin, ưu tiên khôi phục môi trường nhất quán trước khi viết lại assertions. Một số sai lầm thường gặp là:

- Thay mọi mock bằng spy hoặc fake chỉ để né lỗi khởi tạo Mockito. Spy có thể gọi logic thật, fake có thể mang trạng thái và hành vi riêng; cả hai làm thay đổi mục tiêu test nếu sử dụng thiếu cân nhắc.
- Cấu hình `lenient()` hàng loạt để che các lỗi không liên quan. `lenient` liên quan đến strict stubbing; nó không sửa được xung đột Byte Buddy hoặc `MockMaker`.
- Thêm `verify(...)`, `verifyNoMoreInteractions(...)` hay `ArgumentCaptor` vào mọi test khi đang điều tra plugin. Các thao tác này kiểm tra hành vi tương tác, không chẩn đoán classpath.
- Xóa sạch mọi cache hoặc ép mọi thư viện lên phiên bản mới nhất trước khi đọc dependency tree. Làm vậy che nguồn gốc sự cố và có thể tạo thêm không tương thích.
- Thêm cùng file `MockMaker` vào nhiều module để "đảm bảo" Mockito nhìn thấy nó. Việc này khiến thứ tự tải tài nguyên khó dự đoán hơn.

Sau khi môi trường ổn định, chọn loại test double đúng mục tiêu: **dummy** chỉ để lấp tham số, **stub** trả dữ liệu có chủ đích, **fake** có triển khai đơn giản, **mock** dùng khi cần xác minh tương tác và **spy** khi cần hành vi thực được bao bọc. Với Mockito, ưu tiên assertion trên kết quả quan sát được; chỉ dùng `verify`, argument matcher hoặc `ArgumentCaptor` để kiểm tra những tương tác thuộc hợp đồng nghiệp vụ, tránh phụ thuộc vào chi tiết nội bộ dễ thay đổi khi refactor.

## 9. Checklist xử lý sự cố nhanh

| Bước | Câu hỏi cần trả lời | Bằng chứng nên giữ lại |
| --- | --- | --- |
| 1. Tái hiện | Test cụ thể nào lỗi; lỗi ở biên dịch, khởi tạo mock hay xác minh? | Tên test, stack trace và `Caused by` sâu nhất |
| 2. Đối chiếu runtime | JDK/JUnit/Mockito/Byte Buddy thực sự chạy là gì? | Phiên bản Java và `testRuntimeClasspath` |
| 3. Truy nguồn dependency | Artifact hoặc quy tắc resolution nào chọn phiên bản đó? | `dependencyInsight`, `dependency:tree`, effective POM |
| 4. Kiểm tra plugin | Có bao nhiêu `mockito-extensions/org.mockito.plugins.MockMaker` và chúng ghi gì? | URL và nội dung từng tài nguyên |
| 5. Sửa nguồn | Cần đồng bộ BOM, bỏ ép version sai hay loại bỏ tài nguyên trùng lặp? | Diff nhỏ ở cấu hình nguồn |
| 6. Xác minh | Test chẩn đoán và test nghiệp vụ có chạy nhất quán giữa CLI/IDE/CI không? | Kết quả test trên runtime mục tiêu |

**Ghi nhớ:** `NoSuchMethodError` và lỗi plugin là dấu hiệu để khảo sát **runtime classpath**, còn file `mockito-extensions/org.mockito.plugins.MockMaker` là **tài nguyên được class loader tìm kiếm**, có thể bị nhiều JAR hoặc thư mục nguồn cùng cung cấp. Xác minh phiên bản đã được chọn, liệt kê tài nguyên thực tế và sửa nguyên nhân trong cấu hình nguồn là cách bền vững để giữ unit test Java với Mockito ổn định và dễ bảo trì.
