# Thay đổi từ Java 23: xử lý annotation cần cấu hình hoặc yêu cầu tường minh

Annotation processing cho phép chương trình chạy trong lúc biên dịch để đọc annotation, kiểm tra mô hình mã nguồn và tạo thêm source file hoặc resource. Các thư viện như Lombok, MapStruct, Dagger, AutoValue và Hibernate Processor sử dụng cơ chế này để sinh mã hoặc metadata.

Trước Java 23, `javac` mặc định tìm annotation processor trên classpath và chạy các processor được phát hiện. Điều này có nghĩa một dependency được thêm vào classpath vì mục đích khác cũng có thể mang theo processor được đăng ký qua Service Provider Interface (SPI). Từ JDK 23, hành vi mặc định thay đổi: annotation processing chỉ chạy khi có cấu hình tường minh hoặc có yêu cầu tường minh từ dòng lệnh.

Thay đổi này giảm việc thực thi mã build ẩn trong quá trình biên dịch. Với JDK hiện đại, dự án cần khai báo processor nào được phép chạy và processor được nạp từ đâu. Bài viết tập trung vào hành vi `javac` từ JDK 23, cách cấu hình bằng javac, Maven và Gradle, cùng ranh giới tin cậy khi sử dụng processor.

## 1. Annotation processing hoạt động ở giai đoạn nào?

Annotation processing diễn ra trong quá trình biên dịch. Một processor triển khai `javax.annotation.processing.Processor`, thường kế thừa `AbstractProcessor`, để nhận các phần tử của mô hình ngôn ngữ Java qua `javax.lang.model`.

Ví dụ, processor có thể đọc annotation `@GenerateBuilder` trên một class rồi sinh ra một class builder tương ứng. Compiler có thể thực hiện nhiều vòng xử lý:

1. Đọc source file và xác định các annotation xuất hiện.
2. Hỏi các processor đã phát hiện xem chúng hỗ trợ loại annotation nào.
3. Gọi processor phù hợp với các annotation đó.
4. Processor có thể tạo source file hoặc resource qua `Filer`.
5. Compiler đọc các source file mới và chạy vòng xử lý tiếp theo.
6. Khi không còn source file mới, compiler kết thúc annotation processing và tiếp tục biên dịch source ban đầu cùng source được sinh ra, trừ khi dùng `-proc:only`.

Processor chạy trong môi trường runtime của compiler, còn các class và source mà nó phân tích thuộc môi trường biên dịch. Đây là điểm quan trọng khi cấu hình: thư viện annotation mà source code cần nhìn thấy trên compile classpath không nhất thiết phải là nơi chứa processor được phép thực thi.

## 2. Thay đổi mặc định từ JDK 23

### Trước JDK 23

Trong các JDK trước 23, `javac` mặc định tìm processor trên classpath. Nếu một JAR có file service provider:

```text
META-INF/services/javax.annotation.processing.Processor
```

và file này khai báo tên một processor, compiler có thể tự phát hiện và chạy processor đó khi biên dịch. Vì vậy, một dependency được thêm vào chỉ để dùng annotation hoặc API thông thường cũng có thể kéo theo mã chạy ở build time.

### Từ JDK 23 trở đi

JDK 23 thay đổi mặc định theo JDK-8321314: nếu không có tùy chọn nào yêu cầu hoặc cấu hình annotation processing, `javac` chỉ biên dịch source và không chạy processor.

Các cách yêu cầu annotation processing một cách tường minh gồm:

- `-processor`: chỉ định tên processor cần chạy.
- `--processor-path`: chỉ định classpath dùng để tìm processor.
- `--processor-module-path`: chỉ định module path dùng để tìm processor.
- `-proc:only`: chỉ chạy annotation processing, không biên dịch source sau đó.
- `-proc:full`: chạy annotation processing rồi biên dịch source.

