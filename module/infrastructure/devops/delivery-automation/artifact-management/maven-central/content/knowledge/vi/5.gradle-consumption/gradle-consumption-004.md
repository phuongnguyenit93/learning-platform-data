# Khai báo phụ thuộc và lựa chọn cấu hình `api`, `implementation` phù hợp

Một ứng dụng Java hoặc thư viện JVM có thể sử dụng các artifact được phát hành trên Maven Central bằng Gradle. Tuy nhiên, **khai báo đúng tọa độ thư viện mới chỉ là bước đầu**: ta còn cần quyết định dependency đó thuộc `api` hay `implementation`. Lựa chọn này ảnh hưởng đến classpath của dự án đang phát triển, những gì dự án khác nhìn thấy khi phụ thuộc vào thư viện của ta và metadata được xuất bản cho người sử dụng.

Trong phần **Sử dụng với Gradle**, bài học tập trung vào tình huống phát triển **thư viện JVM**: một thư viện có API công khai, đồng thời sử dụng thư viện bên thứ ba cho xử lý nội bộ. Đây là kiến thức cần thiết khi dùng và xuất bản thư viện qua Maven Central, nơi Gradle và Maven có thể cùng tiêu thụ một bản phát hành.

Sau bài học, bạn có thể:

- Khai báo dependency theo tọa độ `group:artifact:version` trong Gradle Kotlin DSL và Groovy DSL.
- Phân biệt `api` với `implementation` theo **hợp đồng API công khai** và **chi tiết triển khai**.
- Dự đoán thư viện nào xuất hiện trên classpath biên dịch hoặc runtime của module tiêu thụ.
- Dùng `java-library` và `maven-publish` để truyền đúng thông tin dependency khi phát hành thư viện JVM.
- Kiểm tra dependency graph và giải quyết các lỗi cấu hình thông dụng.

## 1. Dependency trong Gradle gồm tọa độ và cấu hình

Đối với thư viện phát hành lên Maven Central, tọa độ thường có ba phần **GAV**:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Group | `org.apache.commons` | Namespace của đơn vị phát hành |
| Artifact | `commons-lang3` | Tên artifact/thư viện |
| Version | `3.14.0` | Phiên bản phát hành |

Tọa độ đầy đủ là `org.apache.commons:commons-lang3:3.14.0`. Trong Gradle Kotlin DSL (`build.gradle.kts`), cách khai báo thông dụng:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Ba phần của dòng `implementation(...)` có ý nghĩa khác nhau:

1. `implementation` là **cấu hình dependency** (*dependency configuration*) do plugin Java cung cấp.
2. Chuỗi `org.apache.commons:commons-lang3:3.14.0` nhận diện **artifact cụ thể** cần tải.
3. `mavenCentral()` khai báo **repository để Gradle tra cứu**, không phải một phần của GAV.

Gradle có thể dùng thêm repository doanh nghiệp, Maven local hoặc các mirror được cấu hình ở dự án. Tệp artifact được tải thường nằm trong Gradle dependency cache; vị trí và cấu trúc cache là chi tiết triển khai, không nên dùng làm đường dẫn ổn định để tham chiếu JAR thủ công.

### Kotlin DSL và Groovy DSL

Cùng một dependency được viết với hai cú pháp tương ứng:

| Gradle Kotlin DSL: `build.gradle.kts` | Gradle Groovy DSL: `build.gradle` |
|---|---|
| `implementation("org.apache.commons:commons-lang3:3.14.0")` | `implementation 'org.apache.commons:commons-lang3:3.14.0'` |
| `api("com.fasterxml.jackson.core:jackson-databind:2.17.2")` | `api 'com.fasterxml.jackson.core:jackson-databind:2.17.2'` |
| `mavenCentral()` | `mavenCentral()` |

Cú pháp khác nhau nhưng mục đích cấu hình không đổi. Bạn phải dùng đúng cú pháp của file build đang có; không ghép các biểu thức Groovy vào file `.gradle.kts`.

## 2. Vì sao `api` khác `implementation`?

Giả sử có ba module trong một dự án:

```text
consumer (ứng dụng)
   |
   +-- phụ thuộc vào document-parser (thư viện do ta viết)
                              |
                              +-- jackson-databind (kiểu dữ liệu trong API công khai)
                              |
                              +-- commons-lang3 (chỉ dùng khi triển khai nội bộ)
```

