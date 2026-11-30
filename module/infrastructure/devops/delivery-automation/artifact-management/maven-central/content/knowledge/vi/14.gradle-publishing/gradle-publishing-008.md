# Kiểm tra gói và metadata trong kho thử nghiệm cục bộ trước khi tải lên

## 1. Vì sao cần thử publication trước khi phát hành?

Một lệnh Gradle build thành công chỉ cho biết mã nguồn đã được xử lý theo cấu hình của project. Nó chưa chứng minh publication có đủ artifact, POM mô tả đúng dependency, Gradle Module Metadata phản ánh đúng variant, hay consumer bên ngoài có thể tải và sử dụng thư viện.

Với một thư viện JVM, người phát hành thường cần kiểm tra:

- JAR chính có đúng class và resource của phiên bản dự kiến.
- Sources JAR và Javadoc JAR được tạo, gắn đúng classifier và cùng version.
- POM có đúng GAV, metadata dự án, dependency scope và thông tin license/SCM.
- Gradle Module Metadata, nếu được xuất bản, mô tả đúng các variant, attributes và dependency constraints.
- Chữ ký và checksum được tạo đúng cho các tệp theo yêu cầu phát hành.
- Một project consumer độc lập có thể resolve đúng tọa độ và chạy được.

Kho thử nghiệm cục bộ giúp kiểm tra đầu ra publication mà không gửi artifact lên Maven Central. Đây là cổng kiểm tra hữu ích trong quy trình xuất bản thư viện JVM: nhóm có thể sửa cấu hình, publish lại và thử từ góc nhìn consumer trước khi tạo deployment chính thức.

Sau bài học, người học có thể phân biệt Maven Local với một file-based staging repository, cấu hình Gradle Maven Publish, chạy đúng task publish, đọc cấu trúc repository, kiểm tra artifact/metadata/chữ ký và xác minh publication bằng Maven hoặc Gradle consumer.

## 2. Hai cách publish thử nghiệm trong Gradle

Gradle Maven Publish Plugin hỗ trợ hai cách phổ biến để đưa publication vào kho cục bộ:

| Cách | Nơi ghi | Mục đích |
| --- | --- | --- |
| **publishToMavenLocal** | Maven local repository của người dùng, thường là thư mục .m2/repository | Thử nhanh việc cài artifact vào local Maven repository |
| **Publish tới Maven repository có URL file:** | Một thư mục do project chỉ định, ví dụ build/test-repository | Tạo staging repository cô lập, dễ kiểm tra và xóa cùng build output |

Hai cách này đều không tải artifact lên Maven Central. Chúng chỉ ghi vào máy đang chạy Gradle.

### 2.1. Maven Local

Với plugin maven-publish, Gradle tạo task publishToMavenLocal và task theo từng publication, ví dụ publishMavenJavaPublicationToMavenLocal. Lệnh:

```bash
./gradlew publishToMavenLocal
```

Trên Windows:

```powershell
.\gradlew.bat publishToMavenLocal
```

Artifact được cài vào Maven local repository. Trên Linux/macOS, vị trí mặc định thường là ~/.m2/repository; trên Windows là thư mục .m2/repository bên trong profile người dùng. Vị trí có thể thay đổi theo cấu hình Maven hoặc Gradle.

Project consumer có thể khai báo mavenLocal() để resolve artifact đã cài. Tuy nhiên, Maven Local là kho dùng chung của máy, có thể chứa nhiều phiên bản hoặc artifact do các project khác tạo. Vì vậy, nó dễ làm bài kiểm tra bị ảnh hưởng bởi trạng thái cũ trên máy developer.

### 2.2. File-based staging repository