Nếu không có các tùy chọn yêu cầu xử lý trên, JDK 23+ mặc định không chạy processor. Việc source code có annotation hoặc dependency có file service provider không tự kích hoạt annotation processing.

| Tình huống | JDK 22 trở xuống | JDK 23 trở lên |
| --- | --- | --- |
| Processor được đăng ký trong JAR trên classpath, không có tùy chọn xử lý | Có thể tự được phát hiện và chạy | Không chạy mặc định |
| Chỉ có annotation trong source | Không tự tạo processor; processor cần được phát hiện | Không chạy processor nếu chưa yêu cầu tường minh |
| Có `--processor-path` | Kích hoạt tìm processor trên path | Kích hoạt tìm processor trên path |
| Có `-processor com.example.MyProcessor` | Chạy processor được chỉ định | Chạy processor được chỉ định |
| Có `-proc:none` | Tắt annotation processing | Tắt annotation processing |

Điểm cần nhớ là thay đổi áp dụng theo JDK thực sự chạy compiler. Ví dụ, nếu dùng JDK 27 để biên dịch với `--release 17`, mặc định annotation processing vẫn theo hành vi của `javac` JDK 27. Giá trị `--release` điều khiển source/API và định dạng đầu ra; nó không đưa compiler trở lại chính sách processor của JDK 17.

## 3. Các tùy chọn javac cần phân biệt

### `-processor`: chỉ định chính xác processor

```shell
javac \
  --processor-path tools/my-processor.jar \
  -processor com.example.GenerateProcessor \
  --class-path libs/my-annotations.jar \
  -d build/classes \
  src/main/java/com/example/App.java
```

`-processor` nhận một hoặc nhiều tên lớp processor, phân cách bằng dấu phẩy. Khi dùng tùy chọn này, `javac` bỏ qua bước discovery mặc định và chạy các processor đã liệt kê. Đây là cách cấu hình rõ ràng nhất khi dự án biết chính xác processor nào cần thiết.

`--processor-path` chứa JAR processor và các dependency runtime của processor. `--class-path` chứa thư viện mà source code cần để biên dịch, chẳng hạn kiểu annotation được sử dụng trong `App.java`. Hai đường dẫn phục vụ hai mục đích khác nhau.

### `--processor-path`: giới hạn nơi discovery

```shell
javac \
  --processor-path tools/approved-processors \
  --class-path libs/application-annotations.jar \
  -d build/classes \
  src/main/java/com/example/App.java
```

Khi có `--processor-path` nhưng không có `-processor`, `javac` vẫn thực hiện service discovery trên processor path. Các processor được khai báo trong file `META-INF/services/javax.annotation.processing.Processor` của những JAR trên đường dẫn có thể được chạy nếu chúng hỗ trợ annotation xuất hiện trong source.

Do đó, processor path giúp giới hạn phạm vi tìm kiếm, nhưng bản thân nó không phải danh sách allowlist theo tên lớp. Nếu đường dẫn chứa nhiều JAR có đăng ký processor, tất cả processor phù hợp đều có thể được gọi. Khi cần giới hạn chính xác hơn, kết hợp processor path hẹp với `-processor`.

### `--processor-module-path`: processor đóng gói thành module

Nếu processor và các dependency của nó được đóng gói dưới dạng module, dùng `--processor-module-path` thay cho classpath processor:

```shell
javac \
  --processor-module-path tools/processor-modules \
  -processor com.example.GenerateProcessor \
  --class-path libs/application-annotations.jar \
  -d build/classes \
  src/main/java/com/example/App.java
```

Module của processor có thể khai báo service bằng `provides`:

```java
module com.example.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
            with com.example.GenerateProcessor;
}
```

Nếu không chỉ định `-processor`, compiler có thể tìm provider thông qua cơ chế service của module trên processor module path.

### `-proc:only`, `-proc:full` và `-proc:none`

