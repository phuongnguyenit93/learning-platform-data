# Hiểu sự khác nhau khi Maven và Gradle chọn phiên bản xung đột

Khi một ứng dụng JVM dùng nhiều thư viện từ Maven Central, những thư viện đó lại có thể phụ thuộc vào **cùng một artifact nhưng yêu cầu các phiên bản khác nhau**. Maven và Gradle đều giải quyết dependency bắc cầu, nhưng quy tắc chọn phiên bản mặc định của hai công cụ **khác nhau**. Vì vậy, một ứng dụng Maven và một ứng dụng Gradle tiêu thụ cùng tập thư viện vẫn có thể nhận hai phiên bản khác nhau của một dependency.

Đây là kiến thức trọng tâm của phần **Phụ thuộc và siêu dữ liệu** trong quy trình sử dụng và xuất bản thư viện JVM lên Maven Central. Người phát hành cần ghi dependency chính xác trong POM và metadata; người tiêu thụ cần biết công cụ build đã chọn **phiên bản thực tế nào** để đánh giá tính tương thích, khả năng tái lập và rủi ro khi phát hành.

Mục tiêu của bài:

- Nhận diện xung đột phiên bản qua dependency graph và phân biệt phiên bản *yêu cầu* với phiên bản *được chọn*.
- Giải thích quy tắc **nearest definition** của Maven và việc Gradle **mặc định ưu tiên phiên bản cao hơn trong các yêu cầu có thể chọn**.
- Biết lúc nào thứ tự khai báo, `dependencyManagement`, BOM, constraints hoặc quy tắc resolution thay đổi kết quả.
- Đọc `mvn dependency:tree` và `gradle dependencies`/`dependencyInsight` để kiểm chứng phiên bản thực tế.
- Hiểu vai trò của Maven POM và Gradle Module Metadata khi phát hành và tiêu thụ thư viện.

## 1. Xung đột phiên bản đến từ đâu?

Xét một ứng dụng `app` phụ thuộc trực tiếp vào hai thư viện giả định `lib-a` và `lib-b`. Cả hai cùng phụ thuộc vào Apache Commons Lang, nhưng yêu cầu phiên bản khác nhau:

```text
app
├── com.example:lib-a:1.0.0
│   └── org.apache.commons:commons-lang3:3.12.0
└── com.example:lib-b:1.0.0
    └── org.apache.commons:commons-lang3:3.14.0
```

Các tọa độ `com.example:lib-a` và `com.example:lib-b` ở đây **chỉ dùng để minh họa đồ thị**, không giả định chúng có thật trên Maven Central. Hai phiên bản của `commons-lang3` đại diện cho các yêu cầu xuất phát từ POM/metadata của những thư viện khác.

Trong đồ thị:

- `lib-a` và `lib-b` là **dependency trực tiếp** của ứng dụng.
- `commons-lang3` là **dependency bắc cầu** (*transitive dependency*).
- Có hai **phiên bản được yêu cầu** cho cùng module `org.apache.commons:commons-lang3`: `3.12.0` và `3.14.0`.
- Bộ giải quyết dependency phải xác định **phiên bản được chọn**, tức phiên bản cuối cùng được đưa vào classpath của một cấu hình cụ thể.

Trong tình huống thông dụng, ta muốn có **một phiên bản nhất quán của cùng module** trên mỗi classpath đã giải quyết. Tải được cả hai tệp JAR từ repository không có nghĩa nên đưa cả hai phiên bản vào classpath: trùng tên lớp có thể gây hành vi khó dự đoán tùy thứ tự classpath hoặc classloader. Tuy nhiên, không nên coi “một phiên bản” là quy tắc tuyệt đối cho mọi môi trường: các classloader tách biệt, module khác nhau, shading hoặc cơ chế variant đặc biệt có thể làm trường hợp thực tế phức tạp hơn.

**Lưu ý về phạm vi:** kết quả có thể khác giữa compile classpath, runtime classpath và test classpath do scope/cấu hình dependency. Trong ví dụ dưới, giả sử các dependency đều tham gia vào classpath đang xét, không có `exclusion`, version constraint đặc biệt hay cơ chế override khác.

## 2. Maven: ưu tiên đường dẫn gần dự án gốc

Maven dùng cơ chế thường được gọi là **dependency mediation**. Khi có nhiều phiên bản cùng GAV (cùng `groupId` và `artifactId` cho kiểu artifact đang xét) qua các đường dependency bắc cầu, Maven mặc định áp dụng:

1. **Nearest definition:** phiên bản có đường đi ngắn hơn từ dự án gốc đến artifact được ưu tiên.
2. **First declaration:** nếu hai đường đi ngắn bằng nhau, nhánh khai báo xuất hiện trước trong quá trình duyệt dependency thường thắng.

Từ đồ thị ví dụ, cả hai yêu cầu Commons Lang đều cách `app` hai cạnh:

```text
app -> lib-a -> commons-lang3:3.12.0  (độ sâu 2)
app -> lib-b -> commons-lang3:3.14.0  (độ sâu 2)
```

Nếu `lib-a` được khai báo trước `lib-b` trong POM của `app`, Maven mặc định chọn **`commons-lang3:3.12.0`**. Nếu đảo thứ tự khai báo, trong trường hợp các điều kiện khác giữ nguyên, Maven có thể chọn **`3.14.0`**.

| Trường hợp | Yêu cầu qua `lib-a` | Yêu cầu qua `lib-b` | Kết quả Maven mặc định |
|---|---|---|---|
Hai nhánh cùng sâu, `lib-a` trước | `3.12.0` ở độ sâu 2 | `3.14.0` ở độ sâu 2 | `3.12.0` |
Hai nhánh cùng sâu, `lib-b` trước | `3.12.0` ở độ sâu 2 | `3.14.0` ở độ sâu 2 | `3.14.0` |
`3.14.0` được khai báo trực tiếp ở `app` | `3.12.0` ở độ sâu 2 | `3.14.0` trực tiếp, độ sâu 1 | `3.14.0` |

Maven **không tự động chọn phiên bản lớn nhất** chỉ vì phiên bản đó mới hơn. Đây là điểm dễ nhầm với cách Gradle xử lý xung đột trong cấu hình thông thường.

### Ví dụ POM thể hiện thứ tự khai báo

Giả sử hai artifact minh họa thật sự đã có trong repository được cấu hình và có các dependency bắc cầu như sơ đồ:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-b</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

Đây là **POM minh họa cơ chế giải quyết**, không phải mã mẫu có thể tải ngay từ Maven Central. Thứ tự các thẻ chỉ có thể ảnh hưởng khi các đường đi tới artifact xung đột có cùng độ sâu và không có quy tắc quản lý phiên bản khác tác động.

### Trường hợp đường đi ngắn hơn

Nếu `app` khai báo Commons Lang trực tiếp với phiên bản `3.14.0`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

Yêu cầu trực tiếp nằm ở **độ sâu 1** và được ưu tiên hơn phiên bản `3.12.0` đi qua `lib-a`. Khai báo trực tiếp có thể giúp ứng dụng xác định phiên bản cần dùng, nhưng phải kiểm tra tính tương thích với `lib-a`: việc Maven chọn `3.14.0` không chứng minh `lib-a` chạy đúng với phiên bản đó.

## 3. Maven: `dependencyManagement` và BOM có thể điều khiển kết quả

Đối với dự án Maven, một cách có chủ đích hơn để thống nhất phiên bản là khai báo trong **`dependencyManagement`**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-b</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

Trong ví dụ minh họa, **phiên bản được quản lý tại ứng dụng** có thể điều khiển phiên bản Commons Lang dùng cho các dependency bắc cầu, giúp chọn `3.14.0` bất kể `lib-a` được khai báo trước. Quy tắc quản lý này có ưu tiên trước phép hòa giải theo độ sâu đối với các dependency bắc cầu thuộc phạm vi nó quản lý.

Cần phân biệt rõ:

- `dependencyManagement` **không tự tải Commons Lang** nếu không có một dependency trực tiếp hoặc bắc cầu dẫn đến artifact đó.
- Nếu `app` đã khai báo Commons Lang trực tiếp với **`<version>` tường minh**, giá trị tường minh trong khai báo trực tiếp đó không đơn giản bị thay bởi một phiên bản được quản lý khác.
- Quy tắc quản lý có phạm vi: một BOM hoặc POM cha không đương nhiên kiểm soát mọi dự án ở ngoài phạm vi kế thừa/nhập của nó.

