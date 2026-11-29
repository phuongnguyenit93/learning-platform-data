# Cố định phiên bản processor và kiểm chứng build sạch

Annotation processor là một phần của chuỗi công cụ biên dịch. Nó chạy trong lúc build, đọc mô hình mã nguồn và có thể sinh thêm Java source, class hoặc resource. Vì vậy, thay đổi phiên bản processor, dependency bắc cầu, JDK, compiler plugin hoặc cách build xử lý incremental đều có thể làm thay đổi mã được sinh ra và artifact cuối cùng.

Một build đáng tin cậy cần trả lời được các câu hỏi: processor nào đã chạy, phiên bản nào được nạp, dependency của processor có bị thay thế hay không, mã sinh ra có ổn định giữa các lần build không, và build incremental hoặc build cache có trả lại đúng output không. Bài viết tập trung vào việc cố định processor, kiểm chứng dependency, tạo build có thể tái lập và kiểm tra output sinh ra trong CI.

**Bối cảnh JDK:** từ Java 23, `javac` không chạy annotation processor nếu dự án không cấu hình hoặc yêu cầu annotation processing tường minh. JDK 27 tiếp tục chính sách này. Do processor là mã thực thi ở build time, việc pin phiên bản và giới hạn processor được phép chạy là một phần của kiểm soát chuỗi cung ứng phần mềm.

## 1. Vì sao phải pin processor như một dependency thực thi?

Processor không chỉ cung cấp annotation để source code tham chiếu. Processor được nạp và chạy trong tiến trình compiler, có thể đọc source, class và resource, rồi tạo ra nội dung được đưa vào artifact. Nếu processor đổi phiên bản, output có thể thay đổi dù source của ứng dụng không đổi.

Ví dụ, hai phiên bản của một mapper processor có thể:

- Sinh tên phương thức hoặc cách triển khai khác nhau.
- Thay đổi chiến lược null-check, mapping collection hoặc xử lý nested object.
- Thay đổi annotation hoặc API mà mã sinh ra cần dùng.
- Sửa lỗi, thêm cảnh báo hoặc thay đổi cách xác định source element.
- Kéo theo phiên bản khác của thư viện hỗ trợ trong runtime của processor.

Nếu khai báo processor bằng version range, dynamic version hoặc `SNAPSHOT`, hai máy build có thể resolve ra các artifact khác nhau dù cùng checkout một commit. Vì thế, hãy cố định cả processor trực tiếp, dependency bắc cầu và các plugin thực hiện compile.

| Thành phần | Nên cố định điều gì? | Lý do |
| --- | --- | --- |
| Annotation processor | Tọa độ và phiên bản chính xác | Kiểm soát mã được thực thi và source được sinh |
| Dependency bắc cầu của processor | Phiên bản đã resolve | Tránh thay đổi hành vi do thư viện runtime của processor |
| Compiler plugin | Phiên bản plugin Maven hoặc Gradle plugin | Giữ ổn định cách gọi compiler và cấu hình processor |
| JDK chạy compiler | Toolchain/JDK được chọn rõ ràng | JDK ảnh hưởng đến javac, API compiler và class file đầu ra |
| Build tool wrapper | Phiên bản Maven/Gradle và checksum phân phối nếu hỗ trợ | Giữ ổn định môi trường điều phối build |
| Annotation API | Phiên bản compile-time phù hợp | Đảm bảo source nhìn thấy đúng annotation mà processor xử lý |

`--release` chỉ chọn quy tắc ngôn ngữ, API Java và định dạng class file mục tiêu. Nó không thay thế việc cố định JDK thực sự chạy compiler. Nếu CI dùng JDK 27 để compile `--release 17`, compiler vẫn là `javac` của JDK 27.

## 2. Cố định dependency processor trong Maven