| Tùy chọn | Hành vi |
| --- | --- |
| `-proc:none` | Không chạy annotation processor; chỉ biên dịch source |
| `-proc:only` | Chạy annotation processing nhưng không thực hiện bước biên dịch source cuối cùng |
| `-proc:full` | Chạy annotation processing rồi biên dịch source |

`-proc:full` hữu ích trong giai đoạn chuyển đổi khi cần khôi phục hành vi cũ của dự án, nhưng không nên dùng như cấu hình bảo mật lâu dài nếu chưa giới hạn processor. Khi chỉ bật `-proc:full` mà không liệt kê processor, compiler có thể discovery và chạy các processor tìm thấy trên classpath.

Nếu mục tiêu là build bình thường và không cần processor, có thể dùng `-proc:none` để thể hiện ý định rõ ràng. Từ JDK 23 trở đi, đây cũng là hành vi mặc định khi không có tùy chọn annotation processing nào khác.

## 4. Service discovery không đồng nghĩa với allowlist

Một processor thường được đóng gói cùng file service provider:

```text
META-INF/
└── services/
    └── javax.annotation.processing.Processor
```

Nội dung file có thể là:

```text
com.example.GenerateProcessor
com.example.ValidateModelProcessor
```

Khi compiler được yêu cầu discovery trên đường dẫn chứa JAR này, các processor được liệt kê có thể được phát hiện. Nếu một dependency khác cũng đóng gói file service tương tự, processor của dependency đó cũng có thể được gọi.

Vì vậy cần phân biệt:

- **Processor path** trả lời câu hỏi: compiler được phép tìm mã processor ở đâu?
- **Service provider file** trả lời câu hỏi: JAR đăng ký những processor nào để discovery?
- **`-processor`** trả lời câu hỏi: những lớp processor cụ thể nào được phép chạy trong lần biên dịch này?

Khi cần hành vi dễ kiểm toán, nên khai báo processor path riêng, chỉ chứa artifact cần thiết và liệt kê tên processor bằng `-processor` hoặc cấu hình tương đương trong build tool. Tránh để processor nằm lẫn trong compile classpath của ứng dụng.

## 5. Vì sao processor là một ranh giới tin cậy?

Annotation processor không chỉ là metadata. Nó là mã Java được thực thi trong lúc build, bên trong tiến trình compiler. Việc compiler gọi một processor không giới hạn processor ở thao tác đọc annotation hoặc ghi source file qua `Filer`.

Trong phạm vi quyền của tiến trình build, processor có thể thực hiện các thao tác mà mã Java thông thường có thể thực hiện, ví dụ:

- Đọc source file, class file và tài nguyên mà tiến trình có quyền truy cập.
- Đọc biến môi trường hoặc file cấu hình có thể chứa thông tin nhạy cảm.
- Ghi file vào các vị trí mà tài khoản build được phép ghi.
- Mở kết nối mạng nếu môi trường build cho phép.
- Tải hoặc khởi tạo các lớp khác từ dependency của processor.
- Tạo source file, class file hoặc resource ảnh hưởng đến artifact cuối cùng.

`-processor`, `--processor-path` và `-proc:full` không tạo sandbox. Cấu hình tường minh giúp dự án biết mã nào được phép chạy, nhưng không làm cho processor đó tự động an toàn.

### Các nguyên tắc bảo vệ build

1. **Chỉ khai báo processor cần thiết.** Không đưa toàn bộ dependency ứng dụng vào processor path.
2. **Pin phiên bản.** Dùng phiên bản cụ thể; tránh dynamic version hoặc lấy processor từ repository không được kiểm soát.
3. **Kiểm tra dependency bắc cầu.** Một processor có thể kéo theo nhiều thư viện runtime khác.
4. **Xác minh nguồn và artifact.** Dùng repository đáng tin cậy, dependency verification hoặc checksum/signature theo chính sách của tổ chức.
5. **Giới hạn quyền của build agent.** Không cấp credential triển khai hoặc secret sản xuất cho tiến trình biên dịch nếu không cần.
6. **Tách compile classpath và processor path.** Chỉ processor được khai báo mới được nạp trong giai đoạn xử lý annotation.
7. **Kiểm tra mã sinh ra.** Source file được tạo có thể ảnh hưởng đến logic, quyền truy cập và hành vi runtime của ứng dụng.