Một lựa chọn dễ tái lập hơn là khai báo repository thử nghiệm nằm trong build directory của project publisher. Ví dụ với Groovy DSL:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.4.0-rc.1'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'report-core'
        }
    }

    repositories {
        maven {
            name = 'localTest'
            url = layout.buildDirectory.dir('test-repository').get().asFile.toURI()
        }
    }
}
```

Ví dụ dùng GAV giả định com.example:report-core:1.4.0-rc.1. Hãy thay group, artifact và version bằng giá trị của project. Version có hậu tố -rc.1 chỉ là ví dụ cho candidate thử nghiệm; không phát hành version thử nghiệm này như một release ổn định nếu chính sách sản phẩm không cho phép.

Gradle tạo task theo tên publication và repository. Với ví dụ trên, có thể chạy:

```bash
./gradlew tasks --all
./gradlew publishMavenJavaPublicationToLocalTestRepository
```

Hoặc publish tất cả publication tới repository có tên localTest:

```bash
./gradlew publishAllPublicationsToLocalTestRepository
```

Trên Windows, dùng .\gradlew.bat thay cho ./gradlew. Tên task được tạo từ tên publication và tên repository; nếu đổi mavenJava hoặc localTest, tên task cũng thay đổi. Có thể dùng tasks --all để xem task thực tế mà Gradle đã tạo.

Thư mục đầu ra trong ví dụ là build/test-repository. Vì nó nằm trong build directory, nhóm có thể xóa output khi cần build sạch. Không đặt staging repository bên trong thư mục nguồn được đóng gói vào JAR.

## 3. Hiểu publication trước khi publish

Kho thử nghiệm chỉ phản ánh đúng những gì Gradle được cấu hình để publish. Với maven-publish, publication thường được tạo từ component:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'report-core'
        }
    }
}
```

components.java lấy component do Java plugin cung cấp. Nếu project dùng java-library, component có thể mô tả các variant API và runtime; Gradle sử dụng thông tin đó để tạo publication metadata.

Với các artifact bổ sung, có thể attach thủ công nếu project có yêu cầu riêng:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'report-core'
            artifact(tasks.named('customDocsJar'))
        }
    }
}
```

Đây chỉ là ví dụ khi task customDocsJar đã được khai báo và tạo archive phù hợp. Với Sources JAR và Javadoc JAR tiêu chuẩn, withSourcesJar() và withJavadocJar() thường là cách tích hợp đơn giản hơn.

Không nên nhầm implementation/api configuration với artifact classifier. Dependency configuration điều khiển metadata dependency; classifier như sources và javadoc nhận diện các archive bổ sung của cùng module/version.

## 4. Publish và đọc cấu trúc Maven repository

Sau khi chạy task publish tới localTest, repository thường có layout Maven:

```text
build/test-repository/
└── com/
    └── example/
        └── report-core/
            └── 1.4.0-rc.1/
                ├── report-core-1.4.0-rc.1.pom
                ├── report-core-1.4.0-rc.1.module
                ├── report-core-1.4.0-rc.1.jar
                ├── report-core-1.4.0-rc.1-sources.jar
                └── report-core-1.4.0-rc.1-javadoc.jar