Module `document-parser` có phương thức công khai trả về `com.fasterxml.jackson.databind.JsonNode` từ Jackson. Người viết `consumer` cần nhìn thấy kiểu `JsonNode` **khi biên dịch** để có thể gọi phương thức. Ngược lại, nếu `document-parser` chỉ dùng `StringUtils` của Commons Lang bên trong thân phương thức, mã nguồn của `consumer` không cần biết chi tiết đó.

Đây là điểm phân biệt cốt lõi:

- **`api`**: dùng cho dependency mà **API công khai của thư viện** làm lộ ra cho người sử dụng. Cấu hình này đưa dependency vào compile classpath của module hiện tại **và** đưa nó vào compile classpath của các module tiêu thụ phụ thuộc thư viện theo cơ chế truyền dependency phù hợp.
- **`implementation`**: dùng cho dependency phục vụ **triển khai nội bộ**. Dependency có trên compile và runtime classpath của module hiện tại, nhưng thông thường **không được truyền sang compile classpath** của module tiêu thụ. Nó vẫn cần được giải quyết cho runtime của module tiêu thụ nếu thư viện sử dụng dependency đó khi chạy.

Hai cấu hình đều có thể đưa dependency vào runtime classpath của thư viện. Vì vậy, **`implementation` không có nghĩa dependency không cần thiết lúc chạy**, và **`api` không có nghĩa mã nguồn dependency được đóng gói vào JAR chính**.

### Bảng so sánh

| Tiêu chí | `api` | `implementation` |
|---|---|---|
Thư viện hiện tại biên dịch với dependency | Có | Có |
Thư viện hiện tại sử dụng dependency lúc chạy | Có, nếu runtime cần | Có, nếu runtime cần |
Module khác phụ thuộc thư viện này sẽ thấy dependency trên **compile classpath** | Có | Thông thường không |
Module khác phụ thuộc thư viện này có dependency trên **runtime classpath** | Có | Có |
Khi nào chọn | Kiểu trong phương thức, superclass/interface công khai, tham số hoặc hợp đồng API cần đến dependency | Code bên trong phương thức, logging nội bộ, parser/utility ẩn sau giao diện |
Ý nghĩa thiết kế | Phần thuộc hợp đồng công khai với consumer | Chi tiết triển khai có thể thay thế mà không làm thay đổi API |

Khi nói “API công khai”, không chỉ xét `public` trong tên phương thức. Cần xem kiểu dữ liệu ở tham số, kiểu trả về, kiểu generic công khai, superclass/interface công khai và những phần của bề mặt API mà mã consumer phải biên dịch dựa vào. Nếu public API không để lộ kiểu của một thư viện, ưu tiên `implementation` vì giảm phụ thuộc trên compile classpath của consumer và giảm tác động khi thay đổi chi tiết nội bộ.

## 3. Phải dùng plugin `java-library` để có `api`

Trong một dự án Java bình thường, plugin `java` cung cấp `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation` và các cấu hình thông dụng khác. Plugin **`java-library` mở rộng plugin `java` và bổ sung `api`** để biểu diễn sự khác biệt giữa hợp đồng thư viện và chi tiết triển khai.

Ví dụ một module thư viện dùng Gradle Kotlin DSL:

