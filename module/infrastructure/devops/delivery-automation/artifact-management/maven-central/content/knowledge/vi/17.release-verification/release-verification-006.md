# Dùng dự án tiêu thụ độc lập để kiểm tra API và phụ thuộc bắc cầu

## 1. Mục tiêu của consumer verification

Một thư viện build thành công trong repository của chính nó chưa chắc đã sử dụng được sau khi phát hành. Trong project gốc, mã nguồn có thể nhìn thấy class từ module khác, artifact vừa được cài vào local Maven repository hoặc dependency đã có sẵn trong cache. Những điều kiện đó có thể che giấu lỗi đóng gói và lỗi metadata.

**Consumer project độc lập** là project nhỏ được tạo bên ngoài source repository và build reactor của thư viện. Project chỉ khai báo tọa độ GAV đã phát hành, tải artifact từ Maven Central, rồi biên dịch và chạy mã sử dụng API công khai.

Cách kiểm tra này trả lời ba câu hỏi:

1. **Resolve:** consumer có tải được đúng GAV và POM từ repository công khai không?
2. **API:** mã nguồn consumer có biên dịch và gọi được API mà release công bố không?
3. **Dependencies:** dependency bắc cầu có được khai báo, resolve đúng scope và có mặt khi chạy không?

~~~mermaid
flowchart LR
    A["Release project"] --> B["Build / test / package"]
    B --> C["Publish GAV lên Maven Central"]
    C --> D["Consumer project độc lập"]
    D --> E["Resolve POM + JAR"]
    E --> F["Compile API smoke test"]
    F --> G["Resolve transitive dependencies"]
    G --> H["Run integration test"]
    H --> I{"Pass?"}
    I -->|Có| J["Ghi nhận release evidence"]
    I -->|Không| K["Điều tra POM / API / artifact"]
~~~

Consumer test phải chạy như một người dùng bên ngoài. Project kiểm thử không nằm trong cùng Maven multi-module reactor, không tham chiếu thư mục target/classes của thư viện và không dùng lệnh mvn install để cài bản build local rồi vô tình kiểm tra nhầm artifact.

## 2. Chuẩn bị thông tin release cần kiểm tra

| Thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| groupId | com.example.libs | Xác định namespace |
| artifactId | slugify-core | Xác định thư viện |
| version | 1.2.0 | Chốt đúng bản phát hành |
| GAV | com.example.libs:slugify-core:1.2.0 | Dependency consumer sẽ khai báo |
| JDK hỗ trợ | 17 và 21 | Chọn JDK để compile/run consumer |
| API cần kiểm tra | Slugifier.slugify(String) | Xác nhận API công khai |
| Transitive dependency chính | ICU4J | Kiểm tra dependency từ POM |

Tọa độ trên là ví dụ minh họa. Thay bằng GAV thực tế đã được publish. Nên lấy thông tin từ POM và release record đã phát hành, không đoán version dựa trên tên tag hoặc source tree.

### 2.1. Xác nhận artifact có trên Maven Central

Sau khi Portal báo deployment PUBLISHED, kiểm tra trực tiếp repository path:

~~~text
https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/
~~~

Kiểm tra POM và JAR:

~~~bash
curl --fail --silent --show-error --head https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.pom
curl --fail --silent --show-error --head https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.jar
~~~

HTTP thành công cho biết file có thể truy cập tại repository path. Nếu chưa thấy ngay sau publish, chờ đồng bộ repository rồi thử lại. Chỉ mục tìm kiếm Central có thể cập nhật trễ hơn repository; direct URL và consumer resolution hữu ích hơn kết quả Search trong giai đoạn này.

## 3. Tạo Maven consumer project riêng

### 3.1. Cấu trúc thư mục

Tạo thư mục mới nằm ngoài repository của thư viện:

~~~text
slugify-consumer/
├── pom.xml
└── src/
    └── test/
        └── java/
            └── consumer/
                └── PublishedLibraryTest.java
~~~

Project chỉ phụ thuộc vào tọa độ công khai. Không thêm source folder của thư viện, không khai báo module path tới build output và không dùng dependency dạng systemPath.

### 3.2. Khai báo dependency trong POM