```

Tên và tập tin thực tế phụ thuộc publication, plugin và cấu hình signing. Nếu Gradle Module Metadata được tạo, file .module đi kèm mô tả chi tiết hơn về các variant của component. Nếu Sources/Javadoc JAR không được cấu hình hoặc attach, chúng sẽ không xuất hiện.

Đường dẫn repository phản ánh groupId bằng cách thay dấu chấm thành thư mục. Ví dụ com.example trở thành com/example; sau đó là artifactId và version. Tên tệp dùng artifactId, version và classifier tương ứng.

### 4.1. Kiểm tra GAV và tên tệp

Đối chiếu các điểm:

- Thư mục group path có đúng với groupId không?
- Tên thư mục artifact có khớp artifactId không?
- Tên version directory và tên tệp có cùng version không?
- JAR chính có classifier rỗng không?
- Sources JAR có hậu tố -sources, Javadoc JAR có hậu tố -javadoc không?
- Không có tệp cũ từ version khác hoặc artifact không thuộc publication?

Nếu tọa độ hoặc tên tệp sai, hãy sửa cấu hình publication rồi publish lại vào staging repository sạch. Không sửa tên tệp bằng tay sau publish vì metadata và chữ ký có thể không còn khớp.

### 4.2. Kiểm tra POM

Mở file POM trong version directory và xác nhận:

| Thành phần | Điều cần xem |
| --- | --- |
| groupId, artifactId, version | Khớp GAV dự kiến |
| name, description, url | Mô tả đúng thư viện |
| licenses | License thật của dự án |
| developers | Thông tin publisher phù hợp |
| scm | URL/connection trỏ tới source repository thật |
| dependencies | Đúng dependency và scope cho consumer Maven |
| dependencyManagement/BOM | Version constraints và import được mô tả đúng nếu có |
| packaging | Phù hợp loại artifact |

Ví dụ POM có thể chứa:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.4.0-rc.1</version>
<packaging>jar</packaging>
<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.16</version>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

Đây là POM minh họa. Scope thực tế phụ thuộc vào việc dependency thuộc API hay implementation và metadata được sinh từ component. Không tự đổi scope trong POM output để sửa nhanh; sửa khai báo Gradle hoặc cấu hình publication rồi tạo lại.

## 5. Kiểm tra Gradle Module Metadata

Gradle Module Metadata thường được xuất bản dưới dạng file .module. Nó bổ sung thông tin cho Gradle consumer về các variant, attributes, dependency constraints và capabilities. POM vẫn quan trọng vì Maven consumer chủ yếu đọc POM.

Khi mở .module, hãy tìm:

- Component identity: group, module và version.
- Các variant, ví dụ apiElements và runtimeElements.
- Attributes như usage, category, library elements và target JVM version nếu có.
- Dependencies và constraints gắn với từng variant.
- Files/artifacts và classifier được khai báo.

Không nên đọc file .module như một bản sao XML của POM. Nó mô tả mô hình variant của Gradle; Maven consumer không xử lý đầy đủ các tính năng đặc thù này.

### 5.1. So sánh POM và .module

| Nội dung | POM | Gradle Module Metadata |
| --- | --- | --- |
| Tọa độ module | Có | Có |
| Dependency scopes | Compile/runtime và các scope Maven | Dependency gắn với variant |
| Variant selection | Hạn chế hơn | Có attributes và variant selection |
| Dependency constraints/platform | Có thể biểu diễn một phần qua dependencyManagement/BOM | Biểu diễn trực tiếp theo mô hình Gradle |
| API/runtime separation | Thường ánh xạ qua compile/runtime scopes | Có thể giữ thông tin variant API/runtime |
| Maven compatibility | Là metadata chính cho Maven | Maven không tiêu thụ đầy đủ định dạng này |

Nếu consumer Gradle resolve được nhưng Maven consumer thiếu dependency, hãy xem cả POM lẫn .module. Ngược lại, nếu Gradle chọn sai variant, hãy kiểm tra attributes và component publication thay vì chỉ nhìn POM.

### 5.2. Metadata marker trong POM

Gradle có thể thêm marker trong POM cho biết Gradle Module Metadata tương ứng tồn tại. Khi Gradle resolve module từ repository hỗ trợ metadata, nó có thể chọn .module theo marker này. Không nên xóa marker hoặc sửa .module bằng tay trong staging repository; thay đổi cần thực hiện từ publication configuration và được tạo lại bởi Gradle.

## 6. Kiểm tra nội dung JAR và artifact đính kèm

### 6.1. Liệt kê nội dung archive

Dùng JDK jar để xem các entry:

```bash
jar tf build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1.jar
jar tf build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1-sources.jar
jar tf build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1-javadoc.jar
```

Trên Windows PowerShell, lệnh jar tương tự nếu JDK bin directory có trong PATH. Thay đường dẫn nếu groupId, artifactId hoặc version của project khác ví dụ.

Trong JAR chính, kiểm tra:

- Class được đóng gói nằm trong package mong đợi.
- Resource cần cho runtime có mặt.
- Không có test class, tệp .env, private key, token hoặc file cấu hình máy cá nhân.
- META-INF/services có service provider file nếu thư viện dùng ServiceLoader.
- Manifest và module-info.class phù hợp với cấu hình module của project.

Trong Sources JAR, kiểm tra source code tương ứng với binary và không chứa test source ngoài dự kiến. Trong Javadoc JAR, kiểm tra các trang API được sinh và link/tài nguyên cần thiết.

### 6.2. Kiểm tra checksum

Có thể tạo checksum để ghi nhận chính xác artifact đã kiểm tra:

```bash
sha256sum build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1.jar
```

Trên Windows:

```powershell
Get-FileHash build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1.jar -Algorithm SHA256
```

Lưu checksum cùng build record hoặc release candidate report. Checksum giúp so sánh byte-for-byte giữa tệp đã kiểm tra và tệp chuẩn bị upload; nó không thay thế chữ ký số hay xác minh danh tính publisher.

## 7. Kiểm tra chữ ký trong kho thử nghiệm

Nếu project có cấu hình Gradle Signing Plugin, publication có thể tạo chữ ký detached cho các artifact được ký. Ví dụ cấu hình cơ bản:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
    id 'signing'
}

signing {
    sign publishing.publications.mavenJava
}
```

