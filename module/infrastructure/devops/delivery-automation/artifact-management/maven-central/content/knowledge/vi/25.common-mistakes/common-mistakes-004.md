# Chỉ kiểm tra JAR chính mà bỏ qua POM và phụ thuộc bắc cầu

Một thư viện JVM có thể tạo ra JAR hoàn chỉnh, chạy unit test thành công và được Central Publisher Portal chấp nhận, nhưng vẫn khiến người dùng không compile hoặc không chạy được ứng dụng. Nguyên nhân thường nằm ở POM: dependency bị thiếu, khai báo sai scope, version không tương thích hoặc dependency bắc cầu không thể resolve.

JAR chứa bytecode và resource của chính component. POM mô tả tọa độ, metadata và các dependency mà build tool của consumer cần resolve. Nếu chỉ mở JAR để xem class, kiểm tra checksum hoặc chạy một bài test nội bộ, nhóm phát hành mới kiểm tra được một phần của hợp đồng phân phối.

Bài thuộc chương **Sai lầm thường gặp**, tập trung vào việc kiểm tra đồng thời artifact và dependency graph. Nội dung bao gồm vai trò của POM, cách Maven truyền dependency bắc cầu, ảnh hưởng của scope và version mediation, cách Gradle sinh POM, cách phát hiện dependency bị thiếu và cách kiểm thử bằng một consumer project độc lập.

## 1. Vì sao JAR chính chưa đủ để chứng minh release dùng được?

Giả sử thư viện `order-client:2.1.0` có các lớp public như:

~~~java
package org.example.orders;

import com.fasterxml.jackson.databind.JsonNode;

public interface OrderClient {
    JsonNode findOrder(String orderId);
}
~~~

JAR có thể chứa đầy đủ `OrderClient.class`. Nhưng kiểu `JsonNode` đến từ Jackson. Nếu POM không khai báo dependency tương ứng, Maven consumer chỉ tải `order-client` và không có Jackson trên compile classpath. Consumer có thể gặp lỗi `package com.fasterxml.jackson.databind does not exist` hoặc `class file for ... not found`.

Một trường hợp khác: public API chỉ dùng kiểu của chính thư viện, nhưng implementation gọi một class từ HTTP client ở runtime. Nếu POM không khai báo runtime dependency, consumer có thể compile thành công rồi gặp `NoClassDefFoundError` khi gọi phương thức.

Đây là hai lỗi khác nhau:

- **Compile-time failure:** dependency cần để biên dịch mã consumer hoặc phân tích public API không có trên compile classpath.
- **Runtime failure:** dependency cần để thực thi code của thư viện không có trên runtime classpath.

Một bài kiểm tra chỉ chạy `jar tf` hoặc chỉ kiểm tra JAR có tồn tại không phát hiện được các lỗi này.

### 1.1. Release là một tập hợp file và metadata

Với một thư viện JAR phát hành lên Maven Central, cần xem xét tối thiểu:

| Thành phần | Vai trò | Lỗi nếu bỏ qua |
|---|---|---|
| Main JAR | Bytecode và resource của thư viện | Thiếu class, resource hoặc service descriptor |
| POM | GAV, metadata và dependency graph | Consumer không resolve đúng dependency |
| Sources JAR | Mã nguồn để IDE điều hướng và người dùng đọc | Thiếu hoặc không khớp với binary |
| Javadoc JAR | Tài liệu API | IDE và consumer không có tài liệu API |
| GPG/PGP signature | Xác minh nguồn gốc và tính toàn vẹn | Deployment thiếu chữ ký |
| Checksum | Phát hiện file thay đổi hoặc truyền tải lỗi | Bundle thiếu checksum theo yêu cầu |

Sonatype yêu cầu POM trong deployment và khuyến nghị mạnh khai báo chính xác dependency để build tool có thể resolve dependency bắc cầu. Với component có packaging khác `pom`, Central yêu cầu sources và Javadoc JAR; các file được deploy phải có chữ ký GPG/PGP và checksum theo yêu cầu hiện hành. Xem tài liệu Requirements của Sonatype trước mỗi thay đổi quy trình phát hành.