Ví dụ pom.xml:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example.consumer</groupId>
  <artifactId>slugify-consumer</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <junit.version>5.11.4</junit.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.example.libs</groupId>
      <artifactId>slugify-core</artifactId>
      <version>1.2.0</version>
    </dependency>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Trong ví dụ này, slugify-core là dependency được kiểm tra; JUnit chỉ phục vụ test consumer. Consumer không khai báo trực tiếp ICU4J. Nếu implementation của thư viện cần ICU4J, dependency đó phải được resolve từ POM đã publish.

Không thêm repository trỏ về thư mục build local. Maven mặc định sử dụng Maven Central cho dependency release công khai. Nếu công ty có mirror trong settings.xml, cần nhận biết mirror đó có đang thay thế Central hay không.

### 3.3. Viết API smoke test

Giả sử release công bố method public sau:

~~~text
com.example.libs.Slugifier.slugify(String): String
~~~

Consumer test chỉ import API public:

~~~java
package consumer;

import com.example.libs.Slugifier;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PublishedLibraryTest {
    @Test
    void publicApiCanBeCompiledAndInvoked() {
        assertEquals("munchen", Slugifier.slugify("München"));
    }
}
~~~

Phần cài đặt trong ví dụ thư viện chỉ minh họa. Trong consumer project thật, không chép class Slugifier vào source tree; chỉ import class từ dependency đã tải về.

Test này kiểm tra class public có nằm trong JAR, method và kiểu dữ liệu có đúng API công bố, compiler có đưa JAR vào classpath và JVM có nạp được thư viện cùng dependency của nó hay không.

Nếu API thay đổi tên package, chữ ký method hoặc class không được đóng gói, consumer compile sẽ thất bại. Nếu dependency runtime bị thiếu, test có thể compile nhưng lỗi khi thực thi, ví dụ NoClassDefFoundError hoặc ClassNotFoundException.

## 4. Chạy Maven consumer với local repository sạch

### 4.1. Cô lập cache

Maven lưu artifact đã tải trong local repository, thường là ~/.m2/repository. Nếu bản release cũ hoặc artifact local đã tồn tại, build có thể thành công mà không tải file từ Central.

Chỉ định local repository mới dành riêng cho consumer test:

~~~bash
mvn --batch-mode --no-transfer-progress -U -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

Thư mục .m2-consumer-repository nằm cạnh pom.xml, không nằm trong target/, vì vậy Maven clean không xóa cache kiểm thử giữa các phase. Thêm thư mục này vào .gitignore.

Để kiểm tra sạch hoàn toàn, xóa đúng cache consumer rồi chạy lại:

~~~bash
rm -rf .m2-consumer-repository
mvn --batch-mode --no-transfer-progress -U -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

Chỉ xóa cache riêng của consumer project, không cần xóa toàn bộ ~/.m2/repository của máy phát triển.

Trên PowerShell:

~~~powershell
Remove-Item -Recurse -Force .\.m2-consumer-repository -ErrorAction SilentlyContinue
mvn --batch-mode --no-transfer-progress -U -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

### 4.2. Kiểm tra Maven settings và mirror

Maven có thể tải dependency qua repository mirror của công ty. Khi mục tiêu là kiểm tra khả năng tải từ Maven Central công khai, hãy xem effective settings:

~~~bash
mvn help:effective-settings -Doutput=effective-settings.xml
~~~

Kiểm tra phần mirrors trong file kết quả. Nếu mirror nội bộ được cấu hình, consumer test có thể chứng minh thư viện có trong mirror đó nhưng chưa chắc artifact tải trực tiếp được từ Central.

Trong môi trường cần kiểm tra Central độc lập, dùng settings/global settings thử nghiệm không khai báo mirror nội bộ hoặc chạy trong CI runner không áp dụng mirror công ty. Không đưa credential repository nội bộ vào project consumer.

### 4.3. Xác nhận test thật sự chạy

~~~bash
mvn --batch-mode --no-transfer-progress -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

Kiểm tra Maven tải POM/JAR, test compile thành công, Surefire thực thi test và không có lỗi nạp dependency runtime.

BUILD SUCCESS chỉ có ý nghĩa khi test thực sự được phát hiện và chạy. Nếu Surefire báo Tests run: 0, cấu hình test chưa chứng minh API hoạt động; kiểm tra tên class, vị trí source và test provider.

## 5. Kiểm tra phụ thuộc bắc cầu bằng Maven

### 5.1. Xem cây dependency