Khi ký bằng in-memory key trong CI, private key và passphrase phải được lấy từ secret manager. Không ghi giá trị thật vào build script hoặc repository. Cú pháp truyền key phụ thuộc cách nhóm quản lý GPG/PGP và phiên bản Gradle.

Sau khi publish, xem repository có các file .asc tương ứng hay không. Xác minh một chữ ký cụ thể bằng GnuPG:

```bash
gpg --verify report-core-1.4.0-rc.1.jar.asc report-core-1.4.0-rc.1.jar
```

Chạy trong thư mục chứa artifact và chữ ký, hoặc cung cấp đường dẫn đầy đủ. Public key tương ứng phải được import vào keyring. Đối chiếu fingerprint với thông tin publisher công bố qua kênh tin cậy.

Kho thử nghiệm chỉ cho phép xác minh rằng build đã tạo ra những gì được mong đợi. Trước khi gửi Central, cần đối chiếu danh sách chữ ký bắt buộc trong yêu cầu Maven Central hiện hành; không suy luận rằng chỉ vì local publish thành công nên bundle chắc chắn hợp lệ.

## 8. Thử publication từ một project consumer độc lập

Kiểm tra có giá trị nhất là tạo một project consumer riêng, chỉ phụ thuộc vào GAV đã publish. Không dùng project dependency, composite build hay includeBuild vì các cơ chế đó có thể bỏ qua metadata Maven của artifact.

### 8.1. Consumer Gradle với file repository

Trong project consumer mới, khai báo repository thử nghiệm và Maven Central để tải dependency bắc cầu:

```groovy
repositories {
    maven {
        url = uri('../publisher/build/test-repository')
    }
    mavenCentral()
}

dependencies {
    implementation 'com.example:report-core:1.4.0-rc.1'
}
```

Đường dẫn ../publisher/build/test-repository là ví dụ tương đối tính từ project consumer. Điều chỉnh để trỏ đúng thư mục staging trên máy. Repository thử nghiệm cần đứng trước nguồn khác có thể chứa cùng GAV để tránh resolve nhầm bản cũ.

Sau đó chạy:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency report-core --configuration runtimeClasspath
./gradlew test
```

Kiểm tra consumer compile được khi gọi API công khai và chạy được các đường xử lý cần dependency runtime. Nếu project hỗ trợ nhiều variant, thử các usage tương ứng với cam kết của thư viện.

### 8.2. Consumer Maven với file repository

Trong POM của consumer thử nghiệm, khai báo repository file và dependency:

```xml
<repositories>
  <repository>
    <id>local-staging</id>
    <url>file:///absolute/path/to/publisher/build/test-repository</url>
  </repository>
</repositories>

<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>report-core</artifactId>
    <version>1.4.0-rc.1</version>
  </dependency>