### 1.2. Kiểm tra bundle khác với kiểm tra khả năng tiêu thụ

Hai câu hỏi cần được trả lời riêng:

1. Bundle có đúng file, đúng GAV, POM, sources/Javadoc, chữ ký và checksum không?
2. Consumer chỉ khai báo dependency công khai có thể compile và chạy được không?

Câu hỏi thứ nhất kiểm tra tính đầy đủ của publication. Câu hỏi thứ hai kiểm tra hợp đồng mà người dùng thực sự nhận được. Không thể dùng kết quả của câu hỏi thứ nhất để thay thế câu hỏi thứ hai.

## 2. POM là hợp đồng dependency với consumer

Khi consumer khai báo một dependency Maven, Maven đọc POM của artifact để biết các dependency mà artifact đó yêu cầu. Quá trình này lặp lại qua các POM phụ thuộc để hình thành dependency graph.

Ví dụ consumer chỉ khai báo:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

Nếu POM của `order-client` khai báo dependency đúng, Maven tự resolve các thư viện cần thiết. Consumer không phải tự đoán rằng `order-client` cần Jackson, HTTP client hoặc logging API nào.

Nếu POM thiếu dependency, JAR không thể tự khai báo cho Maven biết những artifact cần tải. Bytecode có thể tham chiếu class bên ngoài, nhưng build tool không đọc bytecode để tự suy ra toàn bộ dependency contract.

### 2.1. Khai báo dependency mà source trực tiếp sử dụng

Một thư viện nên khai báo trực tiếp những dependency mà code của nó trực tiếp sử dụng, kể cả khi dependency đó hiện đang được một dependency khác kéo vào bắc cầu.

Ví dụ, `order-client` gọi trực tiếp API của `jackson-databind`, nhưng chỉ khai báo `http-transport`, trong khi phiên bản hiện tại của `http-transport` tình cờ phụ thuộc Jackson. Nếu bản `http-transport` tương lai bỏ Jackson hoặc thay đổi dependency graph, `order-client` có thể không compile hoặc chạy được nữa.

Khai báo dependency trực tiếp giúp:

- POM phản ánh đúng nhu cầu của component.
- Dependency graph ít phụ thuộc vào chi tiết triển khai của thư viện khác.
- Việc nâng cấp dependency dễ review hơn.
- `mvn dependency:tree` và POM trở thành tài liệu hữu ích cho consumer.

Không dựa vào dependency bắc cầu như một cách khai báo ngầm cho thư viện mà code của mình trực tiếp sử dụng.

### 2.2. Dependency trong POM phải phản ánh đúng artifact được phát hành

Nếu thư viện đã shade một dependency vào JAR, POM có thể không cần khai báo lại dependency đó như một artifact runtime riêng. Ngược lại, nếu JAR chỉ tham chiếu class bên ngoài mà không đóng gói class đó, POM cần mô tả dependency để consumer tải được.

Hãy xem POM và nội dung JAR cùng nhau. Không thể quyết định dependency chỉ bằng cách nhìn file `pom.xml` hoặc chỉ bằng cách kiểm tra danh sách class trong JAR.

## 3. Hiểu dependency bắc cầu qua một ví dụ

Giả sử dependency graph của `order-client` như sau:

~~~text
consumer-app
  |
  +-- org.example:order-client:2.1.0
        |
        +-- org.example:order-api:2.1.0
        |
        +-- com.example.http:http-transport:4.3.0
              |
              +-- com.fasterxml.jackson.core:jackson-core:2.17.0
              |
              +-- org.slf4j:slf4j-api:2.0.13
~~~

Consumer chỉ khai báo `order-client`. Maven đọc POM của `order-client`, sau đó đọc POM của `http-transport` và tiếp tục resolve dependency của nó.

Nếu POM `order-client` thiếu `http-transport`, các dependency phía dưới cũng không xuất hiện chỉ vì bytecode của JAR có tham chiếu tới chúng.

