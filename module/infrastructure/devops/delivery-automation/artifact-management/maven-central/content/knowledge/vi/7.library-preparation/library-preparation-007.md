# Chạy kiểm thử và rà soát API công khai của phiên bản dự kiến

## 1. Vì sao phải kiểm tra trước khi phát hành?

Một thư viện JVM có thể biên dịch thành công trên máy của nhóm phát triển nhưng vẫn gây lỗi cho người dùng sau khi được tải từ Maven Central. Môi trường phát triển thường có sẵn dependency, cấu hình, tệp tài nguyên và công cụ kiểm thử mà consumer không có. Một JAR cũng có thể chứa API ngoài dự kiến, thiếu lớp cần thiết hoặc thay đổi chữ ký phương thức làm hỏng ứng dụng đã tích hợp phiên bản trước.

Trước khi công bố một phiên bản, publisher cần kiểm tra hai nhóm chất lượng:

- **Kiểm thử thư viện:** xác minh hành vi, tích hợp, xử lý lỗi, tương thích môi trường và nội dung artifact được đóng gói.
- **Rà soát API công khai:** xác định chính xác những gì consumer được phép sử dụng, kiểm tra thay đổi so với release trước và đánh giá mức tương thích.

Kết quả kiểm thử phải gắn với đúng mã nguồn, phiên bản, dependency và artifact dự kiến phát hành. Publisher cần biết phiên bản mới có thay đổi API nào, thay đổi đó có phá vỡ consumer hay không, và POM/metadata có mô tả đúng các dependency mà consumer cần hay không.

Sau bài học, người học có thể xây dựng kế hoạch kiểm thử cho thư viện, rà soát API Java/Kotlin, phân loại thay đổi theo mức tương thích, so sánh JAR mới với phiên bản đã phát hành và kiểm tra artifact thực tế trước khi chuyển sang bước ký và xuất bản.

## 2. Chốt phạm vi phiên bản và hợp đồng tương thích

Trước khi chạy test, nhóm cần xác định release đang chuẩn bị và các cam kết mà consumer có thể dựa vào.

### 2.1. Ghi nhận baseline

Một lần chuẩn bị release nên có các thông tin:

| Thông tin | Ví dụ | Vì sao cần |
| --- | --- | --- |
| GAV dự kiến | `com.example:report-core:1.4.0` | Gắn kết quả kiểm thử với đúng artifact sẽ phát hành. |
| Phiên bản gần nhất đã công bố | `1.3.2` | Là baseline để so sánh API và hành vi. |
| JDK tối thiểu hỗ trợ | Java 17 | Xác định môi trường biên dịch và chạy cần kiểm tra. |
| Build tool được hỗ trợ | Maven và Gradle | Xác định các đường tích hợp consumer cần thử. |
| Nền tảng hoặc môi trường liên quan | Linux, Windows; database hoặc container nếu có | Chọn ma trận kiểm thử thực tế. |
| Chính sách tương thích | SemVer hoặc chính sách phiên bản của dự án | Đánh giá mức thay đổi và cách tăng phiên bản. |

Các giá trị trên chỉ là ví dụ. Nhóm phải dùng chính sách đã công bố của thư viện, không tự suy ra rằng mọi dự án đều hỗ trợ cùng một JDK hay tuân theo SemVer.

### 2.2. Xác định API công khai

API công khai không chỉ là các phương thức có từ khóa `public`. Với thư viện JVM, phạm vi cần rà soát có thể gồm:

- Lớp, interface, enum, record, annotation và thành viên `public` hoặc `protected`.
- Kiểu xuất hiện trong tham số, kiểu trả về, generic, superclass hoặc interface được triển khai.
- Ngoại lệ mà phương thức công khai có thể ném và các điều kiện lỗi mà tài liệu cam kết.
- SPI, extension point, callback, service provider và tên tài nguyên mà consumer được hướng dẫn sử dụng.
- Package được export trong Java Platform Module System (JPMS), nếu thư viện dùng `module-info.java`.
- Các kiểu và hàm public của Kotlin, bao gồm ảnh hưởng của Kotlin metadata, nullability, extension, coroutine hoặc API được tạo ra trên JVM.
- Hành vi được tài liệu cam kết, định dạng dữ liệu, cấu hình và quy tắc tương tác mà consumer phụ thuộc vào.