Một thư viện có thể khai báo dependency mà consumer không cần thêm trực tiếp. Maven đọc POM đã publish và tự resolve các dependency bắc cầu.

Ví dụ slugify-core dùng ICU4J nội bộ. Consumer chỉ khai báo slugify-core, nhưng dependency tree dự kiến có thể hiển thị:

~~~text
org.example.consumer:slugify-consumer:jar:1.0.0
\- com.example.libs:slugify-core:jar:1.2.0:compile
   \- com.ibm.icu:icu4j:jar:<version-from-published-pom>:compile
~~~

Chạy và lọc dependency:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=com.ibm.icu:icu4j
mvn dependency:tree -Dverbose
~~~

Nếu dependency bắc cầu không xuất hiện, kiểm tra POM đã publish, scope, optional flag và exclusions. Không tự thêm dependency trực tiếp vào consumer chỉ để làm test xanh trước khi xác định POM thư viện có khai báo đúng hay không.

### 5.2. Hiểu scope

| Scope trong POM thư viện | Consumer compile | Consumer runtime | Có truyền tiếp? |
| --- | --- | --- | --- |
| compile | Có | Có | Có |
| runtime | Không cần cho compile của consumer | Có | Có |
| provided | Có trong compile của project khai báo | Thường không được đưa vào runtime consumer | Không truyền như dependency runtime thông thường |
| test | Không | Không | Không |
| system | Phụ thuộc đường dẫn local, không phù hợp phát hành công khai | Không đáng tin cậy | Không nên dùng cho thư viện Central |

Một lỗi thường gặp là thư viện dùng class của dependency trong public API nhưng khai báo dependency đó với scope runtime hoặc provided. Consumer có thể tải JAR nhưng không compile được khi cần tham chiếu kiểu public đó.

Nếu dependency chỉ được dùng bên trong implementation, runtime có thể phù hợp; consumer vẫn cần dependency có mặt khi chạy. Nếu dependency xuất hiện trong public method signature, generic type, superclass hoặc annotation mà consumer cần truy cập, phải kiểm tra nó có trên compile classpath đúng cách.

### 5.3. Kiểm tra version conflict

Consumer thường có nhiều dependency cùng yêu cầu các version khác nhau của một thư viện. Maven áp dụng dependency mediation để chọn version cuối cùng.

~~~bash
mvn dependency:tree -Dverbose
~~~

Tìm các dòng omitted for conflict hoặc dependency bị loại. Kiểm tra version thực tế được chọn và xác định nó có tương thích với slugify-core không.

Nếu thư viện cần version dependency cụ thể để hoạt động, POM publish phải khai báo dependency/version hợp lý. Nếu consumer chủ động override version bằng dependencyManagement, ghi nhận đó là một kịch bản riêng.

### 5.4. Kiểm tra effective POM

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Dùng file này để kiểm tra dependency, scope và plugin thực tế. Khi điều tra POM của thư viện đã publish, tải POM từ Central rồi so sánh với metadata trong source repository. POM publish mới là dữ liệu Maven consumer nhận được.

## 6. Kiểm tra runtime classpath

Compile thành công chưa chứng minh thư viện hoạt động khi chạy. Một số dependency chỉ được cần ở runtime; một số lỗi chỉ xuất hiện khi class được nạp hoặc method được gọi.

Lấy runtime classpath bằng Maven Dependency Plugin:

~~~bash
mvn dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -Dmdep.includeScope=runtime
~~~

Kiểm tra file classpath có chứa dependency bắc cầu dự kiến. Nếu test chạy bằng Surefire, Maven đã dựng test classpath theo dependency scopes; API smoke test ở trên cũng kiểm tra runtime thực tế.

| Lỗi | Ý nghĩa có thể gặp | Kiểm tra |
| --- | --- | --- |
| NoClassDefFoundError | Class cần ở runtime không có trên classpath hoặc khởi tạo thất bại | dependency tree, scope và exclusions |
| ClassNotFoundException | Classloader không tìm thấy class | Runtime classpath và artifact dependency |
| NoSuchMethodError | Version được resolve không có method mong đợi | Dependency mediation và version conflict |
| NoSuchFieldError | Binary tham chiếu field không có trong class đã nạp | Version thực tế và compatibility |
| NoSuchMethodException | Reflection tìm method không tồn tại | API/version và tên method |
| UnsupportedClassVersionError | Bytecode dùng Java version cao hơn runtime | Compiler release, JDK build và JDK chạy |