Nếu POM `http-transport` khai báo sai dependency hoặc sai version, lỗi có thể xuất hiện ở tầng sâu hơn trong graph. Vì vậy, cần kiểm tra cả dependency trực tiếp và dependency bắc cầu.

### 3.1. Dependency graph có thể có nhiều nhánh

Một dependency có thể được kéo vào từ nhiều đường khác nhau:

~~~text
order-client
  |
  +-- http-transport
  |     |
  |     +-- jackson-core:2.16.1
  |
  +-- json-support
        |
        +-- jackson-core:2.17.0
~~~

Maven phải chọn một version khi cùng một tọa độ xuất hiện nhiều lần. Nếu nhóm chỉ kiểm tra rằng `jackson-core` có mặt trong JAR hoặc local repository, nhóm có thể bỏ qua việc consumer thực tế nhận version nào.

## 4. Không nhầm dependencyManagement với dependencies

Một lỗi POM phổ biến là đưa tọa độ vào `dependencyManagement` rồi nghĩ rằng dependency đã được thêm vào classpath của consumer.

`dependencyManagement` quản lý thông tin dependency như version và scope khi dependency được khai báo. Nó không tự thêm tất cả artifact trong danh sách vào dependency graph.

Ví dụ:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Đoạn trên chỉ quản lý version cho dependency khi nó được khai báo ở nơi phù hợp. Nếu thư viện thực sự cần Jackson, cần có dependency trong phần `<dependencies>`:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.0</version>
    </dependency>
</dependencies>
~~~

### 4.1. BOM cũng không tự đưa dependency vào classpath

Consumer có thể import BOM để dùng version thống nhất:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>order-platform-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Sau đó consumer vẫn khai báo thư viện cần dùng:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>order-client</artifactId>
    </dependency>
</dependencies>
~~~

Nếu BOM quản lý version của một dependency nhưng POM thư viện không khai báo dependency đó, import BOM không làm dependency tự xuất hiện.

## 5. Chọn scope đúng để consumer có classpath phù hợp

Scope ảnh hưởng đến classpath và khả năng dependency được truyền sang project sử dụng thư viện.

| Scope | Ý nghĩa chính | Ảnh hưởng tới consumer |
|---|---|---|
| `compile` | Cần khi compile và sử dụng project | Được truyền theo dependency graph; có mặt trên compile/runtime classpath theo quy tắc Maven |
| `runtime` | Không cần compile source của thư viện nhưng cần khi chạy | Được truyền cho runtime của consumer, không có trên compile classpath |
| `provided` | Có khi compile/test nhưng môi trường chạy được kỳ vọng cung cấp | Không được truyền như dependency thông thường tới consumer |
| `test` | Chỉ phục vụ test của chính project | Không được truyền như dependency của consumer |
| `system` | Lấy JAR từ đường dẫn file cục bộ | Không tải từ repository và không phù hợp cho thư viện public có thể tái lập |

`optional` là thuộc tính của dependency, không phải một scope riêng. `import` chỉ dùng với dependency type `pom` trong `dependencyManagement`.

### 5.1. Compile dependency và runtime dependency

Nếu public method của thư viện nhận hoặc trả về class từ dependency khác, consumer thường cần dependency đó trên compile classpath.

Ví dụ:

~~~java
public interface OrderClient {
    com.fasterxml.jackson.databind.JsonNode find(String orderId);
}
~~~

Nếu `jackson-databind` bị khai báo với scope `runtime`, consumer có thể tải dependency khi chạy nhưng không có class trên compile classpath để biên dịch đoạn code sử dụng API trên. Trường hợp này thường cần scope `compile`.

Ngược lại, nếu dependency chỉ được dùng bên trong method body và không xuất hiện trong public API, có thể phù hợp với `runtime` nếu không cần compile consumer với type của dependency đó.

### 5.2. Không dùng provided để che dependency cần thiết

`provided` phù hợp khi môi trường thực sự cung cấp dependency, ví dụ container hoặc runtime platform. Nếu consumer phải tự tải dependency mà publisher lại khai báo `provided`, ứng dụng có thể compile nhưng thiếu class lúc chạy.