Với Maven 3 và Maven Compiler Plugin 3.x, có thể khai báo processor path cùng tên processor cụ thể. Đặt phiên bản processor và compiler plugin trong `properties` hoặc `dependencyManagement` để việc nâng cấp trở thành thay đổi có chủ đích:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <maven.compiler.plugin.version>3.15.0</maven.compiler.plugin.version>
    <processor.version>1.2.3</processor.version>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven.compiler.plugin.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>

    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <annotationProcessors>
                    <annotationProcessor>com.example.GenerateProcessor</annotationProcessor>
                </annotationProcessors>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>generate-processor</artifactId>
                        <version>${processor.version}</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Các phiên bản `1.2.3` và `3.15.0` trong ví dụ là giá trị minh họa được pin cố định; hãy thay bằng phiên bản đã kiểm thử của dự án. `annotationProcessors` giới hạn tên lớp được gọi. `annotationProcessorPaths` giới hạn nơi nạp processor và dependency runtime của nó. Dependency annotation mà source code tham chiếu vẫn phải có trên compile classpath.

Với Maven 4 và Maven Compiler Plugin 4.x, tài liệu plugin hiện hành khuyến nghị khai báo processor như dependency với type rõ ràng:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>generate-processor</artifactId>
    <version>${processor.version}</version>
    <type>classpath-processor</type>
</dependency>
```

Nếu processor là module, dùng `modular-processor`. Type tổng quát `processor` yêu cầu plugin tự suy đoán classpath hay module path; khi biết dạng đóng gói, nên chọn type cụ thể. `annotationProcessorPaths` và `annotationProcessorPathsUseDepMgmt` đã được đánh dấu deprecated trong tài liệu Maven Compiler Plugin 4.x. Plugin 4.x hiện được tài liệu công bố dưới dạng beta; hãy cố định đúng phiên bản beta nếu chủ động sử dụng và không tự động nâng plugin trong CI.

### Kiểm tra dependency graph của Maven

Pin phiên bản trực tiếp chưa đủ nếu dependency bắc cầu của processor vẫn thay đổi. Có thể kiểm tra cây dependency đã resolve và effective POM:

```shell
mvn -B -ntp dependency:tree -Dverbose
mvn -B -ntp help:effective-pom
```

Kiểm tra các điểm sau trong kết quả:

- Processor đúng group, artifact và version đã dự kiến.
- Các dependency bắc cầu của processor không bị kéo sang phiên bản ngoài ý muốn.
- Compiler plugin có phiên bản cụ thể, không dựa vào version mặc định từ môi trường.
- Profile CI không ghi đè processor path hoặc JDK toolchain một cách âm thầm.

Maven không có lockfile dependency tích hợp tương đương Gradle dependency locking. Hãy dùng version cụ thể, `dependencyManagement` hoặc BOM đã pin, Maven Wrapper với distribution cố định và chính sách kiểm tra checksum/signature của repository hoặc công cụ chuỗi cung ứng đang dùng.

## 3. Cố định dependency processor trong Gradle

Gradle tách processor khỏi compile classpath bằng configuration `annotationProcessor` và `testAnnotationProcessor`. Khai báo phiên bản cụ thể trong version catalog giúp tập trung quản lý phiên bản:

```toml
# gradle/libs.versions.toml
[versions]
generateProcessor = "1.2.3"

[libraries]
generate-processor = { module = "com.example:generate-processor", version.ref = "generateProcessor" }
```

```kotlin
// build.gradle.kts
plugins {
    java
}

