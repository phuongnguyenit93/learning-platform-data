# Thiết lập phiên bản Java đích và kiểm chứng khả năng tương thích

Một thư viện JVM có thể biên dịch thành công trên máy phát triển nhưng vẫn không chạy được trong ứng dụng của người dùng. Ví dụ, publisher build bằng JDK 21 và vô tình tạo bytecode chỉ chạy được trên Java 21, trong khi consumer triển khai trên Java 17. Consumer tải được JAR từ Maven Central nhưng gặp lỗi **UnsupportedClassVersionError** khi khởi động.

Để tránh tình huống này, nhóm phát hành cần xác định rõ **phiên bản Java tối thiểu mà thư viện hỗ trợ**, cấu hình compiler để tạo bytecode và giới hạn API đúng với phiên bản đó, rồi kiểm thử trên các runtime mà consumer thực sự sử dụng. Đây là một phần quan trọng của quy trình chuẩn bị thư viện JVM trước khi công bố artifact có GAV ổn định.

Bài thuộc chương **Chuẩn bị thư viện**, tập trung vào việc thiết lập Java target, phân biệt JDK dùng để build với Java runtime mà consumer cần, và kiểm chứng tương thích qua Maven, Gradle, CI/CD.

## 1. Ba phiên bản Java cần phân biệt

Khi nói “thư viện hỗ trợ Java 17”, cần làm rõ ý nghĩa. Trong một pipeline có thể có ba khái niệm khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Build JDK** | JDK được cài trên máy hoặc runner để chạy Maven/Gradle và compiler | JDK 21 |
| **Java target/release** | Mức bytecode và tập API Java mà compiler được phép dùng cho artifact | --release 17 |
| **Runtime tối thiểu của consumer** | Phiên bản Java thấp nhất mà ứng dụng có thể dùng để chạy thư viện | Java 17 |

Ví dụ, build JDK là 21, compiler dùng --release 17, và thư viện được kiểm thử chạy trên Java 17 và 21. Đây là một cấu hình hợp lý nếu chính sách hỗ trợ của thư viện xác định Java 17 là mức tối thiểu.

**Build JDK mới hơn không tự động có nghĩa artifact chỉ chạy trên JDK đó.** Ngược lại, đặt thuộc tính target=17 không tự bảo đảm thư viện chạy được trên Java 17 nếu mã đã dùng API chỉ xuất hiện từ Java 21 hoặc dependency bắc cầu yêu cầu runtime mới hơn.

~~~mermaid
flowchart TD
    A["Build JDK 21<br/>chạy Maven/Gradle"] --> B["Compiler --release 17"]
    B --> C["Bytecode và Java API baseline 17"]
    C --> D["Kiểm thử trên runtime Java 17"]
    C --> E["Kiểm thử trên runtime Java 21"]
    D --> F["Artifact được xác nhận cho baseline đã công bố"]
    E --> F
~~~

Trong thực tế, còn cần xét các thư viện phụ thuộc, JNI/native library, hệ điều hành và những tính năng đặc thù của môi trường. Java target là một phần của hợp đồng tương thích, không phải toàn bộ hợp đồng đó.

## 2. Xác định baseline Java trước khi build

**Java baseline** là phiên bản Java thấp nhất mà nhóm cam kết hỗ trợ cho một dòng phát hành. Đây là quyết định sản phẩm/kỹ thuật cần công bố và duy trì nhất quán.

Trước khi chọn baseline, hãy xem xét:

- **Consumer hiện tại:** ứng dụng sử dụng thư viện đang chạy trên Java 8, 11, 17, 21 hay phiên bản khác?
- **API cần dùng:** thư viện có cần API mới như record, virtual threads hoặc các API nền tảng chỉ có ở những JDK mới không?
- **Dependency:** các thư viện bên ngoài có cùng hỗ trợ baseline đó không?
- **Chi phí kiểm thử:** nhóm có thể duy trì CI trên phiên bản Java thấp nhất và những phiên bản đang được hỗ trợ không?
- **Thời hạn hỗ trợ:** khi nào nhóm dự định ngừng hỗ trợ một phiên bản cũ và cách thông báo breaking change?

Ví dụ chính sách minh họa:

| Dòng thư viện | Java tối thiểu | Runtime CI cần kiểm thử |
|---|---:|---|
| Nhánh 1.x | 17 | 17, 21 |
| Nhánh 2.x sau một lần nâng baseline | 21 | 21, 25 |