JDK 23 thay đổi mặc định để giảm việc chạy processor ngoài ý muốn. Nó không thay thế quy trình kiểm tra dependency, cô lập build và quản lý chuỗi cung ứng phần mềm.

## 6. Cấu hình bằng Maven

### Maven 3 và Maven Compiler Plugin 3.x

Với Maven 3 và nhánh Maven Compiler Plugin 3.x, có thể khai báo đường dẫn processor bằng `annotationProcessorPaths`, đồng thời liệt kê lớp processor cụ thể bằng `annotationProcessors`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>${maven.compiler.plugin.version}</version>
    <configuration>
        <annotationProcessors>
            <annotationProcessor>com.example.GenerateProcessor</annotationProcessor>
        </annotationProcessors>
        <annotationProcessorPaths>
            <path>
                <groupId>com.example</groupId>
                <artifactId>generate-processor</artifactId>
                <version>${generate-processor.version}</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
```

Trong ví dụ, Maven đưa artifact `generate-processor` cùng dependency runtime của nó lên processor path. `annotationProcessors` giới hạn lớp processor được gọi. Các annotation mà source code tham chiếu vẫn phải có mặt trên compile classpath qua dependency thích hợp.

Nếu artifact chứa cả annotation API và processor, có thể cần khai báo artifact đó ở scope phù hợp cho compile time và đồng thời đưa nó vào processor path. Không nên mặc định rằng khai báo dependency thông thường là đủ để chạy processor trên JDK 23+.

### Maven 4 và Maven Compiler Plugin 4.x

Với Maven 4 và Maven Compiler Plugin 4.x, cách khai báo `annotationProcessorPaths` của nhánh 3.x đã bị deprecated trong tài liệu plugin 4.x và dự kiến bị loại bỏ ở phiên bản tương lai. Cách mới là khai báo processor như dependency với type riêng:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>generate-processor</artifactId>
    <version>${generate-processor.version}</version>
    <type>classpath-processor</type>
</dependency>
```

Nếu processor được đóng gói thành module, dùng `modular-processor`. Maven Compiler Plugin 4.x cũng hỗ trợ type tổng quát `processor`, nhưng plugin phải đoán nên đặt dependency ở classpath hay module path; tài liệu lưu ý việc đoán này không được bảo đảm chính xác. Khi đã biết loại processor, nên chỉ định rõ `classpath-processor` hoặc `modular-processor`.

Nếu cần giới hạn chính xác lớp processor, dùng cấu hình `annotationProcessors` của compiler plugin cùng dependency processor phù hợp. Không dùng `<proc>full</proc>` như cách thay thế cho danh sách processor nếu mục tiêu là tránh chạy các provider ẩn.

## 7. Cấu hình bằng Gradle

Gradle cung cấp configuration riêng tên `annotationProcessor` cho processor dùng trong source set `main`. Đối với processor dùng trong source set kiểm thử, có configuration `testAnnotationProcessor`.

Ví dụ Kotlin DSL:

```kotlin
dependencies {
    // Annotation mà source code tham chiếu khi biên dịch.
    compileOnly("org.projectlombok:lombok:1.18.34")

    // Processor được nạp trong compileJava.
    annotationProcessor("org.projectlombok:lombok:1.18.34")

    // Processor chỉ cần cho source test, nếu có.
    testAnnotationProcessor("com.example:test-processor:1.2.3")
}
```

Ví dụ Groovy DSL:

```groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.34'
    annotationProcessor 'org.projectlombok:lombok:1.18.34'
    testAnnotationProcessor 'com.example:test-processor:1.2.3'
}
```