Khi test thất bại, ghi lại dependency tree và Java runtime version. Stack trace không có classpath thực tế thường chưa đủ để xác định lỗi đến từ release hay dependency override của consumer.

## 7. Tạo Gradle consumer project độc lập

### 7.1. Cấu trúc và cấu hình

Tạo thư mục mới, không đặt trong Gradle composite build hoặc multi-project build của thư viện:

~~~text
slugify-gradle-consumer/
├── settings.gradle.kts
├── build.gradle.kts
└── src/test/java/consumer/PublishedLibraryTest.java
~~~

settings.gradle.kts:

~~~kotlin
rootProject.name = "slugify-gradle-consumer"
~~~

build.gradle.kts:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Không khai báo mavenLocal() trong consumer verification. Nếu có repository nội bộ trong init script hoặc settings plugin, kiểm tra chúng trước khi kết luận dependency được tải trực tiếp từ Central.

### 7.2. Test API và chạy build

PublishedLibraryTest.java có thể dùng cùng API contract:

~~~java
package consumer;

import com.example.libs.Slugifier;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PublishedLibraryTest {
    @Test
    void releasedApiWorksForConsumer() {
        assertEquals("munchen", Slugifier.slugify("München"));
    }
}
~~~

Linux/macOS, dùng Gradle user home riêng:

~~~bash
GRADLE_USER_HOME="$PWD/.gradle-consumer-home" ./gradlew --no-daemon --no-build-cache --refresh-dependencies clean test
~~~

Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = "$PWD/.gradle-consumer-home"
.\gradlew.bat --no-daemon --no-build-cache --refresh-dependencies clean test
~~~

Gradle user home mới giúp tránh dùng dependency cache cũ và init script của user profile thông thường. Wrapper có thể tải distribution vào thư mục này trong lần đầu chạy. Thêm .gradle-consumer-home/ vào .gitignore.

### 7.3. Xem dependency graph

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency icu4j --configuration runtimeClasspath
~~~

Các task này cho biết dependency đến từ đâu, version nào được chọn và có conflict resolution hay không. Nếu dependency bắc cầu không xuất hiện, kiểm tra POM publish, Gradle module metadata nếu được phát hành, exclusions và configuration của dependency.

## 8. Kiểm tra API và implementation dependency trong Gradle

Với thư viện được build bằng Gradle Java Library Plugin, cách khai báo dependency ảnh hưởng đến metadata consumer nhìn thấy:

| Configuration của thư viện | Ý nghĩa với consumer |
| --- | --- |
| api | Dependency nằm trên compile classpath consumer và được truyền như API dependency |
| implementation | Dependency cần cho implementation; không lộ như API compile dependency nhưng có mặt ở runtime |
| runtimeOnly | Chỉ cần khi chạy; không có trên compile classpath |
| compileOnly | Có khi compile thư viện nhưng không tự truyền vào runtime consumer |

Nếu public API của thư viện trả về kiểu JsonNode của Jackson, dependency cung cấp kiểu đó cần được công bố phù hợp với API. Nếu thư viện chỉ dùng Jackson bên trong và public API không nhắc tới kiểu Jackson, dependency implementation có thể phù hợp hơn.

Consumer test phát hiện metadata không phản ánh đúng nhu cầu:

- Compile fail khi public signature cần dependency nhưng compile classpath không có.
- Runtime fail khi implementation cần dependency nhưng runtime classpath thiếu.
- Consumer phải tự khai báo dependency mà lẽ ra thư viện cần truyền qua POM/module metadata.

Không nên sửa consumer bằng cách thêm tùy tiện mọi dependency bắc cầu. Trước tiên xác định thư viện có công bố dependency đúng trong POM/Gradle Module Metadata hay không.

## 9. Kiểm tra nhiều JDK và API tương thích

Consumer project nên chạy với JDK tối thiểu mà thư viện công bố hỗ trợ và ít nhất một JDK mới hơn trong ma trận kiểm thử.

| Consumer JDK | Điều cần xác nhận |
| --- | --- |
| JDK 17 | Artifact không dùng bytecode mới hơn, API chạy được trên baseline |
| JDK 21 | Không có lỗi runtime do thay đổi JVM hoặc dependency |
| JDK mới nhất được dự án hỗ trợ | Phát hiện vấn đề tương thích với môi trường consumer hiện tại |