Đây chỉ là ví dụ về chính sách. Không có yêu cầu chung rằng thư viện phải chọn Java 17 hoặc 21. Chọn baseline dựa trên người dùng và khả năng duy trì thực tế.

### 2.1. Ghi rõ chính sách tương thích

Tài liệu dự án và release notes nên nói rõ:

- Java tối thiểu được hỗ trợ.
- Những runtime đã được kiểm thử.
- Phiên bản dependency tối thiểu nếu có yêu cầu đặc biệt.
- Thời điểm baseline thay đổi và phiên bản thư viện áp dụng.
- Cách nâng cấp nếu thay đổi đó khiến consumer phải nâng JDK.

Đừng để người dùng suy ra baseline chỉ từ JDK mà publisher dùng để build. Việc công bố rõ giúp consumer quyết định có thể dùng release đó trong môi trường của họ hay không.

### 2.2. Nâng baseline là một thay đổi có ảnh hưởng

Nếu nhánh 1.x hỗ trợ Java 17 và nhánh 2.x yêu cầu Java 21, consumer đang chạy Java 17 không thể chỉ đổi dependency lên 2.x mà kỳ vọng tiếp tục hoạt động. Đây có thể là thay đổi không tương thích ở cấp môi trường runtime, ngay cả khi API Java công khai không đổi.

Nên xử lý như một thay đổi lớn trong chính sách tương thích:

1. Xác định phiên bản thư viện bắt đầu yêu cầu Java mới.
2. Ghi rõ trong release notes và tài liệu nâng cấp.
3. Duy trì nhánh cũ trong khoảng thời gian đã cam kết nếu cần.
4. Kiểm thử consumer trên cả baseline cũ và mới trong giai đoạn chuyển đổi.
5. Tránh phát hành một JAR có baseline cao hơn mà không thể hiện rõ yêu cầu đó.

## 3. Bytecode và class file version

Java compiler chuyển mã nguồn thành các tệp class. Trong mỗi class file có trường phiên bản định dạng bytecode. JVM dùng thông tin này để xác định nó có hiểu định dạng class hay không.

Một số class file major version thường gặp:

| Java release | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

Nếu một class được biên dịch với major version cao hơn mức JVM hỗ trợ, runtime có thể từ chối nạp class và báo **UnsupportedClassVersionError**.

Ví dụ: artifact có class file major version 65 (Java 21), nhưng consumer chạy Java 17 chỉ hỗ trợ đến major version 61. Ứng dụng có thể phân giải dependency thành công nhưng không chạy được.

### 3.1. Xem bytecode được tạo ra

Có thể dùng javap đi kèm JDK:

~~~bash
javap -verbose -classpath target/classes com.example.parser.Parser
~~~

Trong output, tìm trường major version. Với Java 17, giá trị mong đợi là 61. Lệnh cần class đã biên dịch và tên class đầy đủ; thay com.example.parser.Parser bằng class thực tế của dự án.

Đây là phép kiểm tra bytecode hữu ích, nhưng chỉ kiểm tra một class không chứng minh mọi class và mọi dependency đều cùng baseline. Nên kiểm tra nhiều class hoặc toàn bộ artifact bằng công cụ phù hợp và kết hợp runtime tests.

## 4. Vì sao source và target riêng lẻ chưa đủ?

Maven Compiler Plugin có các tùy chọn tương ứng:

- **source:** phiên bản cú pháp ngôn ngữ Java mà compiler chấp nhận.
- **target:** phiên bản class file mà compiler tạo ra.
- **release:** phiên bản Java phát hành mục tiêu, đồng thời giới hạn API Java nền tảng mà chương trình được phép tham chiếu.

Nếu chỉ đặt source=17 và target=17 nhưng dùng JDK 21, compiler có thể chấp nhận tham chiếu đến API được thêm vào Java 21, dù bytecode tạo ra mang định dạng Java 17. Khi chạy trên Java 17, những API đó không tồn tại và có thể gây lỗi lúc liên kết hoặc thực thi.

Tùy chọn --release 17 giải quyết vấn đề này bằng cách biên dịch với ngôn ngữ, bytecode và tập API nền tảng tương ứng với Java 17 (dựa trên thông tin nền tảng mà JDK compiler cung cấp).