dependencies {
    annotationProcessor(libs.generate.processor)
    testAnnotationProcessor("com.example:test-processor:2.4.1")
}
```

Không dùng `1.+`, version range, `latest.release` hoặc `SNAPSHOT` cho processor trong build phát hành. Nếu một artifact chứa cả annotation API và processor, khai báo riêng trên compile classpath và `annotationProcessor` theo đúng nhu cầu; hai configuration có mục đích khác nhau.

### Dependency locking

Dependency locking lưu các phiên bản đã resolve, gồm cả dependency bắc cầu, trong lockfile được đưa vào version control. Có thể bật locking cho mọi configuration của project:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Sau đó resolve các configuration cần thiết để tạo lock state:

```shell
./gradlew :app:dependencies --configuration annotationProcessor --write-locks
./gradlew :app:dependencies --configuration testAnnotationProcessor --write-locks
```

Trong multi-project build, thực hiện với từng project/source set có processor. `lockAllConfigurations()` áp dụng cho các configuration của project nhưng không tự bao gồm `buildscript` classpath; nếu cần pin dependency của build script hoặc plugin legacy, phải cấu hình locking cho classpath tương ứng. Lockfile cần được commit. Khi nâng processor, cập nhật lock có chủ đích rồi review toàn bộ diff, bao gồm thay đổi dependency bắc cầu.

Gradle khuyến nghị không dùng dependency locking để cố định nội dung của dependency thay đổi như `SNAPSHOT`: cùng tọa độ và version vẫn có thể được publish lại với nội dung khác. Hãy dùng release bất biến cho build phát hành.

## 4. Kiểm chứng tính toàn vẹn và nguồn gốc artifact

Pin version trả lời câu hỏi “đã yêu cầu tọa độ nào?”. Nó không bảo đảm bytes tải về đúng với artifact đã được kiểm tra trước đó. Cần phân biệt:

- **Checksum** kiểm tra tính toàn vẹn: file tải về có đúng fingerprint đã ghi nhận hay không.
- **Signature** kiểm tra nguồn gốc: artifact có được ký bởi khóa mà tổ chức tin cậy hay không.
- **Version lock** cố định phiên bản được resolve, không tự xác minh nội dung artifact.

### Gradle dependency verification

Gradle hỗ trợ dependency verification bằng file `gradle/verification-metadata.xml`. Khi file này tồn tại, Gradle kiểm tra artifact và metadata đã resolve trong quá trình build. Có thể khởi tạo metadata bằng SHA-256 và chữ ký PGP nếu repository cung cấp:

```shell
./gradlew --write-verification-metadata sha256,pgp
```

Quá trình bootstrap lấy checksum/signature từ repository đang được cấu hình. Đây là điểm khởi đầu, không phải bằng chứng độc lập rằng dependency đáng tin. Hãy review metadata được sinh, xác minh checksum hoặc fingerprint chữ ký với nguồn phát hành chính thức khi có thể, rồi commit file verification cùng dự án.

Checksum giúp phát hiện bytes bị thay đổi nhưng không chứng minh ai đã phát hành artifact. Signature gắn artifact với khóa ký; khóa đó chỉ đáng tin khi được xác minh và phê duyệt. Gradle hỗ trợ cả hai và có thể kiểm tra artifact, metadata, plugin cùng dependency bắc cầu. Khi verification thất bại, không thêm checksum mới một cách máy móc; trước hết xác định artifact thay đổi hợp lệ, repository trả nội dung khác hay có dấu hiệu bị can thiệp.

### Maven và repository

Với Maven, pin version trong POM không thay thế kiểm tra artifact. Hãy dùng repository được quản lý, chính sách checksum/signature của repository manager và quy trình xác minh artifact theo chính sách tổ chức. Không giả định Maven dependency tree tự xác thực bytes của JAR. Với processor, cần kiểm tra cả artifact chính lẫn dependency runtime của processor.

## 5. Cố định môi trường để build có thể tái lập

Một build có thể tái lập (*reproducible build*) tạo ra artifact giống từng byte khi đầu vào và môi trường build tương đương. Processor cần đặc biệt chú ý vì mã sinh ra có thể phụ thuộc vào thứ tự duyệt element, thời gian, locale, filesystem hoặc biến môi trường.

Các đầu vào nên được cố định hoặc khai báo rõ:

- Commit source code và mọi file cấu hình của processor.
- Phiên bản JDK, vendor/toolchain và `--release` mục tiêu.
- Phiên bản Maven/Gradle Wrapper và compiler plugin.
- Processor cùng toàn bộ dependency bắc cầu.
- Encoding, locale, timezone và các tham số processor.
- Resource mà processor đọc, ví dụ schema, file cấu hình hoặc template.
- Repository, checksum và signature metadata của dependency.

Processor nên tạo output xác định:

- Sắp xếp danh sách type, method hoặc entry trước khi sinh mã; không dựa vào thứ tự không được bảo đảm của collection.
- Không ghi thời điểm hiện tại, đường dẫn máy cá nhân, username hoặc giá trị ngẫu nhiên vào source.
- Không đọc network hoặc file ngoài build input mà không khai báo và kiểm soát.
- Dùng encoding và line ending thống nhất.
- Dùng `Filer` để tạo source/resource theo hợp đồng của annotation processing.
- Giữ tên file, package và nội dung sinh ra ổn định khi đầu vào không đổi.

### Maven reproducible archive

Maven khuyến nghị dùng các phiên bản plugin có hỗ trợ reproducible build và đặt `project.build.outputTimestamp` cố định:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

Giá trị timestamp phải được quản lý theo quy trình release của dự án; không lấy thời điểm chạy build nếu mục tiêu là tạo archive giống nhau. Maven 3.10.0+ và Maven 4.0.0-beta-5 bật chế độ reproducible build mặc định cho các plugin hỗ trợ, nhưng vẫn cần kiểm tra từng plugin tạo archive hoặc resource.

Có thể so sánh hai lần build:

```shell
mvn -B -ntp clean install
mvn -B -ntp clean verify artifact:compare
```

Lệnh so sánh cục bộ giúp phát hiện khác biệt như timestamp. Nó chưa chứng minh build tái lập từ máy độc lập vì vẫn có thể rò rỉ username, thư mục làm việc, JDK hoặc cấu hình máy. Muốn kiểm chứng mạnh hơn, chạy lại trên runner hoặc container sạch với cùng toolchain và so sánh artifact.

## 6. Incremental annotation processing trong Gradle

Gradle hỗ trợ incremental annotation processing, nhưng processor phải khai báo rõ loại xử lý. Processor không opt-in sẽ khiến compile task phải full recompilation.

Processor đăng ký loại xử lý trong file bên trong JAR:

```text
META-INF/gradle/incremental.annotation.processors
```

Ví dụ:

```text
com.example.EntityProcessor,isolating
com.example.ServiceRegistryProcessor,aggregating
```

Hai loại chính có ý nghĩa khác nhau:

| Loại | Đặc điểm | Ví dụ |
| --- | --- | --- |
| `isolating` | Mỗi output được tạo từ một annotated element và thông tin có thể truy vết từ element đó | Sinh `CustomerMapper` từ riêng class `Customer` |
| `aggregating` | Một output tổng hợp nhiều annotated element không liên quan trực tiếp | Sinh registry chứa tất cả class có `@Service` |

### Quy tắc của isolating processor

- Mọi quyết định sinh output hoặc validation message cho một type phải dựa trên type đó và thông tin có thể truy cập từ AST của nó.
- Không dựa vào các element không liên quan trong `RoundEnvironment`.
- Mỗi file được tạo qua `Filer` phải khai báo chính xác một originating element.
- Khi source origin được sửa, file được sinh từ nó được biên dịch lại; khi source bị xóa, file được sinh từ nó cũng được xóa.

Nếu processor kết hợp nhiều element không liên quan để tạo một file, phải khai báo `aggregating`. Gắn nhãn `isolating` sai có thể khiến Gradle bỏ qua source cần xử lý lại và tạo output cũ.

Với processor `aggregating`, Gradle phải xử lý lại các annotated source thuộc phạm vi processor khi đầu vào thay đổi, sau đó biên dịch các file mà processor tạo ra. Đây là chi phí lớn hơn `isolating`, nhưng cần thiết vì output phụ thuộc vào tập hợp nhiều source.

### Quy tắc chung

- Tạo file qua `Filer`; không tự ghi trực tiếp vào thư mục output.
- Không phụ thuộc compiler-specific API như `com.sun.source.util.Trees` nếu muốn dùng incremental processing của Gradle.
- Chỉ đọc annotation có retention `CLASS` hoặc `RUNTIME` theo giới hạn incremental processor của Gradle.
- Nếu đọc parameter name, compile phải bật `-parameters`.
- Nếu dùng `Filer.createResource()`, location phải là `CLASS_OUTPUT`, `SOURCE_OUTPUT` hoặc `NATIVE_HEADER_OUTPUT`.
- Nếu processor đọc resource bên ngoài như schema hoặc config, phải khai báo resource đó là input của compile task. Nếu input không được khai báo, thay đổi resource có thể không kích hoạt xử lý lại đúng cách.

Gradle hỗ trợ loại `dynamic` khi processor chỉ biết ở runtime nó là isolating hay aggregating; processor phải công bố loại thực tế qua supported option theo hợp đồng Gradle. Chỉ dùng dynamic nếu processor thực sự cần quyết định này.

Có thể dùng `--info` để xem processor nào khiến Gradle phải full recompilation. Nếu task compile dùng custom `executable` hoặc `javaHome`, một số tối ưu incremental annotation processing sẽ bị vô hiệu hóa; ưu tiên Java toolchain của Gradle khi phù hợp.

## 7. Incremental compilation và build cache không phải một thứ

Hai cơ chế này có mục đích khác nhau:

| Cơ chế | Cách hoạt động | Dấu hiệu thường gặp trong Gradle |
| --- | --- | --- |
| Incremental build | Kiểm tra input/output của task trong build hiện tại; chỉ chạy lại phần cần thiết | `UP-TO-DATE` hoặc task chạy lại |
| Build cache | Lấy output của task có cùng input đã được tạo ở lần build trước hoặc trên runner khác | `FROM-CACHE` |
| Dependency cache | Lưu artifact và metadata dependency đã tải để tránh tải lại | Không phải trạng thái của compile task |

Gradle incremental build dựa vào input/output được khai báo. Nếu task hoặc processor phụ thuộc vào resource, biến môi trường, tool ngoài hoặc file khác mà build không khai báo, Gradle có thể cho rằng output vẫn hợp lệ dù đầu vào thực tế đã thay đổi.

Build cache có thể khôi phục cả output của compile task. Vì vậy, sau `clean`, một compile task vẫn có thể hiện `FROM-CACHE` thay vì thực thi processor lại. Điều đó không sai nếu cache key phản ánh đầy đủ mọi input và processor tạo output xác định. Khi muốn kiểm tra processor có chạy lại từ đầu hay không, dùng clean build và tắt build cache cho lượt kiểm tra đó.

Ví dụ Gradle:

```shell
# Kiểm tra build từ đầu, không lấy compile output từ build cache.
./gradlew clean check --no-build-cache --info