Với nhiều thư viện thuộc cùng hệ sinh thái, có thể **nhập BOM** bằng `<type>pom</type>` và `<scope>import</scope>` trong `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>library-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`com.example:library-bom:2.0.0` là tọa độ **giả định để minh họa**. BOM quản lý một tập phiên bản đã được bên phát hành quy định; nó không tự thêm tất cả các thư viện trong BOM vào ứng dụng. Để biết phiên bản thật sự áp dụng cho một module, hãy xem POM hiệu lực và cây dependency.

## 4. Gradle: mặc định chọn phiên bản cao hơn trong các yêu cầu

Với Gradle, khi hai nhánh của cùng một dependency graph yêu cầu các phiên bản khác nhau của **cùng module**, quy tắc mặc định thường là **chọn phiên bản cao hơn** theo cách Gradle so sánh các phiên bản được yêu cầu.

Trở lại đồ thị:

```text
app
├── lib-a -> commons-lang3:3.12.0
└── lib-b -> commons-lang3:3.14.0
```

Nếu không có constraints bắt buộc, quy tắc `force`, `strictly`, `reject` hoặc lựa chọn variant khác làm thay đổi kết quả, Gradle chọn **`commons-lang3:3.14.0`** trong số hai phiên bản được yêu cầu. Việc đảo thứ tự khai báo `lib-a` và `lib-b` thông thường **không làm thay đổi kết quả** này.

Điểm quan trọng: Gradle **không tự tìm phiên bản mới nhất trên Maven Central** khi bạn chỉ khai báo các phiên bản cố định. Nó chọn từ các yêu cầu phiên bản xuất hiện trong đồ thị và các ràng buộc có hiệu lực. Chỉ khi bạn dùng phiên bản động, version range hoặc cơ chế tương ứng, tập phiên bản được xem xét mới có thể thay đổi theo metadata của repository.

| Đặc điểm | Maven mặc định | Gradle mặc định |
|---|---|---|
Tiêu chí chính khi xung đột giữa các đường bắc cầu | Đường đi gần gốc nhất | Phiên bản cao hơn giữa các yêu cầu phù hợp |
Hai đường đi cùng độ sâu | Nhánh khai báo trước có thể thắng | Thường vẫn chọn phiên bản cao hơn |
Đổi thứ tự hai dependency trực tiếp | Có thể đổi phiên bản ở trường hợp hòa độ sâu | Thường không đổi phiên bản chỉ vì đổi thứ tự |
Muốn điều khiển kết quả | Direct dependency, `dependencyManagement`, BOM | Direct version request, constraints, platforms, strict/force hoặc resolution rules |
Nguồn để kiểm chứng | `mvn dependency:tree` | `gradle dependencies`, `dependencyInsight` |

**Không nên hiểu “cao hơn” đồng nghĩa “tương thích hơn”.** Một thư viện được biên dịch với phiên bản thấp hơn có thể gặp lỗi khi dùng phiên bản mới nếu API/ABI hoặc hành vi thay đổi. Tên phiên bản theo semantic versioning có thể giúp đánh giá, nhưng không thay thế kiểm thử thực tế.

### Ví dụ Gradle Kotlin DSL

Giả sử `lib-a` và `lib-b` đã được xuất bản với dependency bắc cầu như trên:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:lib-a:1.0.0")
    implementation("com.example:lib-b:1.0.0")
}
```

Đây tiếp tục là **mô hình giả định**, không phải đoạn build có thể resolve từ Central nếu các artifact ví dụ chưa tồn tại. Kết quả Gradle điển hình cho Commons Lang trong runtime classpath là `3.14.0`.

Nếu dùng Groovy DSL (`build.gradle`), phần dependency tương đương:

```groovy
dependencies {
    implementation 'com.example:lib-a:1.0.0'
    implementation 'com.example:lib-b:1.0.0'
}
```

Với dự án Java Library dùng plugin `java-library`, cả `api` và `implementation` đều có thể góp dependency vào graph phù hợp. Tuy nhiên, chúng **không đồng nghĩa**: `api` công khai dependency cho compile classpath của consumer Gradle, còn `implementation` thường không truyền nó sang compile classpath của consumer nhưng vẫn cần trong runtime graph. Vì vậy, hãy so sánh **cùng một configuration** khi đánh giá quy tắc xung đột.

## 5. Điều gì có thể thay đổi kết quả Gradle?

Gradle hỗ trợ nhiều cơ chế kiểm soát phiên bản. Chúng không hoàn toàn tương đương với quy tắc `nearest definition` của Maven.

### 5.1. Khai báo một phiên bản trực tiếp