**Đối với JDK 9 trở lên, ưu tiên --release khi mục tiêu là một Java release cụ thể.** Nếu phải hỗ trợ quy trình build cũ hơn, cần hiểu giới hạn của cấu hình source/target và kiểm thử bằng JDK mục tiêu thực tế.

## 5. Cấu hình Java release với Maven

Trong pom.xml của thư viện, có thể cấu hình Maven Compiler Plugin qua thuộc tính maven.compiler.release:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Hoặc cấu hình trực tiếp trong plugin để thể hiện rõ mục tiêu:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Ví dụ dùng release 17. Trong dự án thực tế, hãy khai báo phiên bản plugin đã được nhóm lựa chọn và kiểm thử trong pom.xml hoặc parent POM; không nên phụ thuộc ngầm vào phiên bản plugin tùy máy.

### 5.1. Kiểm soát JDK dùng để build

Đặt release=17 không tự cài JDK 17. Maven vẫn cần một JDK để chạy và thực thi compiler. Nếu nhóm muốn build bằng JDK cụ thể, có thể dùng Maven Toolchains để lựa chọn JDK phù hợp trên máy developer hoặc CI.

Ví dụ cấu hình toolchain trong ~/.m2/toolchains.xml của môi trường build:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

Đường dẫn JDK và vendor ở trên chỉ là ví dụ. Mỗi môi trường phải cấu hình đường dẫn thực tế. Maven Toolchains Plugin giúp chọn toolchain được khai báo; Maven Compiler Plugin cần được cấu hình tương thích với cơ chế toolchain.

Một cấu hình có thể dùng JDK 21 làm build JDK, đồng thời compiler vẫn dùng release=17. Hai thông tin này không mâu thuẫn: một cái là công cụ thực thi build, một cái là mức Java của artifact.

### 5.2. Kiểm tra POM hiệu lực và môi trường

Một số lệnh hữu ích:

~~~bash
# Xem Maven đang chạy bằng Java nào
mvn -version

# Xem POM sau kế thừa và áp dụng profile
mvn help:effective-pom

# Chạy clean build với cấu hình đã khai báo
mvn clean verify
~~~

Nếu POM kế thừa từ parent, thuộc tính compiler có thể được định nghĩa ở parent. Hãy xem POM hiệu lực để xác nhận giá trị cuối cùng mà Maven sử dụng. Không chỉ kiểm tra file POM con nếu cấu hình thực tế được kế thừa hoặc ghi đè bởi profile.

## 6. Cấu hình Java toolchain và release với Gradle

Gradle có Java Toolchains để chọn JDK cho compile, test và các tác vụ Java liên quan.

Trong build.gradle.kts:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Trong ví dụ:

- Toolchain chọn JDK 21 để chạy compiler.
- options.release yêu cầu compiler tạo artifact tương thích Java 17 và giới hạn API Java nền tảng ở release 17.

Tương tự Maven, cần phân biệt **JDK được chọn** với **release của bytecode**. Nếu chỉ khai báo toolchain 21 mà không giới hạn release, dự án có thể biên dịch theo API/bytecode của Java 21.

### 6.1. Kiểm tra test runtime

Gradle thường dùng toolchain để chọn Java launcher cho các tác vụ test tương ứng. Tuy vậy, khi có cấu hình task riêng hoặc test matrix, cần xác minh runtime thực tế thay vì chỉ nhìn cấu hình java.toolchain.

Có thể kiểm tra:

~~~bash
./gradlew -version
./gradlew clean test
./gradlew dependencies
~~~

Lệnh dependencies hiển thị dependency graph theo configuration được chọn; nó không chứng minh runtime Java tương thích. Hãy kết hợp test thực thi trên JDK tối thiểu.

### 6.2. Không để cấu hình Maven và Gradle mâu thuẫn

Nếu thư viện hỗ trợ cả consumer Maven và Gradle, hai cấu hình build cần thống nhất:

| Thuộc tính | Maven | Gradle |
|---|---|---|
| Chọn JDK build | Maven Toolchains hoặc JDK của runner | Java Toolchains |
| Java release | Maven Compiler Plugin release | JavaCompile.options.release |
| Kiểm tra runtime | CI matrix / forked test JVM phù hợp | Test task với launcher/toolchain tương ứng |
| Kiểm tra dependency | mvn dependency:tree | ./gradlew dependencies |