Nhiều thư viện đóng gói annotation và processor trong cùng một artifact. Khi đó, khai báo ở cả `compileOnly` và `annotationProcessor` có hai mục đích riêng: source code cần annotation API trên compile classpath, còn compiler cần processor trên annotation processor path.

Nếu artifact chỉ chứa processor và source code không tham chiếu annotation từ artifact đó, chỉ cần khai báo `annotationProcessor`. Với test source set, dùng `testAnnotationProcessor`; không giả định processor của `main` tự động được dùng cho test theo cùng configuration.

Gradle tách annotation processor path khỏi compile classpath. Đưa processor vào `implementation` hoặc `compileOnly` không phải cách cấu hình processor phù hợp; hãy khai báo trong configuration chuyên dụng để build dễ dự đoán và tránh chạy processor ngoài ý muốn.

## 8. Chọn cấu hình theo nhu cầu

| Nhu cầu | javac | Maven | Gradle |
| --- | --- | --- | --- |
| Chỉ chạy processor đã biết | `-processor` cùng `--processor-path` | `annotationProcessors` cùng `annotationProcessorPaths` (Plugin 3.x) | Khai báo dependency trong `annotationProcessor`; kiểm soát artifact trên configuration |
| Processor dạng module | `--processor-module-path` | Dependency type `modular-processor` (Plugin 4.x) | Dùng processor module tương thích với cấu hình module của build |
| Chỉ xử lý annotation, không compile source | `-proc:only` | `<proc>only</proc>` khi thực sự cần | Cấu hình compiler task phù hợp; thông thường không cần tự chuyển sang chế độ này |
| Tắt annotation processing | `-proc:none` | `<proc>none</proc>` | Không khai báo processor configuration cho task đó và cấu hình task nếu cần tắt rõ ràng |
| Khôi phục discovery rộng để chuyển đổi tạm thời | `-proc:full` | `<proc>full</proc>` | Không nên đưa processor vào compile classpath để dựa vào discovery ngầm |

Ưu tiên cấu hình allowlist hoặc processor path riêng chỉ chứa processor cần dùng. `-proc:full` là lựa chọn tương thích rộng, không phải lựa chọn tốt nhất cho ranh giới tin cậy.

## 9. Chẩn đoán khi processor không chạy

Khi nâng JDK lên 23 hoặc mới hơn, một build có thể đột nhiên không sinh source file dù annotation vẫn tồn tại. Hãy kiểm tra theo thứ tự:

1. **Xác định JDK chạy compiler.** Xem JDK của Maven Compiler Plugin hoặc Gradle Java toolchain, không chỉ xem `sourceCompatibility` hay `--release`.
2. **Kiểm tra processor đã được khai báo chưa.** Tìm `-processor`, `--processor-path`, `--processor-module-path` hoặc cấu hình tương đương trong build tool.
3. **Kiểm tra processor path.** JAR processor và dependency runtime của nó phải có mặt trên đúng path.
4. **Kiểm tra service registration.** Nếu dựa vào discovery, xác minh JAR có `META-INF/services/javax.annotation.processing.Processor` hoặc module có `provides` tương ứng.
5. **Kiểm tra annotation được hỗ trợ.** Processor có thể được nạp nhưng không nhận annotation đang xuất hiện trong source.
6. **Kiểm tra source set.** Processor cho source test phải được khai báo trong cấu hình xử lý test tương ứng.
7. **Kiểm tra output và các vòng xử lý.** Xác định processor có tạo source/resource hay bị lỗi trong một round.

`javac` có các tùy chọn chẩn đoán hữu ích:

```shell
javac \
  --processor-path tools/my-processor.jar \
  -processor com.example.GenerateProcessor \
  -XprintProcessorInfo \
  -XprintRounds \
  -d build/classes \
  src/main/java/com/example/App.java
```