Một lớp có modifier `public` nhưng nằm trong package nội bộ chưa chắc được nhóm xem là API hỗ trợ lâu dài. Ngược lại, một SPI hoặc tên resource được consumer cấu hình bằng chuỗi có thể là hợp đồng quan trọng dù không xuất hiện như chữ ký phương thức Java thông thường. Nhóm cần công bố rõ phần nào được hỗ trợ, phần nào nội bộ, và giữ ranh giới đó nhất quán trong mã nguồn lẫn tài liệu.

## 3. Xây dựng chiến lược kiểm thử nhiều lớp

Không một loại test đơn lẻ nào chứng minh được thư viện đã sẵn sàng. Một kế hoạch phù hợp thường kết hợp:

| Lớp kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test | Kiểm tra từng đơn vị logic với đầu vào và đầu ra xác định | Parse dữ liệu hợp lệ, từ chối dữ liệu sai định dạng |
| Integration test | Kiểm tra các thành phần phối hợp với nhau | Repository gọi cơ sở dữ liệu, adapter gọi dịch vụ giả lập |
| Contract/API test | Xác minh hợp đồng công khai và cách consumer gọi API | Tạo đối tượng qua factory public, kiểm tra exception và kết quả |
| Compatibility test | Đảm bảo thay đổi không phá vỡ consumer hoặc môi trường được hỗ trợ | So sánh API với JAR release trước, chạy test consumer cũ |
| Runtime/environment test | Kiểm tra thư viện trên JDK, hệ điều hành hoặc runtime được hỗ trợ | Chạy test trên JDK tối thiểu và các JDK mục tiêu |
| Packaging test | Kiểm tra artifact đã đóng gói có đúng class, resource, metadata | Mở JAR, kiểm tra `META-INF/services`, manifest, module descriptor |
| Documentation/example test | Xác minh ví dụ và hướng dẫn sử dụng có thể chạy | Biên dịch snippet, build sample consumer |

### 3.1. Unit test: kiểm tra hành vi nhỏ và có thể lặp lại

Unit test nên tập trung vào hành vi mà thư viện cam kết, gồm:

- Trường hợp thông thường, biên và dữ liệu rỗng.
- Đầu vào không hợp lệ, ngoại lệ và thông báo lỗi có ý nghĩa.
- Quy tắc chuẩn hóa, so sánh, sắp xếp, mã hóa hoặc xử lý thời gian.
- Tính bất biến, thread-safety hoặc concurrency nếu thư viện hứa hỗ trợ.
- Hành vi tương thích với các định dạng hoặc giao thức mà API công bố.