Nếu Maven tạo artifact với release 17 nhưng một tác vụ Gradle phụ lại compile module ở release 21, hai phương thức phát hành có thể tạo ra kết quả không đồng nhất. Nên có một chính sách baseline được quản lý tập trung và xác minh ở pipeline.

## 7. Bytecode tương thích chưa đủ: API và dependency cũng phải tương thích

Một JAR có class file major version 61 vẫn có thể không chạy trên Java 17 nếu nó tham chiếu API chỉ có ở Java 21. Đây là lý do --release hữu ích. Tuy nhiên, nó chỉ giới hạn **API Java nền tảng** được compiler biết đến; không tự kiểm tra các thư viện bên ngoài.

Cần phân biệt ít nhất bốn lớp tương thích:

| Loại tương thích | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| **Source compatibility** | Mã nguồn consumer có biên dịch được khi nâng phiên bản thư viện không? | Xóa hoặc đổi chữ ký method công khai |
| **Binary compatibility** | Bytecode consumer đã biên dịch có liên kết được với bản thư viện mới không? | NoSuchMethodError, NoSuchFieldError |
| **Runtime/platform compatibility** | JVM mục tiêu có nạp và chạy được class/API mà thư viện dùng không? | UnsupportedClassVersionError, NoClassDefFoundError |
| **Behavioral compatibility** | Hành vi và hợp đồng chức năng có còn phù hợp không? | Thay đổi cách parse dữ liệu hoặc xử lý lỗi |

Một thay đổi không làm đổi class file major version vẫn có thể phá binary compatibility hoặc behavioral compatibility. Ngược lại, giữ API ổn định cũng không giúp consumer chạy một JAR được biên dịch cho JDK cao hơn runtime của họ.

### 7.1. Kiểm tra dependency bắc cầu

Giả sử thư viện của bạn dùng http-core phiên bản 4.0.0, và dependency đó chỉ hỗ trợ Java 21. Dù code của bạn compile với --release 17, consumer chạy Java 17 vẫn có thể thất bại khi Maven tải và đưa http-core vào runtime.

Do đó cần:

- Kiểm tra baseline Java được công bố bởi dependency quan trọng.
- Thử phân giải dependency graph thực tế.
- Kiểm thử ứng dụng consumer trên Java tối thiểu.
- Theo dõi thay đổi version và metadata của các dependency bắc cầu.
- Tránh nâng một dependency lên phiên bản đòi hỏi JDK mới mà không đánh giá tác động đến baseline của thư viện.

Với Maven, dùng mvn dependency:tree; với Gradle, dùng ./gradlew dependencies và các lệnh insight theo configuration phù hợp.

## 8. Multi-release JAR: hỗ trợ nhiều phiên bản Java trong một artifact

Một thư viện có thể muốn cung cấp implementation cơ bản cho Java cũ và implementation tối ưu cho runtime mới hơn. Java hỗ trợ **multi-release JAR**: một JAR có class cơ sở và các class thay thế theo phiên bản Java trong thư mục META-INF/versions/.

Ví dụ cấu trúc:

~~~text
library.jar
  META-INF/
    MANIFEST.MF          # Multi-Release: true
    versions/
      17/
        com/example/FastParser.class
      21/
        com/example/FastParser.class
  com/
    example/
      FastParser.class   # Implementation cơ sở
~~~

Manifest cần khai báo:

~~~text
Multi-Release: true
~~~

JVM hỗ trợ multi-release JAR có thể chọn implementation phù hợp với phiên bản runtime. Tuy nhiên, cách đóng gói này đòi hỏi kiểm soát chặt:

- Class trong phần cơ sở phải giữ baseline thấp nhất đã cam kết.
- Code trong META-INF/versions/17/ chỉ dùng API phù hợp với Java 17 trở lên.
- Phần versions/21/ không được vô tình được nạp trên runtime thấp hơn.
- Cấu trúc JAR và manifest phải đúng.
- Test phải chạy trên từng runtime mục tiêu để xác nhận JVM chọn implementation mong muốn.

Multi-release JAR không phải cách tự động biến một thư viện Java 21 thành thư viện Java 8. Nó chỉ hữu ích khi nhóm có thiết kế và kiểm thử riêng cho từng implementation. Nếu không có nhu cầu rõ ràng, một baseline duy nhất thường dễ phát hành và bảo trì hơn.