Ví dụ app đã nhận các yêu cầu `3.12.0` và `3.14.0` từ thư viện bắc cầu, đồng thời khai báo:

```kotlin
dependencies {
    implementation("com.example:lib-a:1.0.0")
    implementation("com.example:lib-b:1.0.0")
    implementation("org.apache.commons:commons-lang3:3.12.0")
}
```

Gradle vẫn có thể chọn **`3.14.0`**, vì một yêu cầu phiên bản trực tiếp `3.12.0` thông thường **không tự động ghim cứng** phiên bản khi có yêu cầu `3.14.0` khác trong graph. Đây là khác biệt quan trọng so với ưu tiên đường đi ngắn của Maven.

### 5.2. Dependency constraint với `strictly`

Khi cần buộc một phiên bản cụ thể, có thể dùng **rich version constraint** trong Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("com.example:lib-a:1.0.0")
    implementation("com.example:lib-b:1.0.0")

    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("3.12.0")
            }
            because("Phiên bản được kiểm thử và phê duyệt cho ứng dụng")
        }
    }
}
```

`strictly("3.12.0")` tạo ràng buộc chặt: Gradle phải chọn phiên bản thỏa ràng buộc, nếu không thể giải quyết đồng thời các yêu cầu chặt khác thì **build có thể thất bại vì xung đột**. Không nên dùng `strictly` chỉ để che giấu lỗi tương thích; trước hết cần xác định vì sao một nhánh yêu cầu phiên bản khác.

Một số lựa chọn liên quan:

| Cơ chế Gradle | Ý nghĩa thực tiễn |
|---|---|
Yêu cầu version thông thường `"3.12.0"` | Mức yêu cầu có thể bị nâng lên khi có yêu cầu version cao hơn |
`prefer("3.12.0")` | Bày tỏ ưu tiên; có thể thua yêu cầu mạnh hơn |
`strictly("3.12.0")` | Giới hạn chặt tập phiên bản được phép chọn; có thể gây lỗi resolution |
`reject("3.13.0")` | Loại một phiên bản bị cấm khỏi lựa chọn phù hợp |
`resolutionStrategy.force(...)` | Ép chọn version cho configuration; cần dùng thận trọng vì có thể che xung đột |

`prefer` và `strictly` là các phần của rich version declaration và dependency constraints. Phải đánh giá chúng trong bối cảnh toàn bộ graph, nhất là khi kết hợp `platform`, metadata của nhà phát hành và các ràng buộc ở dependency khác.

### 5.3. BOM qua `platform` và `enforcedPlatform`

Gradle có thể **tiêu thụ Maven BOM** dưới dạng platform:

```kotlin
dependencies {
    implementation(platform("com.example:library-bom:2.0.0"))
    implementation("com.example:lib-a")
}
```

Đây là ví dụ minh họa với BOM giả định. Một platform thường cung cấp **dependency constraints** để thống nhất phiên bản. Trong Gradle, một phiên bản do platform đề xuất có thể bị thay bởi yêu cầu mạnh hơn từ các nhánh khác, tùy loại constraint. Vì vậy, **đưa BOM vào Gradle không luôn có hiệu lực khóa cứng giống kỳ vọng từ Maven `dependencyManagement`**.

Nếu dùng `enforcedPlatform(...)`, Gradle áp đặt phiên bản từ platform như các phiên bản được ép buộc; điều này có thể lan sang consumer khi xuất bản thư viện Gradle. Chỉ sử dụng khi chủ động muốn áp đặt toàn bộ chính sách phiên bản; đối với thư viện phát hành cho nhiều người dùng, `platform` cùng constraints thích hợp thường dễ tương thích hơn.

### 5.4. Phát hiện xung đột thay vì âm thầm chọn

Khi muốn build thất bại nếu cùng một configuration nhận các version request xung đột, có thể cấu hình:

```kotlin
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

Cách này hữu ích trong dự án muốn xem xét thủ công các lần nâng version, nhưng cần cân nhắc ảnh hưởng tới các configurations khác nhau của build. Nó cũng **không thay thế** một cơ chế chốt phiên bản cố định hay kiểm thử tương thích.

## 6. Maven POM và Gradle Module Metadata có vai trò gì?

Khi một thư viện JVM được xuất bản lên Maven Central, không chỉ JAR chính mà **metadata phát hành** quyết định cách consumer nhìn thấy dependency của thư viện.

### Maven POM