Ví dụ một test đơn giản cho formatter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ReportFormatterTest {
    @Test
    void removesSurroundingWhitespace() {
        ReportFormatter formatter = new DefaultReportFormatter();
        assertEquals("monthly report", formatter.format("  monthly report  "));
    }
}
```

Đây là ví dụ minh họa; tên lớp và API phải khớp với thư viện thực tế. Test nên xác minh hành vi quan sát được qua hợp đồng, tránh phụ thuộc vào chi tiết triển khai không được cam kết.

### 3.2. Integration test: kiểm tra ranh giới thực tế

Integration test xác minh nhiều thành phần hoạt động cùng nhau. Tùy loại thư viện, nhóm có thể kiểm tra:

- Kết nối với cơ sở dữ liệu thử nghiệm và quản lý transaction.
- Đọc/ghi tệp với encoding, quyền truy cập và đường dẫn khác nhau.
- Gọi HTTP endpoint giả lập, xử lý timeout, retry và lỗi máy chủ.
- Tích hợp với framework hoặc runtime mà consumer dự kiến dùng.
- Tải implementation qua `ServiceLoader` hoặc cơ chế plugin.

Test không nên phụ thuộc vào dịch vụ sản xuất hay bí mật cá nhân. Nếu cần container hoặc dịch vụ ngoài, hãy dùng môi trường thử nghiệm cô lập, dữ liệu có thể tái tạo và thời gian chờ có giới hạn.

Với Maven, Surefire thường chạy unit test trong pha `test`; Failsafe được dùng để chạy integration test qua các pha `integration-test` và `verify`. Cấu hình rút gọn:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.2</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Tên test thường theo mẫu cấu hình của Failsafe, ví dụ `*IT.java`. Cần xem cấu hình Surefire/Failsafe thực tế vì plugin, phiên bản và quy ước tên tệp có thể được tùy chỉnh.

Với Gradle, `test` là task test phổ biến được tạo bởi plugin Java. Nếu có source set hoặc task integration test riêng, nhóm phải nối task đó vào lifecycle kiểm tra, thường qua `check`. Không nên cho rằng chỉ tạo thư mục `src/integrationTest` là Gradle tự động chạy tất cả integration test.

### 3.3. Contract test: kiểm tra cách consumer nhìn thấy thư viện

Contract test dùng góc nhìn của người tích hợp:

1. Tạo đối tượng qua constructor, factory hoặc builder công khai.
2. Gọi phương thức public bằng kiểu dữ liệu mà tài liệu công bố.
3. Kiểm tra kết quả, ngoại lệ và trạng thái quan sát được.
4. Xác minh extension point, callback và service provider hoạt động theo hợp đồng.
5. Thử với dependency và môi trường đúng phạm vi hỗ trợ.

Một test nội bộ có thể gọi trực tiếp lớp package-private và vẫn pass dù consumer không thể tạo đối tượng theo API công khai. Vì vậy, contract test nên đặt trong một module/project consumer riêng hoặc ít nhất dùng đúng bề mặt API mà người dùng bên ngoài có thể truy cập.

### 3.4. Kiểm thử ma trận JDK và build tool

Nếu thư viện cam kết hỗ trợ nhiều JDK, hãy thử trên JDK tối thiểu và các phiên bản mục tiêu. Java toolchain trong Gradle hoặc Maven Toolchains có thể giúp chọn JDK phù hợp, nhưng pipeline vẫn phải đảm bảo đúng JDK đã được cài và cấu hình.

| Job | JDK | Build tool | Mục đích |
| --- | --- | --- | --- |
| Compatibility minimum | JDK tối thiểu được hỗ trợ | Maven | Xác minh bytecode/API và build ở mức thấp nhất |
| Main verification | JDK chính của dự án | Maven | Chạy toàn bộ test và kiểm tra đóng gói |
| Consumer Gradle | JDK được hỗ trợ | Gradle Wrapper | Xác minh cách Gradle resolve và sử dụng artifact |
| Additional platform | JDK mục tiêu khác | Maven hoặc Gradle | Tìm khác biệt môi trường nếu thư viện cam kết hỗ trợ |

Không cần chạy mọi tổ hợp có thể có. Chọn ma trận theo cam kết hỗ trợ và rủi ro của thư viện; nếu release thay đổi mã native, filesystem hoặc networking thì cần thêm môi trường liên quan.

## 4. Rà soát API công khai trước khi tăng phiên bản

### 4.1. So sánh với phiên bản đã phát hành

Trước release, lấy JAR của phiên bản gần nhất làm baseline, so sánh với JAR dự kiến. Cần phát hiện:

- Phương thức hoặc constructor bị xóa, đổi tên hoặc đổi chữ ký.
- Kiểu tham số, kiểu trả về, generic bound hoặc hierarchy thay đổi.
- Thành viên public/protected bị giảm visibility.
- Interface, abstract class hoặc enum thay đổi theo cách consumer không tương thích.
- Package export, module name hoặc service provider bị thay đổi.
- Annotation, nullability, checked exception hoặc contract hành vi thay đổi.

Có thể dùng công cụ phân tích API như **japicmp** để so sánh binary API của hai JAR, hoặc **Revapi** để kiểm tra thay đổi API và áp dụng quy tắc tương thích. Hãy ghim phiên bản plugin/công cụ trong build, cấu hình đúng artifact baseline và đọc danh sách thay đổi; công cụ không tự quyết định mọi thay đổi có chấp nhận được về mặt sản phẩm.

Ví dụ so sánh ở mức khái niệm:

```text
Baseline: report-core-1.3.2.jar
Candidate: report-core-1.4.0.jar