Đặt maven.compiler.release tương ứng với JDK mục tiêu. Với Gradle, cấu hình toolchain và options.release để build consumer bằng mức Java đã chọn.

Consumer source compile phát hiện nhiều lỗi API như class/method biến mất hoặc chữ ký thay đổi. Tuy nhiên, source test mới không phát hiện được mọi binary incompatibility với consumer đã compile từ release trước.

Nếu thư viện cam kết giữ binary compatibility, bổ sung fixture consumer đã biên dịch với version trước rồi chạy fixture đó với release mới. Công cụ kiểm tra API/binary compatibility chuyên dụng cũng nên chạy ở pipeline của thư viện; consumer test là lớp xác nhận bổ sung ở phía người dùng.

## 10. Tránh các nguồn gây kết quả giả

| Nguồn gây nhiễu | Vì sao làm test không còn độc lập | Cách xử lý |
| --- | --- | --- |
| Cùng Maven reactor | Consumer có thể resolve module đang build thay vì release đã publish | Đặt consumer ở repository/thư mục riêng |
| mvn install | Local Maven repository có thể chứa artifact chưa publish | Dùng GAV release và local repository sạch |
| mavenLocal() | Gradle có thể lấy artifact local thay vì Central | Không khai báo mavenLocal() |
| Cache cũ | Artifact cũ che giấu lỗi publish hoặc version sai | Maven repo riêng, Gradle user home riêng |
| Maven mirror nội bộ | Build có thể tải từ mirror thay vì Central | Kiểm tra effective settings hoặc dùng settings không có mirror |
| Version SNAPSHOT | Snapshot metadata và cache khác release bất biến | Kiểm tra version release chính xác |
| systemPath | Consumer phụ thuộc file trên máy thay vì artifact công khai | Dùng dependency GAV |
| Repository nội bộ trong Gradle init script | Resolution có thể đi qua nguồn khác | Kiểm tra init scripts và repository configuration |
| Dependency khai báo trực tiếp trong consumer | Có thể che giấu dependency thiếu trong POM thư viện | Chỉ khai báo thư viện cần test và dependency test framework |

Đặc biệt, đừng chạy mvn install cho thư viện trước consumer test. Mục tiêu là chứng minh Maven Central có thể cung cấp đúng artifact và metadata.

## 11. Đọc kết quả và xử lý lỗi

| Kết quả | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Could not find artifact | GAV sai, version chưa sync hoặc release chưa published | Kiểm tra Portal state, repository path, POM URL |
| POM tải được nhưng JAR thiếu | Bundle publish thiếu artifact hoặc classifier sai | Kiểm tra danh sách component và repository directory |
| Consumer compile không tìm thấy class | JAR thiếu class hoặc API package thay đổi | Kiểm tra jar tf, public API và version |
| Consumer compile không tìm thấy kiểu dependency | POM scope/API metadata không truyền dependency cần thiết | dependency tree, POM và Gradle api/implementation |
| Test compile pass nhưng runtime fail | Thiếu runtime dependency hoặc version conflict | Runtime tree/classpath và exclusions |
| Resolve nhầm version | Dependency mediation hoặc constraint khác override | Maven dependency tree verbose / Gradle dependencyInsight |
| JDK báo unsupported class version | Artifact build bằng Java mới hơn baseline | Kiểm tra bytecode target và JDK matrix |
| Chỉ CI fail, máy local pass | Cache, settings mirror, JDK hoặc init script khác nhau | Lưu effective settings, Gradle info và toolchain |
| Search chưa thấy nhưng direct URL tải được | Search index chưa cập nhật | Thử resolve GAV trực tiếp và chờ index |
| Checksum/signature tải được nhưng consumer fail | File có thể toàn vẹn nhưng API/dependency metadata không đúng | Chạy compile/runtime smoke test và xem POM |

Khi điều tra, giữ lại GAV, repository URL, JDK/Maven/Gradle version, cache path, dependency tree/graph, effective POM hoặc POM tải từ Central, compile/test output và stack trace runtime.

## 12. Checklist release verification

### Consumer project
- [ ] Project consumer nằm ngoài repository và build reactor của thư viện.
- [ ] Dependency chỉ dùng GAV release đã publish.
- [ ] Không dùng mvn install, mavenLocal() hoặc systemPath.
- [ ] Cache Maven/Gradle được cô lập hoặc làm sạch.
- [ ] Đã kiểm tra repository/mirror thực tế.