# Chạy lại trên cùng workspace để quan sát incremental/up-to-date.
./gradlew check --info

# Kiểm tra output có thể được khôi phục từ build cache.
./gradlew clean check --build-cache --info
```

Khi đọc log:

- `UP-TO-DATE`: input/output của task không đổi nên task được bỏ qua.
- `FROM-CACHE`: output được khôi phục từ cache.
- Không có nhãn tối ưu hoặc task chạy bình thường: task thực thi và tạo output.

Không coi `clean` là thao tác xóa dependency cache hoặc remote build cache. Nó xóa output của project, còn cache dependency và build cache có vòng đời riêng.

## 8. Incremental compilation trong Maven

Maven Compiler Plugin 3.x có `useIncrementalCompilation`, mặc định `true`. Với javac, khi JAR dependency thay đổi hoặc source được thêm, xóa hay sửa, plugin có thể biên dịch lại toàn bộ source. Đặt `false` chỉ biên dịch source mới hơn class tương ứng; thay đổi API của một class có thể để lại class phụ thuộc chưa được biên dịch lại, dẫn đến lỗi runtime. Vì vậy không nên tắt cơ chế này chỉ để build nhanh hơn.

Maven Compiler Plugin 4.x thay thế property `useIncrementalCompilation` đã deprecated bằng `incrementalCompilation`. Các lựa chọn gồm `options`, `dependencies`, `sources`, `classes`, `rebuild-on-change`, `rebuild-on-add`, `modules` và `none`. Tài liệu plugin mô tả mặc định phụ thuộc việc có processor hay không: khi processor hiện diện, plugin bổ sung `rebuild-on-add` và `rebuild-on-change`, khiến thay đổi được xử lý bằng full rebuild để tránh dùng output cũ.

Ví dụ cấu hình rõ ràng cho plugin 4.x:

```xml
<configuration>
    <incrementalCompilation>options,dependencies,sources,rebuild-on-add,rebuild-on-change</incrementalCompilation>