POM của một artifact có thể mô tả:

- Tọa độ `groupId`, `artifactId`, `version` và thông tin dự án.
- Các dependency cùng scope như `compile`, `runtime`, `provided`, `test`.
- Dependency exclusions, optional dependencies và thông tin quản lý dependency trong những ngữ cảnh phù hợp.

Maven đọc POM để dựng graph và áp dụng quy tắc mediation đã nêu. Một POM hợp lệ và khai báo dependency đúng là điều kiện quan trọng để **consumer Maven** sử dụng thư viện ổn định.

### Gradle Module Metadata

Khi thư viện được xuất bản bằng Gradle `maven-publish` từ một Java component, Gradle có thể xuất thêm tệp **`.module`** bên cạnh POM. Gradle Module Metadata mô tả chi tiết hơn các **biến thể** (*variants*), thuộc tính, dependencies và dependency constraints.

Ví dụ với plugin `java-library`:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

`com.example` là namespace **giả định**; để xuất bản thật cần namespace đã xác minh, metadata POM đầy đủ, sources/Javadoc JAR và chữ ký hợp lệ theo quy trình Maven Central. Đoạn trên minh họa chính sách dependency của publication, chưa cấu hình phát hành thực tế.

Với cách ánh xạ thường dùng sang Maven POM, Gradle đưa:

| Dependency trong Java Library | Trong Maven POM sinh ra | Khi consumer Gradle đọc Module Metadata |
|---|---|---|
`api(...)` | Maven `compile` | Thuộc API variant, được cung cấp cho compile graph phù hợp |
`implementation(...)` | Maven `runtime` | Thuộc runtime variant, được cung cấp cho runtime graph phù hợp |

**Maven không sử dụng tệp `.module` để chọn dependency**, còn Gradle có thể ưu tiên Gradle Module Metadata khi repository công bố tệp phù hợp và tính năng này được bật. Nếu chỉ có POM, Gradle xây dựng mô hình phụ thuộc từ thông tin POM. Vì vậy, hai consumer dùng cùng GAV có thể nhìn thấy metadata ở độ chi tiết khác nhau, bên cạnh khác biệt trong thuật toán chọn phiên bản.

Khi cần công bố ràng buộc phiên bản phức tạp cho Gradle consumer, hãy kiểm tra cả **POM sinh ra** và **Gradle Module Metadata**; không phải mọi biểu đạt rich version constraint đều có tương đương đầy đủ trong POM.

## 7. Tự kiểm chứng phiên bản Maven đã chọn

Đặt mình ở thư mục gốc của dự án Maven có dependency thực, sau đó chạy:

```sh
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn help:effective-pom
```

Ý nghĩa:

1. `dependency:tree` liệt kê dependency graph đã giải quyết, kèm phiên bản và scope của dependency xuất hiện.
2. `-Dincludes=...` thu hẹp kết quả về một artifact để dễ nhận diện version được chọn.
3. `help:effective-pom` cho biết mô hình POM sau khi kết hợp parent, profiles và thông tin quản lý dependency có hiệu lực.

Nếu phát hiện phiên bản không mong muốn, cần xem **đường đi tới artifact**, thứ tự khai báo ở nhánh cùng độ sâu và các quy tắc trong `dependencyManagement`. Đừng chỉ sửa số phiên bản trong một POM con khi nguyên nhân thực tế là BOM hoặc POM cha đang quản lý version.

Muốn kiểm chứng việc override bằng khai báo trực tiếp hoặc `dependencyManagement`, hãy chỉnh trong một dự án ví dụ có artifact thực, chạy lại `mvn dependency:tree`, rồi thực thi **test của ứng dụng**. Chọn được phiên bản mong muốn chỉ chứng minh Maven đã resolve thành công, không bảo đảm API/ABI tương thích lúc chạy.

## 8. Tự kiểm chứng phiên bản Gradle đã chọn

Với một ứng dụng Gradle sử dụng plugin Java hoặc Java Library:

```sh
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Trên Windows, dùng `gradlew.bat` thay cho `./gradlew`. Trong dự án nhiều module, chỉ định module, ví dụ:

```sh
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Trong đầu ra `dependencies`, Gradle có thể hiển thị việc chuyển phiên bản, ví dụ theo dạng minh họa:

```text
org.apache.commons:commons-lang3:3.12.0 -> 3.14.0
```