API changes:
- Added: ReportFormatter.format(FormatOptions)
- Deprecated: ReportFormatter.format(String)
- Removed: ReportFormatter.legacyFormat(String)
```

Đây là kết quả minh họa, không phải đầu ra thật của japicmp hay Revapi. Với từng thay đổi, nhóm cần xác định nó có phải API được hỗ trợ, có kế hoạch migration hay không và phiên bản dự kiến có phản ánh đúng mức độ tương thích.

### 4.2. Source compatibility và binary compatibility

Hai khái niệm này có liên quan nhưng không đồng nghĩa:

- **Source compatibility:** mã nguồn consumer có thể biên dịch lại với phiên bản mới mà không cần sửa hoặc chỉ cần sửa theo hướng đã được thông báo.
- **Binary compatibility:** bytecode consumer đã biên dịch với phiên bản cũ có thể liên kết và chạy với phiên bản mới mà không gặp lỗi liên kết do thay đổi API.

Ví dụ, xóa phương thức public:

```java
public class ReportFormatter {
    public String format(String input) {
        return input.trim();
    }
}
```

Nếu phiên bản mới xóa `format(String)`, consumer cũ đã biên dịch có thể gặp `NoSuchMethodError` khi chạy với JAR mới. Consumer biên dịch lại cũng thất bại nếu vẫn gọi phương thức đó.

Một số dạng thay đổi cần đánh giá cẩn thận:

| Thay đổi | Rủi ro tương thích thường gặp |
| --- | --- |
| Xóa hoặc đổi chữ ký phương thức public | Phá source và binary compatibility |
| Giảm visibility từ public xuống protected/package-private | Phá khả năng truy cập và có thể phá binary linkage |
| Thay kiểu trả về hoặc kiểu tham số | Có thể đổi JVM method descriptor, phá binary linkage |
| Thêm phương thức abstract vào interface | Consumer triển khai interface có thể không biên dịch lại; khi chạy có thể gặp `AbstractMethodError` nếu lời gọi đi tới implementation thiếu phương thức |
| Thêm overload có thể làm lời gọi cũ trở nên mơ hồ | Có thể phá source compatibility dù binary cũ vẫn liên kết |
| Thêm checked exception vào khai báo phương thức | Có thể phá source compatibility; không nhất thiết làm thay đổi descriptor bytecode |
| Thay đổi hành vi, thứ tự, giá trị mặc định hoặc ngoại lệ | Có thể phá behavioral compatibility dù chữ ký không đổi |
| Thêm phương thức hoặc kiểu mới không xung đột | Thường tương thích, nhưng vẫn cần xem overload, default method và tên trùng |

Đây là các quy tắc định hướng, không thay thế phân tích từng trường hợp theo đặc tả Java/JVM. Thay đổi generic, bridge method, Kotlin metadata, annotation hoặc module descriptor cũng có thể ảnh hưởng consumer theo cách công cụ so sánh binary đơn giản không phản ánh đầy đủ.

### 4.3. API public không chỉ là chữ ký bytecode

Một số cam kết không được thể hiện đầy đủ trong chữ ký JVM:

- `null` có được chấp nhận hay không, và kết quả có thể null không.
- Phương thức có thread-safe, blocking, idempotent hay không.
- Thứ tự phần tử, quy tắc so sánh, độ chính xác hoặc chuẩn hóa dữ liệu.
- Loại exception có thể phát sinh và điều kiện gây lỗi.
- Tài nguyên được đóng bởi ai; đối tượng trả về có cần release không.
- Các file cấu hình, tên property, service provider và định dạng serialized.

Thay đổi các hành vi này có thể phá ứng dụng dù API checker không báo breaking change. Vì vậy, review API phải kết hợp **diff công cụ**, **đọc tài liệu**, **test hợp đồng** và **đánh giá hành vi**.

### 4.4. Deprecation và lộ trình loại bỏ API

Khi muốn thay API cũ, một lộ trình thường dễ tiếp nhận là:

1. Bổ sung API mới và tài liệu hướng dẫn chuyển đổi.
2. Đánh dấu API cũ là deprecated, nêu phiên bản thay thế và thời điểm dự kiến loại bỏ nếu có.
3. Giữ API cũ trong khoảng thời gian tương thích theo chính sách của dự án.
4. Chỉ loại bỏ khi đã chọn mức phiên bản cho phép breaking change và ghi migration guide.

Ví dụ:

```java
/**
 * @deprecated Use {@link #format(FormatOptions)} instead.
 */