</configuration>
```

Đây là ví dụ chọn chính sách rebuild bảo thủ khi processor được dùng. `classes` chỉ dựa vào quan hệ timestamp giữa source và class, không phát hiện đầy đủ việc source bị xóa; `none` luôn đưa toàn bộ source cho compiler. Hãy chọn thuật toán theo yêu cầu build và kiểm thử trường hợp thêm, sửa, xóa source. Không sao chép cấu hình incremental của plugin 4.x sang plugin 3.x vì property và thuật toán khác nhau.

## 9. Kiểm tra generated output trong CI

Một build thành công chưa đủ để chứng minh processor tạo đúng output. CI nên xác nhận cả sự tồn tại, nội dung và khả năng sử dụng của mã được sinh.

### Kiểm tra từ clean checkout

Với Maven, `mvn clean verify` xóa thư mục `target` trước khi compile. Mặc định generated source từ annotation processing được đặt trong `target/generated-sources/annotations`, trừ khi plugin được cấu hình thư mục khác. CI có thể xác nhận file mong đợi tồn tại và class sinh ra nằm trong output hoặc JAR.

```shell
mvn -B -ntp clean verify
test -f target/generated-sources/annotations/com/example/OrderMapperImpl.java
jar tf target/app.jar | grep 'com/example/OrderMapperImpl.class'
```

Điều kiện `test -f` và `jar tf` cần điều chỉnh theo tên class, package và artifact thực tế của dự án. Quan trọng hơn, nên có test compile hoặc test runtime thực sự gọi class được sinh ra; như vậy CI kiểm tra được API và hành vi, không chỉ kiểm tra file tồn tại.

Với Gradle, chạy `clean check --no-build-cache` để kiểm tra đường đi từ source đến output mà không lấy compile output cũ từ build cache. Dùng test source tham chiếu trực tiếp type được sinh ra, hoặc thêm task kiểm tra file trong generated source/output directory do build cấu hình.

### Kiểm tra thay đổi và xóa source

Nên có fixture hoặc integration test cho processor để mô phỏng ít nhất các trường hợp:

1. Thêm một class có annotation và xác nhận generated source tương ứng xuất hiện.
2. Sửa annotation hoặc thuộc tính đầu vào và xác nhận generated source được cập nhật.
3. Xóa source có annotation và xác nhận generated output cũ được xóa.
4. Thay đổi resource/schema mà processor đọc và xác nhận compile task chạy lại.
5. Build lại từ clean và xác nhận danh sách output giống với build incremental.

Trường hợp xóa source đặc biệt quan trọng. Processor ghi file trực tiếp bằng `Files.write()` vào thư mục output có thể để lại file cũ sau khi source gốc bị xóa. Dùng `Filer` và khai báo originating element để build tool quản lý vòng đời output.

### So sánh output của hai lần build

Với processor có yêu cầu tái lập, CI có thể tạo manifest gồm đường dẫn tương đối và SHA-256 của từng generated source/resource, sau đó so sánh:

- Clean build A với clean build B trên cùng toolchain.
- Incremental build sau thay đổi với clean build từ cùng source state.
- Build có cache với build không cache.

Nếu danh sách file hoặc hash khác nhau, hãy kiểm tra thứ tự collection, timestamp, đường dẫn tuyệt đối, locale, encoding, resource chưa khai báo và phiên bản dependency đã resolve. Không chỉ so sánh thời gian build hoặc trạng thái `UP-TO-DATE`; cần so sánh artifact hoặc nội dung output.

## 10. Một pipeline CI có thể kiểm chứng

Một quy trình gọn có thể chia thành ba lượt:

```text
Checkout sạch
    |
    v