Dấu `->` cho thấy yêu cầu ban đầu được giải quyết thành phiên bản khác. Đây là một **mẫu biểu diễn đầu ra**, không phải kết quả đã chạy cho dự án hiện tại. `dependencyInsight` giúp xác định nguyên nhân lựa chọn phiên bản, các nhánh đem dependency vào và các constraint/rule liên quan. Khi kiểm tra, phải chọn đúng `configuration` vì compile và runtime có thể có graph khác nhau.

Nếu dùng Gradle version catalog (ví dụ `libs.versions.toml`), cần nhớ rằng **version catalog chỉ cung cấp tên và version request tiện dùng**, bản thân nó không mặc nhiên khóa phiên bản cuối cùng khi graph có xung đột. Muốn giữ các phiên bản đã giải quyết giữa những lần build, có thể sử dụng **dependency locking** theo chính sách dự án.

### Checklist khi kết quả Maven và Gradle khác nhau

| Câu hỏi kiểm tra | Maven | Gradle |
|---|---|---|
Artifact đang xét có được yêu cầu ở những phiên bản nào? | `dependency:tree` và POM của các nhánh | `dependencies` và `dependencyInsight` |
Đang so sánh đúng classpath chưa? | Xem scope của dependency | Chọn đúng `compileClasspath` hoặc `runtimeClasspath` |
Có quy tắc quản lý phiên bản không? | `dependencyManagement`, parent POM, BOM | `platform`, constraints, `strictly`, `force` |
Có metadata khác nhau không? | Maven POM | POM hoặc Gradle Module Metadata |
Phiên bản được chọn có chạy được không? | Biên dịch, test, integration test | Biên dịch, test, integration test |

## 9. Các sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
“Maven luôn chọn phiên bản mới nhất.” | Maven mặc định dùng đường đi gần nhất; nếu hòa độ sâu thì nhánh khai báo trước có thể thắng. |
“Gradle tải phiên bản mới nhất hiện có trên Central.” | Với các version request cố định, Gradle thường chọn phiên bản cao hơn **trong graph**, không quét kho để tìm phiên bản mới nhất. |
“Thêm dependency trực tiếp ở Gradle với version thấp là khóa được version.” | Yêu cầu trực tiếp thông thường vẫn có thể bị nâng do yêu cầu cao hơn; cần constraint/rule phù hợp nếu muốn giới hạn chặt. |
“BOM trong Gradle và Maven hoạt động hoàn toàn giống nhau.” | Maven áp dụng dependency management; Gradle dùng platform/constraints và có thể giải quyết khác khi gặp yêu cầu phiên bản mạnh hơn. |
“Build compile thành công tức các phiên bản chắc chắn tương thích runtime.” | Chưa đủ; có thể gặp `NoSuchMethodError`, `NoClassDefFoundError`, thay đổi hành vi hoặc lỗi binary compatibility khi chạy. |
“Cùng GAV thì Maven và Gradle nhận cùng graph.” | Cách chọn version khác nhau và Gradle có thể dùng metadata giàu thông tin hơn POM. |
“Version catalog là lockfile.” | Version catalog mô tả dependency và yêu cầu version; locking chốt kết quả resolution qua cơ chế riêng. |

### Khi phát hiện lỗi ở runtime

Giả sử thư viện `lib-a` được biên dịch với một API chỉ có trong Commons Lang `3.14.0`, nhưng Maven consumer vô tình chọn `3.12.0` vì đường đi gần hơn hoặc nhánh khai báo trước. Mã nguồn của consumer có thể vẫn biên dịch thành công, nhưng lúc chạy một đường gọi cụ thể có thể báo `NoSuchMethodError` nếu bytecode yêu cầu phương thức không tồn tại trong JAR đã được nạp.

Hướng xử lý là xác định version thực tế trên runtime classpath, tra cứu yêu cầu compatibility của các thư viện và **thống nhất một phiên bản đã kiểm thử** bằng direct dependency, quản lý phiên bản hoặc constraint phù hợp. Tránh xử lý bằng cách nhét hai phiên bản cùng artifact vào classpath thông thường.

## 10. Bài tập thực hành và câu hỏi kiểm tra

### Bài tập 1: cùng độ sâu nhưng khác quy tắc

Cho đồ thị:

```text
app
├── a:1.0 -> common:1.5
└── b:1.0 -> common:2.0
```

Giả sử `a` được khai báo trước `b`, không có quy tắc đặc biệt, các yêu cầu đều hợp lệ.