</dependencies>
```

Thay file:///absolute/path/to/... bằng đường dẫn tuyệt đối tới repository thử nghiệm. Trên Windows, dùng URI dạng file phù hợp với đường dẫn đã escape; không dùng đường dẫn ổ đĩa thô làm URL Maven.

Chạy:

```bash
mvn dependency:tree
mvn test
```

Consumer Maven đọc POM; nó không dùng đầy đủ Gradle Module Metadata. Vì vậy, kiểm thử cả Maven lẫn Gradle giúp phát hiện khác biệt giữa hai loại metadata mà publisher phát hành.

### 8.3. Vì sao consumer phải độc lập?

Consumer độc lập phát hiện những vấn đề thường bị che trong project publisher:

- Dependency chỉ có trong compile/test classpath của publisher nhưng không được publish.
- POM thiếu hoặc sai scope.
- Sources/Javadoc artifact bị attach sai version/classifier.
- Resource hoặc service provider không được đưa vào JAR.
- Gradle metadata thiếu variant hoặc attributes.
- Consumer đang vô tình resolve artifact cũ từ Maven Local hoặc repository khác.

Nếu thử bằng publishToMavenLocal, consumer có thể dùng mavenLocal() để tải artifact. Tuy nhiên, file-based staging repository thường dễ kiểm soát hơn vì có đường dẫn riêng cho đúng lần build.

## 9. Kiểm tra trạng thái sạch và tránh artifact cũ

Khi publish lặp lại cùng GAV vào một thư mục staging, file cũ có thể còn lại nếu publication mới không tạo ra artifact tương ứng. Điều này làm người kiểm tra tưởng rằng build mới vẫn tạo Sources JAR hoặc chữ ký dù thực tế không có.

Để tránh:

1. Dùng version candidate rõ ràng và nhất quán.
2. Xóa staging directory của lần thử trước khi bắt đầu một lần kiểm tra mới.
3. Chạy task publish từ đúng project và đúng publication.
4. Liệt kê toàn bộ file sau publish, đối chiếu với danh sách kỳ vọng.
5. Tạo consumer mới hoặc refresh dependency cache khi cần xác minh lại.
6. Ghi checksum để biết consumer đã dùng đúng bộ artifact vừa kiểm tra.

Với Maven Local, không xóa toàn bộ ~/.m2/repository để làm sạch một artifact. Chỉ thao tác đúng thư mục group/artifact/version thuộc thử nghiệm nếu cần; Maven Local có thể chứa dependency và artifact của nhiều dự án khác.

## 10. Quyết định khi nào được chuyển sang upload

Chỉ chuyển candidate sang bước upload khi các điều kiện sau đã đạt:

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| GAV | Namespace, artifactId và version đúng release |
| JAR | Nội dung class/resource đúng, không chứa tệp ngoài ý muốn |
| Sources/Javadoc | Đủ artifact, đúng classifier/version và có nội dung |
| POM | Metadata và dependency scopes chính xác |
| Gradle Module Metadata | Variant, attributes và dependency constraints hợp lý nếu được publish |
| Chữ ký | Các tệp bắt buộc có chữ ký hợp lệ, fingerprint được xác minh |
| Consumer Gradle | Resolve, compile và test thành công từ file repository |
| Consumer Maven | Resolve và test thành công từ file repository |
| Provenance | Có commit, build ID và checksum của bộ artifact đã kiểm tra |

Kho thử nghiệm cục bộ không kiểm tra được mọi hành vi của Central Publisher Portal, chẳng hạn quyền namespace, token, validation phía server hoặc trạng thái publish công khai. Những bước đó cần được xác minh trong quy trình upload riêng sau khi candidate đã đạt các kiểm tra local.

## 11. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — publish tới staging repository

Tạo project Gradle Java library có GAV giả định com.example:report-core:1.4.0-rc.1, cấu hình maven-publish, withSourcesJar() và withJavadocJar(). Tạo file repository trong build directory, chạy task publish tương ứng và liệt kê cấu trúc thư mục.

### Bài 2 — đọc metadata

Mở POM và .module của publication. Ghi lại GAV, dependency, scope/variant, classifier và attributes. Giải thích điểm khác nhau giữa metadata Maven và Gradle Module Metadata; xác định một dependency nào cần compile và một dependency chỉ cần runtime nếu ví dụ có.

### Bài 3 — consumer độc lập

Tạo project Gradle và Maven riêng. Chỉ khai báo GAV publication và file repository. Chạy dependency tree, compile và test. Ghi lại lỗi nếu consumer thiếu dependency hoặc artifact không có resource cần thiết.

### Bài 4 — kiểm tra tính toàn vẹn

Nếu publication có chữ ký, xác minh các file .asc bằng public key và ghi lại fingerprint. Tạo SHA-256 cho JAR, POM và archive đính kèm. Mô tả cách đối chiếu checksum giữa staging repository và bundle sắp upload.

### Câu hỏi tự đánh giá

1. publishToMavenLocal ghi artifact vào đâu và khác file-based staging repository như thế nào?
2. Vì sao file repository riêng thường dễ tái lập hơn Maven Local?
3. Gradle tạo task publish tới repository có tên như thế nào?
4. POM và .module cung cấp những thông tin gì khác nhau?
5. Vì sao consumer test không nên dùng project dependency hoặc composite build?
6. Vì sao phải kiểm tra JAR, Sources JAR và Javadoc JAR sau khi publish?
7. Chữ ký hợp lệ và checksum có vai trò gì khác nhau?
8. Những điều gì vẫn cần kiểm tra ở Central Publisher Portal dù local staging đã đạt?

Kiểm tra publication trong kho thử nghiệm giúp publisher phát hiện lỗi GAV, artifact, POM, Gradle metadata và dependency trước khi upload. Khi một consumer độc lập có thể resolve và sử dụng đúng bộ tệp từ repository cục bộ, nhóm đã có bằng chứng kỹ thuật tốt hơn để chuyển candidate sang bước xuất bản Maven Central.