Chỉ dùng scope này khi tài liệu của thư viện nói rõ ai cung cấp class và cách cấu hình môi trường.

### 5.3. Test dependency không được truyền sang consumer

JUnit, Mockito và thư viện test thường thuộc scope `test`. Không đặt dependency chỉ dùng trong test thành `compile` hoặc `runtime` chỉ vì test nội bộ đang chạy.

Ngược lại, không chuyển một dependency production thành `test` chỉ để làm dependency graph của POM ngắn hơn. Nếu code trong JAR cần dependency khi consumer chạy, scope `test` sẽ làm mất dependency đó ở phía người dùng.

## 6. Kiểm tra version mediation và xung đột dependency

Khi cùng một artifact xuất hiện ở nhiều nhánh, Maven dùng dependency mediation để chọn version. Quy tắc phổ biến là **nearest definition**: version ở đường đi gần project consumer nhất được chọn. Nếu hai version ở cùng độ sâu, dependency khai báo trước thắng.

Ví dụ:

~~~text
consumer
  |
  +-- order-client
  |     |
  |     +-- jackson-core:2.16.1
  |
  +-- reporting-sdk
        |
        +-- jackson-core:2.17.0
~~~

Nếu hai dependency nằm ở cùng độ sâu, thứ tự khai báo có thể ảnh hưởng version được chọn. Khi một dependency trực tiếp được khai báo trong POM consumer, nó thường có độ gần cao hơn dependency bắc cầu.

Đừng chỉ kiểm tra version mà module publisher dùng trong build của nó. Consumer có thể chọn version khác do dependency graph của ứng dụng.

### 6.1. Dùng dependencyManagement để kiểm soát version có chủ đích

Nếu thư viện hoặc platform cần quản lý version của dependency bắc cầu, có thể dùng `dependencyManagement` hoặc BOM. Cần kiểm tra compatibility và không ép version chỉ để làm hết cảnh báo.

Một version được chọn có thể tồn tại trên Central nhưng không tương thích binary với code của thư viện. Build có thể resolve thành công nhưng runtime gặp `NoSuchMethodError`, `AbstractMethodError` hoặc lỗi linkage khác.

### 6.2. Đọc dependency tree có verbose

Lệnh sau giúp xem dependency graph và các version bị loại do mediation:

~~~bash
mvn -pl :order-client dependency:tree -Dverbose
~~~

Để tập trung vào runtime dependency:

~~~bash
mvn -pl :order-client dependency:tree -Dscope=runtime
~~~

Khi phát hiện nhiều version của cùng một artifact, xác định version cuối cùng và kiểm tra nó với API mà thư viện thực sự gọi. Không loại dependency chỉ để tree trông gọn hơn.

## 7. Cẩn thận với optional và exclusions

`optional` và `exclusions` có thể giảm dependency được truyền, nhưng dùng sai sẽ khiến consumer thiếu thư viện cần thiết.

### 7.1. Optional dependency

Một dependency optional không được truyền tự động tới project downstream. Điều này phù hợp khi thư viện có một tính năng tùy chọn cần adapter hoặc integration riêng.

Ví dụ, `order-client` có thể hỗ trợ một extension JSON nếu consumer muốn dùng tính năng đó. Nếu dependency extension được đánh dấu optional, consumer dùng tính năng đó phải khai báo dependency tương ứng.

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-json-extension</artifactId>
    <version>1.4.0</version>
    <optional>true</optional>
</dependency>
~~~

Không đánh dấu optional cho dependency mà mọi luồng sử dụng bình thường đều cần. Nếu làm vậy, consumer có thể nhận JAR nhưng không có class cần thiết ở runtime.

### 7.2. Exclusions

Exclusion được khai báo trên một dependency cụ thể để bỏ một dependency bắc cầu khỏi nhánh đó. Nó không phải quy tắc xóa toàn cục cho mọi đường đi trong graph.