@Deprecated(since = "1.4", forRemoval = false)
public String format(String input) {
    return format(FormatOptions.defaults().withInput(input));
}
```

Đây là cách minh họa Javadoc và annotation Java; phiên bản `since` phải khớp lịch sử release thực tế. `forRemoval=false` thể hiện chưa tuyên bố sẽ loại bỏ ở thời điểm này.

## 5. Gắn thay đổi API với chính sách phiên bản

Nếu dự án công bố theo Semantic Versioning (SemVer), dạng phiên bản `MAJOR.MINOR.PATCH` có ý nghĩa:

- **MAJOR:** thay đổi không tương thích với API đã công bố.
- **MINOR:** thêm chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

| Thay đổi | Phiên bản ví dụ nếu dự án tuân SemVer |
| --- | --- |
| Sửa lỗi xử lý một đầu vào mà không đổi contract | `1.3.2 → 1.3.3` |
| Thêm API public mới và giữ API cũ | `1.3.2 → 1.4.0` |
| Xóa phương thức public được hỗ trợ | `1.3.2 → 2.0.0` |

SemVer chỉ có ý nghĩa khi dự án xác định rõ public API và tuân thủ chính sách đó. Với phiên bản `0.y.z`, SemVer cho phép API thay đổi thường xuyên hơn; consumer không nên giả định mức ổn định giống phiên bản `1.0.0` trở lên nếu publisher chưa cam kết khác.

Không nên dùng tăng PATCH để che giấu breaking change, hoặc tăng MAJOR cho mọi thay đổi nhỏ mà không có lý do. Release note phải mô tả tác động thực tế, hướng nâng cấp và thay đổi dependency liên quan.

## 6. Kiểm tra artifact được đóng gói, không chỉ mã nguồn

Một test pass trên source tree chưa chứng minh JAR phát hành chứa đúng nội dung. Trước release candidate, hãy kiểm tra:

1. JAR chính chứa đúng class và resource được yêu cầu.
2. Không đóng gói nhầm test class, file cấu hình cục bộ, token hoặc dữ liệu môi trường.
3. Manifest, module descriptor và service provider file phù hợp.
4. Source JAR và Javadoc JAR gắn với cùng phiên bản, có thể truy cập.
5. POM chứa đúng GAV, dependency, scope, license, SCM và thông tin dự án.
6. Nếu có Gradle Module Metadata, kiểm tra các variant và dependency constraint được publish.

Với Java Gradle plugin, có thể yêu cầu tạo source và Javadoc JAR:

```kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
```

Với Maven, nhóm thường dùng Maven Source Plugin và Maven Javadoc Plugin để tạo artifact đính kèm. Cấu hình cụ thể phải theo phiên bản plugin và yêu cầu xuất bản hiện hành. Javadoc cần phản ánh API công khai; không nên bỏ qua lỗi tài liệu nếu dự án cam kết cung cấp Javadoc cho consumer.

Các lệnh kiểm tra JAR hữu ích:

```bash
# Liệt kê nội dung JAR
jar tf target/report-core-1.4.0.jar