## 9. Xây dựng ma trận kiểm thử Java trong CI/CD

Một kiểm thử chỉ chạy trên build JDK có thể bỏ sót vấn đề ở runtime tối thiểu. Ví dụ compile trên JDK 21 với --release 17, nhưng toàn bộ test cũng chạy trên JDK 21, chưa chứng minh chương trình hoạt động trên Java 17.

Nên tách hai câu hỏi:

1. **Compile target:** compiler có tạo artifact với bytecode/API baseline đã công bố không?
2. **Runtime matrix:** artifact có chạy trên từng Java runtime nằm trong chính sách hỗ trợ không?

Ví dụ thư viện tuyên bố hỗ trợ Java 17 và 21:

| Job CI | JDK dùng để chạy Maven/Gradle | Release compile | Runtime chạy test | Mục tiêu |
|---|---:|---:|---:|---|
| test-java17 | 17 | 17 | 17 | Kiểm tra baseline thấp nhất |
| test-java21 | 21 | 17 | 21 | Kiểm tra runtime mới hơn trong cùng dòng hỗ trợ |
| consumer-check | 17 hoặc 21 | Theo consumer | Theo job | Tải GAV từ repository và build ứng dụng độc lập |

Có thể dùng một ma trận CI tương đương:

~~~yaml
strategy:
  matrix:
    java: [17, 21]

steps:
  - name: Set up Java
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: ${{ matrix.java }}
      cache: maven

  - name: Verify
    run: ./mvnw --batch-mode clean verify
~~~

Ví dụ minh họa cú pháp workflow; trong dự án thực tế, hãy pin action theo chính sách supply-chain của tổ chức. POM phải đặt release compile ở 17. Mỗi job chạy test trên JDK của matrix, do đó job Java 17 thực sự kiểm tra runtime Java 17.

Nếu build JDK và test runtime khác nhau, cấu hình toolchains hoặc forked test JVM tương ứng. Chỉ ghi một ma trận JDK trong workflow chưa đủ nếu các task test thực tế bị cấu hình để chạy bằng một launcher khác.

### 9.1. Test consumer độc lập sau khi publish

Để xác nhận artifact công khai đúng với baseline:

1. Publish release qua quy trình Maven Central đã cấu hình.
2. Chờ Central xác nhận bản phát hành đã sẵn sàng phân giải.
3. Tạo một dự án Maven/Gradle consumer độc lập, không có module publisher trong reactor.
4. Dùng local repository mới hoặc runner sạch để tránh bản mvn install trước đó che giấu lỗi.
5. Khai báo GAV release đã công bố và build/test trên Java tối thiểu.
6. Kiểm tra dependency bắc cầu và ghi nhận kết quả cùng commit/tag nguồn.

Consumer check phát hiện các vấn đề mà unit test trong publisher có thể bỏ qua: POM thiếu dependency, sai scope, thiếu class trong JAR, sai baseline hoặc release chưa thực sự truy cập được.

## 10. Kiểm tra artifact trước khi phát hành

Trước khi publish, có thể thực hiện các kiểm tra có mục tiêu:

| Kiểm tra | Cách làm | Điều cần xác nhận |
|---|---|---|
| JDK build | mvn -version, ./gradlew -version | Build chạy bằng JDK đã chọn |
| POM hiệu lực | mvn help:effective-pom | Release compiler đúng baseline |
| Bytecode | javap -verbose trên class đại diện hoặc công cụ quét artifact | Class file version không vượt baseline |
| API Java nền tảng | Compiler --release | Không tham chiếu API Java mới hơn release mục tiêu |
| Dependency graph | mvn dependency:tree, Gradle dependencies | Dependency bắc cầu phù hợp với baseline |
| Runtime | CI test matrix | Test chạy trên JDK tối thiểu và runtime được hỗ trợ |
| Consumer | Dự án độc lập dùng GAV đã publish | POM/JAR tải được và hoạt động ngoài reactor |
| Tài liệu | Release notes và trang dự án | Baseline Java được công bố rõ ràng |

Có thể bổ sung công cụ kiểm tra API/binary compatibility như Revapi hoặc japicmp để so sánh API của bản phát hành mới với bản cũ. Các công cụ này hỗ trợ phát hiện một số thay đổi ở bề mặt API; chúng không thay thế runtime test, test hành vi và kiểm tra dependency.