Ví dụ consumer loại một logging binding do ứng dụng tự quản lý:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Chỉ loại dependency khi consumer có phương án thay thế rõ ràng. Nếu thư viện cần class bị loại ở runtime, ứng dụng có thể lỗi ngay khi chạy tính năng tương ứng.

## 8. Nếu dùng shading hoặc fat JAR, phải kiểm tra POM theo cách khác

Một số thư viện đóng gói dependency vào chính JAR bằng Maven Shade Plugin hoặc công cụ tương đương. Trong trường hợp đó, JAR có thể chứa class của dependency, nên POM được giảm dependency có thể là lựa chọn có chủ đích.

Tuy nhiên, phải xác minh toàn bộ điều kiện:

- Class và resource cần thiết thực sự nằm trong artifact được publish.
- Package relocation không làm hỏng reflection, service loader hoặc resource lookup.
- POM cuối cùng không còn khai báo dependency đã được nhúng theo cách khiến consumer tải trùng hoặc xung đột.
- License và nghĩa vụ phân phối của dependency đã được xử lý.
- Dependency không được nhúng nhưng vẫn cần khi chạy còn được khai báo đúng trong POM.

Nếu dùng Shade Plugin, kiểm tra JAR sau shading và dependency-reduced POM. Không giả định chỉ cần cấu hình plugin là mọi dependency đã được xử lý đúng.

## 9. Kiểm tra dependency trong Maven trước khi publish

Không chỉ chạy `mvn package`. Hãy dùng nhiều góc nhìn để phát hiện dependency thiếu hoặc sai scope.

### 9.1. Xem dependency tree

~~~bash
# Toàn bộ dependency tree
mvn -pl :order-client dependency:tree

# Hiện cả các dependency bị loại do conflict/mediation
mvn -pl :order-client dependency:tree -Dverbose

# Chỉ xem runtime graph
mvn -pl :order-client dependency:tree -Dscope=runtime

# Tập trung vào một dependency cụ thể
mvn -pl :order-client dependency:tree -Dincludes=com.fasterxml.jackson.core:*
~~~

So sánh compile và runtime graph. Kiểm tra dependency nào có mặt ở compile nhưng thiếu ở runtime, hoặc ngược lại.

### 9.2. Phân tích dependency được khai báo và được sử dụng

~~~bash
mvn -pl :order-client dependency:analyze
~~~

Goal này có thể chỉ ra dependency khai báo nhưng không dùng trực tiếp, hoặc dependency được dùng nhưng không khai báo trực tiếp.

Kết quả phân tích tĩnh cần được review. Reflection, service loader, annotation processing, generated code, dependency được nạp theo tên class và framework plugin có thể không được công cụ nhận diện chính xác. Không tự động xóa dependency chỉ dựa vào một cảnh báo.

### 9.3. Kiểm tra effective POM

~~~bash
mvn -pl :order-client help:effective-pom -Doutput=target/order-client-effective-pom.xml
~~~

Effective POM giúp xem dependency được kế thừa từ parent, profile và dependency management sau khi Maven nội suy cấu hình.

Nhưng effective POM chưa chắc là POM cuối cùng được upload nếu project dùng flatten plugin hoặc plugin tạo publication khác. Hãy kiểm tra POM trong staging directory hoặc deployment bundle.

## 10. Kiểm tra publication tạo bằng Gradle

Với Gradle, cần phân biệt dependency phục vụ compile của chính module, dependency được public API yêu cầu và dependency cần khi consumer chạy.

Khi dùng `java-library`:

| Configuration | Ý nghĩa với publication |
|---|---|
| `api` | Dependency được public API expose; đi vào compile contract của consumer |
| `implementation` | Dependency nội bộ của thư viện; vẫn cần cho runtime consumer |
| `compileOnly` | Chỉ cần để compile thư viện, thường không được truyền như dependency runtime |
| `runtimeOnly` | Chỉ cần khi chạy |
| `testImplementation` | Chỉ dùng để compile/chạy test của project |

Ví dụ:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