1. Maven mặc định chọn phiên bản nào? **`common:1.5`** vì cùng độ sâu, nhánh `a` đứng trước.
2. Gradle mặc định chọn phiên bản nào? **`common:2.0`** vì đây là phiên bản cao hơn trong các yêu cầu.
3. Đảo thứ tự `a` và `b` thì sao? Maven có thể chọn **`2.0`**; Gradle vẫn thường chọn **`2.0`**.

### Bài tập 2: một phiên bản được khai báo trực tiếp

Từ đồ thị trên, `app` khai báo trực tiếp `common:1.5` và vẫn có nhánh `b` yêu cầu `common:2.0`.

- Maven mặc định chọn **`1.5`** do đường đi trực tiếp gần hơn.
- Gradle mặc định vẫn có thể chọn **`2.0`** do yêu cầu phiên bản cao hơn; muốn giới hạn cứng ở `1.5` cần dùng rule hoặc constraint phù hợp.

### Bài tập 3: BOM và khả năng tái lập

Nhóm dự án phát hành một thư viện JVM dùng `platform` của Gradle để đề xuất phiên bản cho một họ thư viện. Một consumer Gradle có dependency khác yêu cầu phiên bản cao hơn. Câu hỏi: version từ BOM có chắc chắn thắng không?

**Không.** Một platform thông thường áp dụng dependency constraints nhưng không mặc nhiên ép cứng tất cả version. Cần dùng `dependencyInsight` để xác định version thực tế và lý do chọn, rồi cân nhắc constraint chặt hơn hoặc cập nhật các dependency không tương thích.

### Bài tập 4: kiểm chứng trước phát hành

Bạn chuẩn bị phát hành `com.example:document-parser:1.0.0` lên Maven Central; POM và Gradle metadata đã được sinh ra. Bạn cần chứng minh consumer Maven và Gradle không gặp phiên bản Commons Lang ngoài dự kiến.

**Cách làm:** dùng một ứng dụng consumer Maven và một ứng dụng consumer Gradle, khai báo GAV của thư viện sau khi đưa artifact vào kho thử nghiệm hoặc Maven local phù hợp. Chạy `mvn dependency:tree` trên consumer Maven; chạy `dependencies` và `dependencyInsight` trên consumer Gradle ở runtime classpath. Đối chiếu phiên bản, metadata được dùng và chạy kiểm thử tích hợp với những phiên bản đã chọn. Nếu chúng khác nhau, điều chỉnh chính sách version hoặc metadata theo hợp đồng hỗ trợ của thư viện trước khi phát hành chính thức.

## 11. Quy trình thực hành khi có xung đột phiên bản

1. **Xác định đúng artifact xung đột** bằng `groupId:artifactId` và phạm vi classpath liên quan.
2. **Đọc dependency graph đầy đủ** để xác định tất cả nhánh yêu cầu và phiên bản đang được chọn thực tế.
3. **Kiểm tra cơ chế giải quyết tương ứng**: Maven nearest/first và `dependencyManagement`; Gradle phiên bản cao hơn, platform, constraints và resolution rules.
4. **Chọn phiên bản tương thích theo bằng chứng**: tài liệu phát hành, binary compatibility, test của ứng dụng và yêu cầu bảo mật; tránh chỉ chọn theo số phiên bản.
5. **Áp dụng chính sách quản lý phiên bản có chủ đích** rồi kiểm tra lại compile/runtime graph và chạy test.
6. **Khi xuất bản thư viện**, kiểm tra POM và Gradle metadata, sau đó thử tiêu thụ bản phát hành bằng cả Maven và Gradle nếu dự án cần hỗ trợ cả hai hệ sinh thái.

Để phân phối thư viện JVM có nguồn gốc rõ ràng qua Maven Central, điều quan trọng không chỉ là ghi đúng GAV vào POM. Người phát hành và người tiêu thụ còn phải hiểu **công cụ nào quyết định phiên bản cuối cùng**, **quy tắc nào đã được áp dụng** và **metadata nào tham gia resolution**. Maven mặc định ưu tiên đường đi gần nhất; Gradle mặc định thường chọn phiên bản cao hơn giữa các yêu cầu, nhưng cả hai có các cơ chế quản lý phiên bản có thể thay đổi kết quả. Chỉ kết quả kiểm tra graph và thử chạy thực tế mới xác nhận bản build sử dụng dependency như mong đợi.