# Xem chữ ký public của một lớp trong JAR
javap -classpath target/report-core-1.4.0.jar -public com.example.report.ReportFormatter
```

Trên Gradle, thay đường dẫn JAR theo thư mục output của dự án, thường ở `build/libs/`. `javap` hiển thị thông tin bytecode mà JVM toolchain có thể đọc; nó không thay thế API review, Javadoc review hay test hành vi.

### Thử đúng artifact trong một consumer riêng

Sau khi tạo artifact, hãy thử nó như người dùng bên ngoài:

- Cài vào local repository hoặc publish vào repository thử nghiệm cô lập.
- Tạo một project consumer mới, chỉ khai báo GAV và repository cần thiết.
- Biên dịch một đoạn mã gọi API public.
- Chạy test sử dụng dependency runtime và service provider.
- Thử bằng cả Maven và Gradle nếu thư viện cam kết hỗ trợ cả hai.

Với Maven, `mvn install` cài artifact vào local repository để thử nghiệm; với Gradle Maven Publish, `publishToMavenLocal` có thể phục vụ mục đích tương tự. Các thao tác local này không thay thế việc tải lại release đã công bố từ Maven Central.

## 7. Đưa kiểm thử và API review vào CI/CD

Một pipeline release có thể tổ chức thành các cổng chất lượng:

| Giai đoạn | Kiểm tra | Điều kiện qua |
| --- | --- | --- |
| Compile | Biên dịch với JDK/toolchain được hỗ trợ | Không lỗi compile, đúng mức bytecode mục tiêu |
| Unit test | Chạy toàn bộ unit test | Không có test thất bại hoặc bị bỏ qua ngoài chính sách |
| Integration test | Kiểm tra database, network, service provider hoặc framework | Môi trường kiểm thử ổn định, test có thể tái hiện |
| API review | So sánh với release baseline, xem public/protected API và module exports | Mọi thay đổi được phân loại, breaking change có phê duyệt và kế hoạch phiên bản |
| Compatibility | Chạy consumer test, kiểm tra source/binary compatibility | Consumer mẫu hoạt động trong phạm vi hỗ trợ |
| Packaging | Kiểm tra JAR, POM, sources, Javadoc, metadata | Artifact và metadata đúng phiên bản, không chứa tệp ngoài ý muốn |
| Release candidate | Thử artifact từ repository thử nghiệm hoặc local staging | Consumer độc lập tải và sử dụng thành công |

Với Maven, một lệnh kiểm tra tổng hợp thường là:

```bash
mvn clean verify
```

Lệnh chạy lifecycle tới pha `verify`; các test và plugin nào thực sự chạy phụ thuộc vào cấu hình POM. Nếu integration test dùng Failsafe, cần cấu hình đúng executions để pha `verify` tổng hợp kết quả và báo lỗi.

Với Gradle:

```bash
./gradlew clean check
```

`check` phụ thuộc vào các task kiểm tra được plugin và dự án gắn vào lifecycle. Nếu integration test là task riêng, phải gắn nó vào `check` hoặc pipeline một cách tường minh.

### Tách build verification và publish

CI có thể tự động chạy compile, test, API diff, packaging và consumer test cho mỗi pull request. Bước publish nên chỉ chạy khi release đã được xác định, thông tin xác thực được cấp trong môi trường CI phù hợp và artifact đã qua các cổng chất lượng. Không đưa khóa ký hoặc token xuất bản vào source repository hay log test.

Kết quả của mỗi job cần truy vết được commit, GAV dự kiến, JDK, build tool, dependency graph và artifact checksum. Khi có lỗi sau phát hành, những thông tin này giúp xác định release được tạo ra từ nguồn nào và cấu hình nào.

## 8. Tình huống thực tế: chuẩn bị phiên bản 2.0.0

Giả sử nhóm duy trì `com.example:report-core:1.8.4` và dự kiến phát hành `2.0.0`. Nhóm muốn đổi `ReportFormatter.format(String)` thành `format(FormatRequest)` và xóa một lớp cũ đã deprecated.

Một quy trình hợp lý:

1. Xác nhận `ReportFormatter` và lớp cũ thuộc public API được hỗ trợ; kiểm tra release notes đã công bố về deprecation.
2. Chạy unit và integration test để xác minh API mới, các trường hợp lỗi và dependency liên quan.
3. So sánh JAR `1.8.4` với candidate `2.0.0` bằng japicmp/Revapi; xác nhận các thay đổi breaking đã được dự kiến.
4. Cập nhật Javadoc, ví dụ sử dụng và migration guide cho consumer.
5. Chạy consumer test với một project độc lập, biên dịch mã theo API mới và kiểm tra runtime.
6. Kiểm tra JAR/POM/metadata của release candidate, sau đó mới chuyển sang quy trình ký và công bố.

Nếu API mới chỉ được bổ sung mà API cũ vẫn giữ nguyên, nhóm cần đánh giá liệu đây là MINOR thay vì MAJOR. Nếu xóa phương thức được hỗ trợ, đây là thay đổi không tương thích theo chính sách SemVer; release `2.0.0` có thể phù hợp hơn. Quyết định cuối cùng phải dựa trên contract thực tế của dự án.

## 9. Checklist chuẩn bị release candidate

Trước khi chuyển sang bước ký và xuất bản, publisher có thể rà soát:

- [ ] GAV và phiên bản candidate khớp với commit/release dự kiến.
- [ ] JDK tối thiểu và các môi trường được cam kết đã được kiểm thử.
- [ ] Unit test, integration test và contract test chạy thành công.
- [ ] Public API đã được so sánh với phiên bản phát hành gần nhất.
- [ ] Thay đổi source/binary/behavioral compatibility đã được phân loại.
- [ ] Mức tăng MAJOR/MINOR/PATCH phù hợp chính sách phiên bản.
- [ ] API mới, API deprecated và API bị loại bỏ có tài liệu/migration phù hợp.
- [ ] JAR không chứa test artifact, tệp cấu hình cục bộ hoặc bí mật.
- [ ] POM/Gradle metadata khai báo đúng dependency và phạm vi.
- [ ] Sources/Javadoc JAR và resource cần thiết được tạo đúng phiên bản.
- [ ] Một consumer độc lập đã tải và dùng artifact candidate thành công.
- [ ] Kết quả build, API diff và checksum có thể truy vết.

Checklist này là cổng kỹ thuật trước phát hành; nó không thay thế xác minh namespace, quản lý khóa ký, quy trình xuất bản Maven Central hoặc kiểm tra cuối cùng sau khi artifact được công bố.

## 10. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — thiết kế bộ kiểm thử cho thư viện

Một thư viện JVM đọc cấu hình, kết nối HTTP endpoint và cung cấp interface public cho consumer. Hãy thiết kế test suite gồm unit test, integration test, contract test và ma trận JDK. Với mỗi nhóm, ghi rõ dữ liệu đầu vào, điều kiện thành công và lỗi cần bắt.

### Bài 2 — phân loại thay đổi API

So sánh release cũ và candidate:

- Thêm một overload mới nhưng giữ nguyên phương thức cũ.
- Xóa phương thức public đã được tài liệu hỗ trợ.
- Thêm một phương thức abstract vào interface mà consumer có thể tự triển khai.
- Đánh dấu phương thức cũ deprecated và cung cấp API thay thế.
- Thay đổi hành vi xử lý null mà không đổi chữ ký.

Với từng thay đổi, đánh giá source compatibility, binary compatibility và behavioral compatibility. Nêu phiên bản phù hợp nếu dự án áp dụng SemVer.

### Bài 3 — kiểm tra artifact candidate

Tạo một release candidate trong local repository hoặc repository thử nghiệm. Dùng `jar tf` để liệt kê JAR, `javap -public` để xem một lớp API, đọc POM được sinh và tạo project consumer mới để compile/run. Ghi lại những gì khác biệt giữa môi trường build publisher và môi trường consumer.

### Câu hỏi tự đánh giá

1. Vì sao unit test pass chưa chứng minh artifact đã sẵn sàng phát hành?
2. Public API của thư viện JVM có thể bao gồm những hợp đồng nào ngoài chữ ký phương thức?
3. Source compatibility và binary compatibility khác nhau ra sao?
4. Vì sao thêm phương thức abstract vào interface cần đánh giá kỹ consumer tự triển khai interface?
5. Một API checker có thể bỏ sót những thay đổi behavioral nào?
6. Vì sao cần thử JAR đóng gói trong một project consumer độc lập?
7. Điều kiện nào cần hoàn thành trước khi chuyển release candidate sang bước ký và xuất bản?

Một release tốt phải giữ đúng cam kết mà consumer dựa vào: API được kiểm soát, hành vi được kiểm thử, dependency được mô tả chính xác và artifact đã đóng gói được xác minh. Đây là nền tảng để thư viện JVM được phân phối trên Maven Central một cách có thể kiểm chứng và bảo trì lâu dài.