```kotlin
plugins {
    `java-library`
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    implementation("org.apache.commons:commons-lang3:3.14.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

Tọa độ `com.example` ở đây là **minh họa cho module do người học xây dựng**, chưa phải bản phát hành có thật trên Maven Central. Trong dự án phát hành thật, `group` phải thuộc namespace được phép sử dụng.

Nếu sử dụng **Groovy DSL** (`build.gradle`), phần tương đương:

```groovy
plugins {
    id 'java-library'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    api 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    implementation 'org.apache.commons:commons-lang3:3.14.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

test {
    useJUnitPlatform()
}
```

Nếu khai báo `api(...)` trong module chỉ bật plugin `java`, Gradle có thể báo không tìm thấy phương thức/cấu hình `api`. Hãy bật plugin `java-library` tại **module thư viện cần công bố API**, không phải tại mọi module ứng dụng chỉ tiêu thụ thư viện.

## 4. Ví dụ có mã nguồn: chọn `api` theo hợp đồng công khai

Giả sử module `document-parser` cung cấp lớp Java:

```java
package com.example.parser;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.commons.lang3.StringUtils;

import java.io.IOException;

public final class DocumentParser {
    private final ObjectMapper mapper = new ObjectMapper();

    public JsonNode parse(String json) throws IOException {
        if (StringUtils.isBlank(json)) {
            throw new IllegalArgumentException("Nội dung JSON không được rỗng");
        }
        return mapper.readTree(json);
    }
}
```

Phân tích từng dependency:

| Thư viện | Vai trò trong `DocumentParser` | Nên khai báo |
|---|---|---|
`jackson-databind` | `JsonNode` là **kiểu trả về của phương thức public**; consumer cần kiểu này để biên dịch | `api` |
`commons-lang3` | `StringUtils.isBlank(...)` chỉ xuất hiện trong thân phương thức, không phải hợp đồng công khai | `implementation` |

Module `consumer` sử dụng:

```java
package com.example.consumer;

import com.example.parser.DocumentParser;
import com.fasterxml.jackson.databind.JsonNode;

public final class App {
    public static void main(String[] args) throws Exception {
        JsonNode data = new DocumentParser().parse("{\"name\":\"An\"}");
        System.out.println(data.path("name").asText());
    }
}
```

Vì Jackson được khai báo `api` trong `document-parser`, consumer có thể sử dụng kiểu `JsonNode` từ dependency truyền sang khi biên dịch. Consumer không cần khai báo trực tiếp Commons Lang chỉ để gọi `DocumentParser.parse(...)`.

Trong một ứng dụng thực tế, nếu consumer **trực tiếp gọi API Jackson ngoài hợp đồng của `document-parser`**, việc khai báo Jackson trực tiếp trong consumer vẫn là cách diễn đạt phụ thuộc tường minh và dễ bảo trì hơn. Không nên dựa vào các dependency bắc cầu một cách vô tình.

### Kiểm chứng trong dự án đa module

Tạo cấu trúc:

```text
gradle-dependency-demo/
├── settings.gradle.kts
├── document-parser/
│   ├── build.gradle.kts
│   └── src/main/java/com/example/parser/DocumentParser.java
└── consumer/
    ├── build.gradle.kts
    └── src/main/java/com/example/consumer/App.java
```

Tệp `settings.gradle.kts`:

```kotlin
rootProject.name = "gradle-dependency-demo"
include("document-parser", "consumer")
```

Đặt file `document-parser/build.gradle.kts` theo ví dụ mục 3; trong `consumer/build.gradle.kts`:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(project(":document-parser"))
}

application {
    mainClass = "com.example.consumer.App"
}
```

Sau khi đặt các tệp Java vào đúng vị trí, có thể dùng Gradle Wrapper để thử:

```sh
./gradlew :consumer:compileJava
./gradlew :consumer:run
```

Trên Windows, thay `./gradlew` bằng `gradlew.bat`. Mục tiêu của ví dụ là giải thích cơ chế truyền dependency; nó giả định dự án đã có Gradle Wrapper, JDK và cấu hình Java tương thích.

Để thấy tác động của lựa chọn cấu hình, hãy thử đổi **duy nhất** khai báo Jackson trong `document-parser` từ `api(...)` thành `implementation(...)`, rồi biên dịch lại `consumer`. Vì `App.java` cần `JsonNode` trên compile classpath, việc biên dịch consumer có thể thất bại với lỗi không tìm thấy kiểu hoặc không truy cập được kiểu công khai. Đổi lại `api(...)` sẽ diễn đạt đúng hợp đồng và khôi phục khả năng truyền kiểu cho consumer.

Lưu ý: việc đổi `api` sang `implementation` có thể không gây lỗi nếu consumer cũng khai báo Jackson trực tiếp hoặc được cấp Jackson qua một nhánh dependency khác. Khi kiểm chứng, phải xem **compileClasspath thực tế** thay vì suy luận chỉ từ kết quả biên dịch.

## 5. Cấu hình nào xuất hiện trên classpath?

Trong Gradle Java ecosystem, hai classpath thường được kiểm tra là:

- `compileClasspath`: các lớp/API mà compiler có thể nhìn thấy để biên dịch mã nguồn chính.
- `runtimeClasspath`: các lớp và tài nguyên cần khi thực thi mã nguồn chính.

Đối với một module Java Library, có thể hiểu các cấu hình theo bảng sau:

| Cấu hình khai báo | Có khi biên dịch module hiện tại | Có khi chạy module hiện tại | Có trong compile classpath của consumer | Mục đích |
|---|---|---|---|---|
`api` | Có | Có | Có | Phụ thuộc thuộc hợp đồng API công khai |
`implementation` | Có | Có | Không, theo đường truyền dependency này | Chi tiết triển khai |
`compileOnly` | Có | Không tự được thêm | Không tự được thêm | Cần lúc biên dịch, môi trường khác cung cấp khi chạy |
`runtimeOnly` | Không | Có | Không | Chỉ dùng lúc chạy, chẳng hạn một driver hoặc backend |
`testImplementation` | Chỉ cho biên dịch test | Chỉ trong quá trình test | Không | Thư viện kiểm thử |

Bảng mô tả việc truyền dependency theo cấu hình chuẩn của plugin Java Library. Classpath cuối cùng còn phụ thuộc vào các dependency khác, biến thể được chọn, ràng buộc phiên bản và cấu hình Gradle riêng của dự án.

Ví dụ:

```kotlin
dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    implementation("org.apache.commons:commons-lang3:3.14.0")
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.13")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

Đây là **ví dụ các loại cấu hình độc lập**, không phải yêu cầu mọi dự án phải dùng cả năm. Với `compileOnly`, bạn cần chắc chắn môi trường runtime hoặc một dependency khác sẽ cung cấp lớp tương ứng nếu mã thực sự cần lúc chạy.

Nếu một kiểu của dependency biên dịch tạm thời vẫn xuất hiện trong public API nhưng dependency đó không cần tại runtime, plugin `java-library` có cấu hình chuyên biệt `compileOnlyApi`. Chỉ chọn cấu hình này khi hiểu rõ nhu cầu của consumer và runtime; với thư viện dùng thông thường, `api` và `implementation` là hai lựa chọn chính.

### Lợi ích đối với tốc độ build và tính ổn định

Khi chỉ thay đổi code nội bộ hoặc dependency `implementation` mà không thay đổi API công khai, Gradle có thể tránh biên dịch lại một số module phụ thuộc nếu quá trình phân tích classpath xác định ABI của thư viện không đổi. Cách phân chia này đồng thời giúp giảm thư viện dư thừa trên compile classpath của consumer.

Ngược lại, việc đưa mọi dependency vào `api` có thể làm bề mặt phụ thuộc công khai lớn lên, tăng khả năng ảnh hưởng các module downstream khi thay đổi dependency hoặc phiên bản. Vì vậy, **mặc định nên cân nhắc `implementation` và chỉ chọn `api` khi consumer thực sự cần kiểu/API từ dependency đó**.

## 6. Tiêu thụ artifact từ Maven Central hoặc từ module khác

Cú pháp dùng thư viện phát hành:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Trong ứng dụng chỉ dùng Commons Lang, `implementation` là lựa chọn bình thường. Ứng dụng không phát hành API công khai cho thư viện khác sử dụng nên không cần khai báo `api` chỉ để gọi `StringUtils`.

Nếu thư viện `document-parser` **đã được xuất bản** tại một kho Maven có thể truy cập, consumer có thể thay dependency project bằng dependency GAV:

```kotlin
dependencies {
    implementation("com.example:document-parser:1.0.0")
}
```

Đây là **tọa độ minh họa**, chỉ resolve được nếu artifact `com.example:document-parser:1.0.0` thật sự đã được xuất bản đến repository tương ứng. Trong dự án đa module cùng workspace, nên dùng `implementation(project(":document-parser"))` để Gradle liên kết module nguồn trực tiếp.

Khi tiêu thụ artifact phát hành từ Maven Central, Gradle thường tải POM, JAR chính và metadata liên quan để giải quyết dependency và chọn biến thể phù hợp. Các tệp `-sources.jar` và `-javadoc.jar` là artifact hỗ trợ đọc nguồn/tài liệu; chúng không thay JAR chính trên compile/runtime classpath.

## 7. Ảnh hưởng của `api` và `implementation` khi xuất bản thư viện

Nếu module chỉ chạy cục bộ, sai lệch giữa `api` và `implementation` đôi khi chưa lộ rõ. Khi xuất bản `document-parser` lên Maven Central, lựa chọn đó trở thành một phần quan trọng của metadata cung cấp cho consumer.

Với plugin `java-library`, hãy thêm plugin `maven-publish` vào `plugins` trong `document-parser/build.gradle.kts` (giữ nguyên cấu hình dependency ở mục 3):

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

Trong tệp build thực tế, chỉ có **một** khối `plugins`; đoạn trên thể hiện nội dung khối sau khi bổ sung `maven-publish`. Gradle sẽ tạo Maven publication từ Java component, kèm thông tin dependency thuộc các biến thể thích hợp. Để sinh POM mà chưa cần đẩy artifact lên kho từ xa:

```sh
./gradlew :document-parser:generatePomFileForMavenJavaPublication
```

Có thể kiểm tra POM đầu ra tại `document-parser/build/publications/mavenJava/pom-default.xml`. Với cấu hình thông thường của `java-library` và `maven-publish`:

- Dependency khai báo `api` được mô tả với Maven scope `compile`.
- Dependency khai báo `implementation` được mô tả với Maven scope `runtime`.

Từ đó, ứng dụng Maven tiêu thụ bản phát hành có thể nhận được Jackson trên compile classpath và Commons Lang khi chạy, tương ứng với hợp đồng/triển khai của thư viện. Còn khi một consumer Gradle sử dụng bản phát hành có **Gradle Module Metadata**, Gradle có thể chọn các biến thể giàu thông tin hơn so với ánh xạ scope trong Maven POM.

`java-library` và `maven-publish` chỉ giải quyết phần xây dựng publication; phát hành **thật** lên Maven Central còn cần namespace có quyền sở hữu, metadata POM đầy đủ, sources/Javadoc JAR, chữ ký artifact và công cụ/CI để upload, kiểm chứng release theo quy trình được sử dụng. Việc sinh thành công POM chưa có nghĩa artifact đã được ký hoặc phát hành.

### Cẩn thận với metadata sau khi thay đổi API

Giả sử phiên bản `1.0.0` có `JsonNode` trong chữ ký phương thức và khai báo Jackson là `api`. Nếu bạn đổi Jackson thành `implementation` mà **giữ chữ ký public dùng `JsonNode`**, consumer Gradle/Maven có thể không biên dịch được khi chỉ khai báo GAV của thư viện. Đó là lỗi hợp đồng dependency, dù mã nguồn của chính `document-parser` vẫn biên dịch thành công.

Nếu thật sự muốn ẩn Jackson, hãy **thiết kế lại public API** để không đưa kiểu Jackson ra ngoài, ví dụ trả về một DTO do thư viện tự định nghĩa hoặc kiểu chuẩn Java phù hợp. Sau khi thay đổi API, việc chuyển Jackson sang `implementation` mới diễn đạt đúng kiến trúc.

## 8. Kiểm tra và sửa lỗi dependency Gradle

Ở root dự án đa module, chạy:

```sh
./gradlew :document-parser:dependencies --configuration compileClasspath
./gradlew :document-parser:dependencies --configuration runtimeClasspath
./gradlew :consumer:dependencies --configuration compileClasspath
./gradlew :consumer:dependencies --configuration runtimeClasspath
```

So sánh hai classpath của `consumer`. Trong ví dụ chưa có dependency khác:

- `jackson-databind` phải có trên compile classpath của consumer do được khai báo `api` tại `document-parser`.
- `commons-lang3` không cần xuất hiện trên compile classpath consumer từ cạnh dependency đó, nhưng sẽ có mặt ở runtime classpath để code nội bộ của `document-parser` hoạt động.

Nếu muốn tìm vì sao một artifact xuất hiện và phiên bản nào được chọn:

```sh
./gradlew :consumer:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew :consumer:dependencyInsight --dependency jackson-databind --configuration compileClasspath
```

Lệnh `dependencyInsight` cho biết đường dẫn phụ thuộc và các quy tắc chọn phiên bản/biến thể liên quan. Khi Gradle không thể tải artifact, cần kiểm tra `repositories`, GAV, kết nối mạng, proxy, cache, authentication của kho riêng và compatibility giữa phiên bản thư viện với Java/Gradle.

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
`Could not find method api()` hoặc `api` không được nhận diện | Module chưa áp dụng `java-library` | Thêm plugin `java-library` trong module thư viện |
Consumer không biên dịch được kiểu trả về public | Dependency chứa kiểu public được khai báo `implementation` | Đổi thành `api` hoặc thay thiết kế để không lộ kiểu đó |
`Could not find ...` khi resolve dependency | Sai GAV, thiếu `mavenCentral()` hoặc repository không có artifact | Kiểm tra tọa độ, kho và phiên bản phát hành |
`NoClassDefFoundError` tại runtime | Dependency cần chạy bị khai báo `compileOnly` hoặc đóng gói thiếu classpath | Dùng `implementation`/`runtimeOnly` đúng vai trò và kiểm tra runtime classpath |
Phiên bản thực tế khác mong đợi | Có dependency bắc cầu, constraints, BOM hoặc quy tắc resolution | Chạy `dependencyInsight` trên cấu hình liên quan |
Chạy `gradle` thành công ở máy này nhưng khác máy thất bại | Dùng repository, JDK hoặc Gradle version khác nhau | Kiểm tra Wrapper, toolchain và repositories đã được khai báo nhất quán |

Không nên khắc phục xung đột bằng cách khai báo trực tiếp mọi thư viện bắc cầu mà chưa hiểu nguyên nhân. Hãy xác định nhánh nào kéo dependency vào và phiên bản nào được chọn trước khi thêm ràng buộc, loại trừ hay nâng cấp.

## 9. Bài tập tự kiểm tra

**Tình huống 1.** Thư viện `report-kit` có phương thức public `public List<Report> generate()`; `Report` là lớp do chính `report-kit` định nghĩa. Thư viện dùng Commons Lang chỉ để chuẩn hóa chuỗi trong thân hàm. Nên dùng `api` hay `implementation` cho Commons Lang?

**Đáp án:** `implementation`; consumer không phải biên dịch dựa trên kiểu Commons Lang trong public API.

**Tình huống 2.** `report-kit` đổi chữ ký thành `public com.fasterxml.jackson.databind.JsonNode export()`. Nên khai báo `jackson-databind` bằng gì?

**Đáp án:** `api`; `JsonNode` là kiểu công khai mà mã consumer cần nhìn thấy để biên dịch. Nếu muốn dùng `implementation`, hãy thay đổi thiết kế API để ẩn kiểu Jackson.

**Tình huống 3.** Module thư viện có `plugins { java }` và `dependencies { api("group:artifact:1.0") }`, Gradle báo không nhận diện `api`. Sửa ở đâu?

**Đáp án:** Dùng plugin `java-library` trong module đó. `api` là cấu hình của Java Library, không phải cấu hình mặc định của plugin Java cơ bản.

**Tình huống 4.** Một JAR được xuất bản bằng `maven-publish` có dependency `implementation` tới Commons Lang. Dự án Maven tiêu thụ có tự động dùng Commons Lang để biên dịch mã gọi `StringUtils` không?

**Đáp án:** Không nên giả định như vậy. Trong ánh xạ Maven POM thông dụng, dependency `implementation` được phát hành với scope `runtime`, tức không cung cấp Commons Lang trên compile classpath của Maven consumer. Nếu consumer tự gọi `StringUtils`, consumer nên khai báo Commons Lang trực tiếp.

## 10. Quy tắc thực hành

Khi thêm một dependency vào thư viện JVM, hãy đọc **chữ ký public API** trước khi quyết định cấu hình. Nếu consumer phải thấy kiểu dữ liệu từ dependency để biên dịch, chọn `api`. Nếu dependency chỉ phục vụ bên trong module, chọn `implementation`. Những trường hợp khác như thư viện chỉ dùng khi kiểm thử, chỉ cần tại runtime hoặc do môi trường ngoài cung cấp sẽ dùng `testImplementation`, `runtimeOnly` hoặc `compileOnly` tùy nhu cầu.

Sau khi quyết định, **kiểm tra `compileClasspath` và `runtimeClasspath` của một consumer thực** rồi đọc Maven POM/metadata sinh ra trước khi phát hành. Cách làm này giúp thư viện được tiêu thụ nhất quán qua Gradle và Maven, giảm rủi ro thiếu dependency hoặc công khai nhầm chi tiết triển khai trong bản phát hành Maven Central.