Resolve dependencies đã pin và verify checksum/signature
    |
    v
Clean build, tắt build cache cho compile
    |
    v
Kiểm tra generated source, class, resource và test sử dụng output
    |
    v
Thay đổi fixture/source để kiểm tra incremental add/change/delete
    |
    v
Clean rebuild từ cùng source state
    |
    v
So sánh manifest/hash của generated output và artifact
    |
    v
Chạy lượt có build cache và xác nhận output khôi phục đúng
```

Các lệnh tham khảo:

```shell
# Maven: build sạch, chạy test và xác minh artifact.
mvn -B -ntp clean verify

# Gradle: compile/process annotation từ đầu, không dùng build cache.
./gradlew clean check --no-build-cache --info

# Gradle: chạy lại để quan sát incremental state.
./gradlew check --info

# Gradle: xác minh build cache khôi phục output.
./gradlew clean check --build-cache --info
```

CI nên lưu log compiler và manifest generated output như artifact chẩn đoán. Khi nâng processor, pull request nên chứa thay đổi version, lockfile/verification metadata nếu có, kết quả clean build và thay đổi generated output. Reviewer có thể xem được mã sinh ra thay đổi do nâng processor trước khi phát hành.

## 11. Checklist trước khi phát hành

- Processor được khai báo rõ trên processor path/configuration, không dựa vào discovery tình cờ.
- Processor, dependency bắc cầu, compiler plugin và build tool được pin phiên bản.
- JDK toolchain và `--release` được cấu hình tách biệt, rõ ràng.
- Gradle lockfile và dependency verification metadata được commit, review khi cập nhật.
- Maven dependency tree/effective POM được kiểm tra; repository có chính sách xác minh artifact.
- Processor sinh output xác định, không phụ thuộc timestamp, thứ tự không ổn định hoặc môi trường máy.
- Processor Gradle khai báo đúng `isolating`/`aggregating` và dùng `Filer`.
- Resource mà processor đọc được khai báo là input của build task.
- Clean build không cache và build cache đều tạo/khôi phục đúng generated output.
- CI kiểm tra file sinh ra, class trong artifact và test thực sự sử dụng class đó.
- Test add/change/delete source để phát hiện generated output cũ còn sót.
- Có thể tái lập manifest/hash của generated output từ cùng source và toolchain.

## 12. Trạng thái công cụ và lưu ý phiên bản

| Công cụ | Cách dùng hiện hành | Lưu ý |
| --- | --- | --- |
| JDK 27 `javac` | Chỉ chạy processor khi được yêu cầu/cấu hình tường minh; dùng `-processor`, `--processor-path` hoặc `--processor-module-path` | Không dựa vào implicit discovery từ classpath |
| Maven Compiler Plugin 3.x | Pin plugin version, dùng `annotationProcessorPaths` và `annotationProcessors` | `useIncrementalCompilation=true` mặc định; `false` không được khuyến nghị |
| Maven Compiler Plugin 4.x | Dùng dependency type `classpath-processor`/`modular-processor`; dùng `incrementalCompilation` | `annotationProcessorPaths` và `useIncrementalCompilation` đã deprecated trong plugin 4.x; kiểm tra trạng thái beta của phiên bản đang dùng |
| Gradle 9.x | Dùng `annotationProcessor`, dependency locking, dependency verification và incremental processor metadata | Processor không opt-in incremental sẽ làm full recompilation |
| Maven reproducible build | Dùng plugin hỗ trợ reproducibility, `project.build.outputTimestamp` và `artifact:compare` | Build so sánh cục bộ chưa thay thế kiểm tra từ môi trường độc lập |

JDK 23 thay đổi mặc định của `javac`; JDK 27 vẫn giữ chính sách đó. Cố định processor và kiểm chứng build sạch giúp dự án biết chính xác mã build nào được chạy, artifact nào được nạp và output nào được tạo. Incremental build và cache có thể giảm thời gian, nhưng chỉ đáng tin khi processor khai báo đúng input, output và quan hệ nguồn gốc của file sinh ra.

## Tài liệu tham khảo

- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — cách cấu hình annotation processing, processor path, `-processor`, processing rounds và môi trường thực thi compiler.
- [JDK 23 Release Notes: Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — thay đổi mặc định từ JDK 23.
- [Apache Maven Compiler Plugin 3.x: `compiler:compile`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — cấu hình processor path và incremental compilation trong nhánh 3.x.
- [Apache Maven Compiler Plugin 4.x: `compiler:compile`](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html) — dependency type cho processor, `incrementalCompilation` và các cấu hình đã deprecated.
- [Maven: Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — `project.build.outputTimestamp`, `artifact:compare` và kiểm tra build độc lập.
- [Gradle: The Java Plugin — Incremental annotation processing](https://docs.gradle.org/current/userguide/java_plugin.html) — isolating, aggregating, metadata incremental processor và các giới hạn của processor.
- [Gradle: Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html) — pin phiên bản dependency trực tiếp và bắc cầu.
- [Gradle: Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html) — checksum, signature và verification metadata.
- [Gradle: Incremental Builds and Build Caching](https://docs.gradle.org/current/userguide/gradle_optimizations.html) — phân biệt `UP-TO-DATE` và `FROM-CACHE`.
- [Gradle: Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — cache dependency, changing modules và offline mode.