dependencies {
    api("org.example:order-api:2.1.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.0")
    runtimeOnly("org.slf4j:slf4j-api:2.0.13")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
~~~

Với Maven POM được Gradle tạo ra, dependency `api` được ánh xạ vào scope `compile`; dependency `implementation` được ánh xạ vào scope `runtime`. `testImplementation` không phải dependency của consumer.

Nếu public method hoặc type của thư viện lộ class từ dependency nhưng dependency lại khai báo `implementation`, consumer Maven có thể thiếu class trên compile classpath. Khi đó, hãy xem lại API boundary và cấu hình `api`.

### 10.1. Kiểm tra cả POM và Gradle Module Metadata

Gradle Maven Publish Plugin có thể tạo POM tại:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Task tạo POM:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Gradle cũng có thể publish Gradle Module Metadata (`.module`) bên cạnh POM. Metadata này biểu diễn variant và dependency model phong phú hơn, nhưng không thay thế POM. Maven consumer chủ yếu đọc POM, vì vậy kiểm tra `.module` mà bỏ qua POM vẫn có thể bỏ sót lỗi với người dùng Maven.

Đối chiếu:

- POM có dependency compile/runtime đúng không?
- `.module` có các variant và dependency đúng không?
- JAR chính có đúng artifact/classifier không?
- Sources/Javadoc publication có đúng version và tọa độ không?

## 11. Kiểm tra POM và file thực tế trong deployment bundle

Trước khi upload, lập danh sách file theo GAV. Ví dụ:

~~~text
order-client-2.1.0.jar
order-client-2.1.0.pom
order-client-2.1.0-sources.jar
order-client-2.1.0-javadoc.jar
order-client-2.1.0.jar.asc
order-client-2.1.0.pom.asc
order-client-2.1.0-sources.jar.asc
order-client-2.1.0-javadoc.jar.asc
~~~

Đây là danh sách minh họa; bundle thực tế còn có checksum tương ứng và có thể có artifact/classifier khác theo publication. Kiểm tra đúng yêu cầu Central hiện hành và cấu hình plugin.

### 11.1. Đọc POM trong bundle

Mở đúng POM có cùng GAV với JAR. Kiểm tra:

- `groupId`, `artifactId`, `version` khớp tên file và release tag.
- Dependency trực tiếp được khai báo đầy đủ.
- Scope compile/runtime/provided/test đúng mục đích.
- Không có dependency trỏ tới repository nội bộ mà consumer public không truy cập được.
- Parent POM hoặc BOM được tham chiếu có thể resolve.
- Không có version SNAPSHOT, placeholder hoặc property rỗng.
- Dependency optional và exclusions phản ánh đúng tính năng.
- DependencyManagement không bị nhầm là dependency đã được thêm.

Nếu dùng Gradle, kiểm tra POM sinh ra từ publication; nếu dùng Maven, kiểm tra POM đã được flatten hoặc biến đổi bởi plugin trước khi gửi.

### 11.2. Kiểm tra dependency có thực sự được phân phối

Một dependency có thể có trong POM nhưng artifact đó không tồn tại trên repository công khai hoặc chỉ nằm trong repository nội bộ.

Đối với từng dependency trực tiếp và dependency bắc cầu quan trọng:

1. Xác nhận GAV chính xác.
2. Xác nhận release version đã được publish.
3. Kiểm tra repository public có POM/JAR.
4. Xác nhận parent POM hoặc BOM của dependency cũng resolve được.
5. Kiểm tra không phụ thuộc vào `mavenLocal()` hoặc cache riêng của publisher.

Build nội bộ thành công có thể bị che giấu bởi local repository chứa artifact chưa từng được publish. Consumer sạch giúp phát hiện trường hợp này.

## 12. Kiểm thử bằng consumer project độc lập

Đây là bước xác nhận mạnh nhất rằng publication có thể được sử dụng theo đúng cách người dùng sẽ dùng.

Tạo một project mới bên ngoài reactor và khai báo duy nhất artifact public:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.validation</groupId>
    <artifactId>order-client-consumer-check</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>order-client</artifactId>
            <version>2.1.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Không thêm thủ công Jackson, HTTP client hoặc các dependency khác mà POM của `order-client` đáng lẽ phải khai báo. Nếu consumer cần tự thêm một dependency để compile hoặc chạy API bình thường, hãy xác định đó có phải optional integration được tài liệu hóa hay là dependency bị thiếu trong publication.

### 12.1. Dùng local repository mới

Với Maven, có thể chạy consumer bằng một local repository riêng:

~~~bash
mvn -f consumer-check/pom.xml -Dmaven.repo.local=consumer-check/target/m2-repository clean verify
~~~

Điều này giúp tránh việc artifact cài thủ công trong `~/.m2/repository` làm bài kiểm tra pass giả. Consumer nên resolve từ Maven Central hoặc repository public mà người dùng thực tế sẽ sử dụng.

Không cài JAR bằng `mvn install:install-file` vào local repository mới trước khi chạy bài kiểm tra, vì như vậy có thể che giấu POM hoặc dependency bị thiếu.

### 12.2. Kiểm tra compile và runtime riêng

Consumer test nên có ít nhất hai bước:

- Compile một đoạn code sử dụng public API của thư viện.
- Chạy một smoke test gọi đường đi cần dependency runtime.

Nếu thư viện có nhiều tính năng optional, viết test riêng cho từng tính năng và khai báo optional dependency đúng như hướng dẫn sử dụng. Một test đơn giản chỉ khởi tạo class chính có thể không chạm đến các nhánh runtime có lỗi.

### 12.3. Thử cả Maven và Gradle nếu hỗ trợ cả hai

Nếu thư viện quảng bá khả năng tiêu thụ bằng Maven và Gradle, hãy thử ít nhất một consumer project cho mỗi build tool. Maven kiểm tra POM; Gradle có thể đọc POM hoặc Gradle Module Metadata tùy repository và publication.

Điều này đặc biệt quan trọng khi publication sinh metadata từ Gradle nhưng người dùng có thể dùng Maven.

## 13. Các triệu chứng thường gặp khi chỉ kiểm tra JAR

| Triệu chứng ở consumer | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
| package ... does not exist | Dependency public API thiếu hoặc sai scope | Kiểm tra POM và compile dependency tree |
| ClassNotFoundException | Runtime dependency thiếu hoặc optional không được khai báo | Kiểm tra runtime graph và feature được gọi |
| NoClassDefFoundError | Class có trong build nội bộ nhưng không có runtime classpath consumer | Chạy smoke test từ consumer sạch |
| NoSuchMethodError | Version mediation chọn dependency không tương thích | Dùng dependency tree verbose và dependencyInsight |
| NoSuchFieldError | Binary incompatibility giữa version dependency | Kiểm tra version thực tế và compatibility |
| Consumer cần thêm nhiều dependency thủ công | POM thiếu dependency hoặc scope không đúng | So sánh POM với code và generated POM |
| Maven dùng được nhưng Gradle lỗi | POM và Gradle Module Metadata/variant không nhất quán | Kiểm tra cả .pom và .module |
| Build nội bộ pass nhưng consumer sạch fail | Local repository hoặc reactor che giấu artifact chưa publish | Kiểm tra với local repository mới |
| JAR chạy nhưng thiếu tính năng tích hợp | Optional dependency không được khai báo/document | Kiểm tra optional feature và hướng dẫn consumer |

Không xử lý mọi lỗi bằng cách thêm toàn bộ dependency vào scope compile. Điều đó có thể làm classpath consumer phình to, tạo xung đột và lộ implementation detail. Xác định dependency cần cho compile, runtime hay tính năng optional trước khi sửa.

## 14. Checklist trước khi phát hành

**Artifact và POM**

- [ ] Main JAR chứa đúng class/resource và đúng version.
- [ ] POM có cùng GAV với JAR.
- [ ] POM mô tả đúng dependency trực tiếp.
- [ ] Dependency bắc cầu quan trọng có thể resolve từ repository public.
- [ ] Scope compile/runtime/provided/test được chọn đúng.
- [ ] DependencyManagement không bị dùng thay cho dependencies.
- [ ] Parent POM và BOM có thể resolve.
- [ ] Optional và exclusions có lý do, có tài liệu.
- [ ] POM cuối cùng trong bundle đã được kiểm tra.

**Dependency graph**

- [ ] Đã đọc `mvn dependency:tree -Dverbose`.
- [ ] Đã kiểm tra compile và runtime graph.
- [ ] Đã xem version conflict và mediation.
- [ ] Đã review kết quả `dependency:analyze`.
- [ ] Dependency mà public API expose có mặt trên compile classpath consumer.
- [ ] Dependency cần cho runtime có mặt trên runtime classpath.
- [ ] Không phụ thuộc vào artifact chỉ tồn tại trong Maven local hoặc repository nội bộ.

**Consumer verification**

- [ ] Consumer project nằm ngoài reactor.
- [ ] Test dùng local repository mới hoặc cache sạch.
- [ ] Consumer chỉ khai báo dependency public cần dùng.
- [ ] Compile smoke test thành công.
- [ ] Runtime smoke test thành công.
- [ ] Maven consumer resolve đúng POM.
- [ ] Gradle consumer được kiểm tra nếu dự án hỗ trợ Gradle.
- [ ] Sources/Javadoc, signature và checksum có trong bundle theo yêu cầu Central.

## 15. Bài tập thực hành

Một thư viện có GAV `org.example:order-client:2.1.0`. JAR chứa class `OrderClient` và một method trả về `JsonNode`. Build của publisher thành công vì `jackson-databind` đã được kéo vào qua `http-transport`.

POM hiện tại chỉ có:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.http</groupId>
        <artifactId>http-transport</artifactId>
        <version>4.3.0</version>
    </dependency>
</dependencies>
~~~

Nhóm release chỉ kiểm tra JAR và ký file, không chạy consumer test. Sau khi publish, người dùng Maven gặp lỗi compile vì không tìm thấy `JsonNode`.

Hãy xác định:

1. Vì sao build nội bộ thành công nhưng consumer compile thất bại?
2. `jackson-databind` có cần được khai báo trực tiếp trong POM của `order-client` không?
3. Nếu `JsonNode` xuất hiện trong public method signature, scope nào phù hợp?
4. `dependencyManagement` có đủ để đưa Jackson vào classpath không?
5. Cần dùng lệnh Maven nào để kiểm tra dependency tree và version mediation?
6. Nếu dùng Gradle `java-library`, dependency này nên ở `api` hay `implementation`?
7. Cần thiết kế consumer project ra sao để phát hiện lỗi trước khi upload?
8. Ngoài JAR chính, những file nào trong publication cần được kiểm tra?

**Gợi ý:** `order-client` trực tiếp dùng và expose `JsonNode`, nên phải khai báo dependency tương ứng trong publication. Nếu dependency nằm trong public API, consumer cần có nó trên compile classpath; với Maven thường là `compile`, với Gradle Java Library thường là `api`. Chạy dependency tree, kiểm tra POM cuối cùng, rồi thử consumer sạch chỉ khai báo `order-client`.

Một release tốt không chỉ chứng minh JAR chính tồn tại và có thể mở được. Nó phải cung cấp POM phản ánh đúng dependency contract, các dependency bắc cầu có thể resolve, version được chọn tương thích và consumer có thể compile lẫn chạy từ một môi trường độc lập. **Hãy kiểm tra JAR cùng POM và dependency graph, sau đó xác nhận bằng consumer project sạch trước khi công bố version.**

## Tài liệu tham khảo chính thức

- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/) — POM, dependency metadata, sources/Javadoc, chữ ký và checksum.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency bắc cầu, scope, mediation, optional và dependency management.
- [Apache Maven — Optional and Excludes Dependencies](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies) — cách sử dụng optional và exclusions.
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/) — dependency tree, analyze và các goal kiểm tra dependency.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — phân biệt API và implementation dependency.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — POM publication và dependency mapping.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html) — metadata Gradle được publish cùng POM và khác biệt giữa hai định dạng.