## 11. Những lỗi thường gặp và cách xử lý

### Lỗi 1: UnsupportedClassVersionError

**Nguyên nhân:** Có class trong artifact hoặc dependency được biên dịch cho Java mới hơn runtime consumer.

**Kiểm tra:** Đọc major version trong stack trace, kiểm tra bytecode và dependency graph, xác nhận Java thực tế chạy ứng dụng.

**Khắc phục:** Hạ release compile nếu mã và dependency còn hỗ trợ baseline cũ; hoặc nâng runtime consumer và công bố rõ baseline mới. Không sửa bằng cách chỉ đổi version trong POM nếu bytecode vẫn giữ nguyên.

### Lỗi 2: Đặt target thấp nhưng vẫn lỗi NoSuchMethodError

**Nguyên nhân:** Bytecode có thể mang class file version cũ nhưng code tham chiếu API Java mới hoặc dependency được chọn không tương thích.

**Kiểm tra:** Dùng --release, kiểm tra API gọi, dependency mediation và runtime thực tế.

**Khắc phục:** Biên dịch lại với --release phù hợp, chọn dependency tương thích và chạy test trên baseline.

### Lỗi 3: Build thành công trên JDK mới nhưng test không chạy trên JDK tối thiểu

**Nguyên nhân:** CI chỉ cài một JDK mới nhất hoặc test task dùng launcher khác với dự kiến.

**Khắc phục:** Thêm runtime matrix, xác minh launcher thực tế và chạy test trên Java tối thiểu được công bố.

### Lỗi 4: Maven và Gradle tạo artifact khác baseline

**Nguyên nhân:** Maven Compiler Plugin và Gradle JavaCompile có cấu hình release riêng, hoặc một build bỏ sót thuộc tính.

**Khắc phục:** Quản lý baseline tập trung, cấu hình rõ release ở cả hai hệ thống, kiểm tra bytecode và thử consumer bằng cả Maven/Gradle nếu được hỗ trợ.

### Lỗi 5: Thư viện compile target đúng nhưng dependency yêu cầu Java cao hơn

**Nguyên nhân:** --release chỉ kiểm soát API Java nền tảng của mã đang compile; nó không hạ bytecode hay API của dependency đã đóng gói riêng.

**Khắc phục:** Chọn phiên bản dependency phù hợp, hoặc nâng baseline có chủ đích và thông báo cho consumer.

## 12. Bài tập tình huống

Một nhóm phát hành thư viện report-client với các quyết định:

- Build runner cài JDK 21.
- POM khai báo maven.compiler.target bằng 17.
- CI chỉ chạy test trên JDK 21.
- Dependency pdf-engine vừa được nâng lên phiên bản mới, nhưng chưa xác minh Java tối thiểu.
- Tài liệu ghi “Requires Java 17+”.

Hãy đánh giá:

1. Chỉ khai báo target=17 trên JDK 21 đã bảo đảm compiler không dùng API chỉ có từ Java 21 chưa?
2. Vì sao test thành công trên JDK 21 chưa chứng minh artifact chạy được trên Java 17?
3. Dependency pdf-engine cần được kiểm tra những thông tin gì?
4. Cần thay cấu hình compiler như thế nào để thể hiện rõ Java release 17?
5. CI nên có job nào để kiểm chứng baseline?
6. Nếu dependency chỉ hỗ trợ Java 21, nhóm có những lựa chọn nào?

**Gợi ý:** source/target riêng lẻ không giới hạn đầy đủ API nền tảng; nên dùng release=17 hoặc options.release=17. Cần test runtime Java 17 thực tế, kiểm tra bytecode và dependency graph. Nếu dependency không hỗ trợ 17, phải chọn bản tương thích hoặc nâng baseline thư viện và công bố đây là thay đổi yêu cầu runtime.

Trước khi xuất bản thư viện JVM lên Maven Central, hãy coi **Java baseline là một phần của hợp đồng với consumer**. Cấu hình compiler chỉ là bước đầu; một release đáng tin cậy cần bytecode đúng, API nền tảng phù hợp, dependency bắc cầu tương thích, runtime tests trên phiên bản tối thiểu và một dự án consumer độc lập có thể tải rồi sử dụng artifact.