`-XprintProcessorInfo` hiển thị thông tin processor được gọi và annotation mà nó được yêu cầu xử lý. `-XprintRounds` hiển thị các vòng annotation processing. Hai tùy chọn này hữu ích để phân biệt processor không được discovery với processor đã chạy nhưng không nhận annotation phù hợp.

Không nên bật `-proc:full` ngay khi thấy code generation ngừng hoạt động mà chưa xác định processor nào cần chạy. Làm như vậy có thể khiến toàn bộ processor được phát hiện trên classpath chạy trở lại, bao gồm processor mà dự án không chủ định sử dụng.

## 10. Checklist khi nâng cấp lên JDK 23+

- Kiểm tra JDK thực sự chạy `javac` trong CI và máy phát triển.
- Liệt kê các annotation processor dự án đang dùng, gồm processor cho main và test.
- Tách thư viện annotation khỏi artifact processor khi có thể.
- Đưa processor vào processor path hoặc module path riêng.
- Liệt kê tên processor cụ thể khi cần kiểm soát chính xác việc thực thi.
- Không dựa vào processor được phát hiện ngẫu nhiên từ compile classpath.
- Chỉ dùng `-proc:full` như biện pháp chuyển đổi có chủ đích; tránh discovery rộng trong cấu hình lâu dài.
- Pin phiên bản processor và kiểm tra dependency bắc cầu.
- Kiểm tra source file/resource được sinh ra trong build sạch.
- Xác nhận build local và CI dùng cùng cấu hình processor.

## 11. Trạng thái theo phiên bản Java

| Phiên bản | Hành vi mặc định của `javac` |
| --- | --- |
| JDK 22 trở xuống | Tự discovery processor trên classpath và chạy khi phát hiện được provider, nếu không có tùy chọn tắt |
| JDK 21 và 22 | Có thể phát thông báo khi phát hiện dự án đang dựa vào implicit annotation processing để chuẩn bị chuyển đổi |
| JDK 23 trở lên | Không chạy processor nếu không có cấu hình hoặc yêu cầu annotation processing tường minh |
| JDK 27 | Tiếp tục chính sách của JDK 23; dùng `-processor`, processor path/module path hoặc `-proc:only`/`-proc:full` khi cần |

Thay đổi này là thay đổi hành vi của công cụ `javac`, không phải thay đổi cú pháp annotation hoặc API `javax.annotation.processing`. Các processor hiện có vẫn có thể dùng trên JDK mới nếu phiên bản processor tương thích với JDK/compiler API và được cấu hình đúng.

Nếu build nhắm đến Java 17 nhưng dùng JDK 27 để biên dịch, vẫn phải khai báo processor theo chính sách JDK 27. Ngược lại, nếu compiler thực tế vẫn là JDK 17, hành vi phụ thuộc phiên bản compiler đó. Luôn xác định đúng JDK của toolchain khi chẩn đoán.

## Tài liệu tham khảo

- [JDK 23 Release Notes: Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — mô tả thay đổi JDK-8321314 và tác động khi nâng cấp.
- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — mô tả `-proc`, `-processor`, `--processor-path`, `--processor-module-path`, service discovery và môi trường thực thi processor.
- [Quality Outreach Heads-up: JDK 23 Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/) — giải thích lý do thay đổi, các tùy chọn kích hoạt và lộ trình chuyển đổi.
- [Apache Maven Compiler Plugin: Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — cấu hình Maven 3 với plugin 3.x và Maven 4 với plugin 4.x; phân biệt `processor`, `classpath-processor` và `modular-processor`.
- [Gradle Java Plugin: Dependency configurations](https://docs.gradle.org/current/userguide/java_plugin.html) — cấu hình `annotationProcessor`, `testAnnotationProcessor` và processor path riêng.
- [Gradle Java Library Plugin: Declaring an annotation processor](https://docs.gradle.org/current/userguide/java_library_plugin.html) — cách tách dependency annotation trên compile classpath và processor trên annotation processor path.