### API
- [ ] Consumer compile được với public API.
- [ ] Có test gọi method/constructor/extension được công bố.
- [ ] Test thực sự chạy, không phải Tests run: 0.
- [ ] Runtime không có NoClassDefFoundError, NoSuchMethodError hoặc lỗi class loading.
- [ ] Đã chạy trên JDK baseline và các JDK hỗ trợ cần thiết.

### Dependencies
- [ ] Dependency tree/graph có đủ transitive dependencies.
- [ ] Scope/configuration phù hợp với compile và runtime.
- [ ] Không có version conflict ngoài dự kiến.
- [ ] Consumer không phải khai báo thủ công dependency mà library phải công bố.
- [ ] POM/Gradle metadata tải từ Central được kiểm tra khi có nghi ngờ.

### Bằng chứng release
- [ ] Lưu GAV, deployment ID và thời điểm test.
- [ ] Lưu repository URL và toolchain version.
- [ ] Lưu log compile/test và dependency tree.
- [ ] Ghi rõ kết quả PASS/FAIL và lỗi còn tồn tại.
- [ ] Chỉ xác nhận consumer-ready sau khi API và dependency runtime đều được kiểm chứng.

## 13. Bài tập thực hành

1. Tạo Maven consumer project ở thư mục/repository riêng và khai báo một dependency GAV đã publish.
2. Xóa local repository riêng của consumer rồi chạy Maven clean verify. Ghi lại POM/JAR được tải từ repository nào.
3. Viết test gọi một method public. Tạo lỗi tên method trong test và quan sát compiler báo lỗi.
4. Chạy Maven dependency:tree và xác định dependency bắc cầu mà consumer không khai báo trực tiếp.
5. Thử thay scope của một dependency trong bản thử nghiệm từ compile sang runtime; giải thích khác biệt compile classpath và runtime classpath.
6. Tạo Gradle consumer dùng mavenCentral(), chạy với Gradle user home riêng và kiểm tra runtimeClasspath.
7. Thêm dependency trực tiếp vào consumer để làm test xanh khi POM thư viện thiếu transitive dependency; bỏ dependency đó và giải thích vì sao kết quả ban đầu là giả.
8. Chạy consumer test trên hai JDK được hỗ trợ và ghi lại khác biệt.
9. Tạo dependency conflict có chủ đích rồi dùng Maven dependency tree verbose hoặc Gradle dependencyInsight để giải thích version được chọn.
10. Viết release verification record gồm GAV, repository URL, cache strategy, JDK, API test, dependency graph và kết quả cuối.

## 14. Câu hỏi tự đánh giá

1. Vì sao consumer project phải nằm ngoài Maven reactor của thư viện?
2. mvn install có thể làm sai lệch kết quả kiểm tra release như thế nào?
3. Làm thế nào chứng minh consumer đang resolve artifact từ Maven Central thay vì mirror hoặc local cache?
4. Consumer compile test phát hiện được những dạng lỗi API nào?
5. Vì sao compile pass nhưng runtime vẫn có thể gặp NoClassDefFoundError?
6. dependency:tree giúp phát hiện lỗi metadata và dependency conflict ra sao?
7. Scope compile, runtime, provided và test ảnh hưởng thế nào đến consumer?
8. Trong Gradle Java Library Plugin, api khác implementation ở điểm nào?
9. Vì sao không nên thêm thủ công dependency bắc cầu vào consumer chỉ để làm test pass?
10. Một release đã PUBLISHED cần những kiểm tra consumer nào trước khi kết luận có thể sử dụng ổn định?

## Tài liệu tham khảo

- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency scopes, transitivity và dependency mediation.
- Apache Maven — [Maven Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): xem cây dependency và lọc dependency.
- Apache Maven — [Settings Reference](https://maven.apache.org/settings.html): local repository, mirrors và cấu hình settings.
- Apache Maven — [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): cấu hình release/JDK mục tiêu cho consumer compile.
- Apache Maven — [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): thực thi test trong Maven lifecycle.
- Gradle — [Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): khai báo Maven Central và thứ tự repository.
- Gradle — [Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependency report và dependencyInsight.
- Gradle — [The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): khác biệt api/implementation và metadata của thư viện.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu artifact và metadata trước khi consumer tải.

