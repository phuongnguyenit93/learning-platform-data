# Phân biệt `-proc:none`, `-proc:only` và `-proc:full`

`javac` có ba chế độ điều khiển annotation processing: `-proc:none`, `-proc:only` và `-proc:full`. Khác biệt chính nằm ở việc compiler có chạy annotation processor hay không, và có biên dịch source Java trong lần gọi đó hay không.

Từ JDK 23, `javac` thay đổi chính sách mặc định vì lý do bảo mật: compiler không còn tự quét classpath để chạy annotation processor khi build không cấu hình rõ việc xử lý annotation. Trên JDK 27, quy tắc này vẫn được áp dụng. Bài viết sử dụng hành vi `javac` JDK 27 và phân biệt riêng cách Maven/Gradle cấu hình processor path.

## 1. Bảng so sánh ba chế độ

| Chế độ | Annotation processing | Biên dịch source Java trong lần gọi | Kết quả thường gặp |
| --- | --- | --- | --- |
| `-proc:none` | Tắt hoàn toàn | Có | Tạo `.class` từ source đầu vào; processor không chạy và không sinh source. |
| `-proc:only` | Chạy | Không | Processor chạy các round và có thể sinh source/resource; source đầu vào và source sinh ra không được `javac` biên dịch trong lần gọi này. |
| `-proc:full` | Chạy | Có, sau các round xử lý | Processor chạy trước; sau đó `javac` biên dịch source đầu vào cùng source Java được sinh ra. |

Trong JDK 27, nếu không chỉ định `-proc`:

- Nếu không có tùy chọn nào cấu hình annotation processing, `javac` chỉ biên dịch và không chạy processor.
- Nếu có tùy chọn cấu hình annotation processing như `-processor`, `--processor-path` hoặc `--processor-module-path`, annotation processing được yêu cầu và compiler tiếp tục biên dịch, tương đương luồng `-proc:full`.
- `-proc:only` là trường hợp đặc biệt: chỉ xử lý annotation, không chạy bước biên dịch source Java sau đó.

Vì vậy, `-proc:full` là chế độ tường minh cho cả hai giai đoạn. Nó không còn là hành vi tự động chỉ vì một processor tình cờ nằm trên classpath.

## 2. Vì sao JDK 23 đổi mặc định?

Trước JDK 23, `javac` có thể tự tìm processor trên classpath và chạy chúng trong quá trình compile, ngay cả khi người dùng không chủ động cấu hình annotation processing. Một thư viện được thêm vào classpath vì mục đích khác có thể chứa processor được đăng ký qua service provider file:

```text
META-INF/services/javax.annotation.processing.Processor
```

Khi compiler phát hiện processor, nó có thể nạp và thực thi mã của processor trong tiến trình build. Điều này làm cho build có thể chạy mã ngoài dự kiến chỉ vì một dependency được thêm vào classpath.

Từ JDK 23, annotation processing chỉ chạy khi được yêu cầu rõ ràng bằng tùy chọn compiler hoặc cấu hình build tương ứng. Nếu không có cấu hình đó, `javac` chỉ biên dịch source. Thay đổi này làm giảm nguy cơ processor không mong muốn chạy trong build và giúp build dễ dự đoán hơn.

JDK 21 và 22 đã phát thông báo khi phát hiện dự án có thể đang dựa vào hành vi xử lý annotation ngầm định. `-proc:full` được bổ sung để thể hiện rõ yêu cầu chạy annotation processing cùng compilation; tùy chọn này cũng được backport vào một số bản cập nhật JDK cũ như 17.0.11, 11.0.23 và Oracle JDK 8u411. Do đó, không nên hiểu `-proc:full` là chỉ tồn tại từ JDK 23.

## 3. `-proc:none`: chỉ biên dịch, không chạy processor

`-proc:none` yêu cầu compiler bỏ qua annotation processing. `javac` vẫn thực hiện phân tích cú pháp, kiểm tra kiểu và biên dịch source Java như bình thường.

```bash
javac -proc:none -d out src/main/java/com/example/App.java
```

Kết quả:

- Các source đầu vào hợp lệ được biên dịch thành `.class` trong `out`.
- Processor không được phát hiện để thực thi và không có processing rounds.
- Source Java được tạo bởi processor không tồn tại trong lần build này; nếu source đầu vào phụ thuộc các kiểu được sinh tự động, compilation có thể thất bại vì không tìm thấy kiểu đó.

Chọn `-proc:none` khi:

- Module không sử dụng annotation processor.
- Muốn xác nhận mã nguồn có thể compile độc lập mà không dựa vào code generation.
- Một công cụ cần compile source nhưng phải tắt processor trong classpath.
- Cần tách bước tạo source khỏi bước compile trong pipeline build.

Ví dụ, nếu dự án dùng annotation để sinh `OrderMapper`, nhưng lần compile được chạy với `-proc:none`, source có tham chiếu `OrderMapper` sẽ không compile được nếu class/source tương ứng chưa được tạo từ bước khác.

## 4. `-proc:only`: chỉ xử lý annotation, không compile source

`-proc:only` yêu cầu `javac` chạy các processor và dừng sau khi hoàn thành các processing rounds. Compiler không thực hiện bước biên dịch source đầu vào và source Java được sinh ra.

```bash
javac \
  -proc:only \
  --processor-path processors/build/processor.jar \
  -processor com.example.processor.MapperProcessor \
  -s build/generated/sources \
  -d build/processor-output \
  src/main/java/com/example/Order.java
```

Trong ví dụ này:

- `--processor-path` chỉ định nơi tìm processor.
- `-processor` giới hạn processor được chạy theo tên lớp đầy đủ.
- `-s` chỉ định thư mục cho source Java do processor sinh.
- `-d` là thư mục output class/resource mà processor có thể dùng qua `Filer`; nó không có nghĩa `javac` sẽ compile các source trong lần gọi này.

Điểm quan trọng: `-proc:only` không có nghĩa “không tạo bất kỳ file nào”. Processor có thể sinh `.java`, resource và thậm chí class file trực tiếp thông qua `Filer`. Điều bị bỏ qua là bước compiler biên dịch source đầu vào và source Java được sinh ra thành class file.

Nếu processor sinh `OrderMapper.java`, file đó được đặt trong thư mục `-s`. Muốn có `OrderMapper.class`, cần chạy thêm một bước compilation:

```bash
javac -proc:none \
  -d build/classes \
  src/main/java/com/example/Order.java \
  build/generated/sources/com/example/OrderMapper.java
```

Trong build thực tế, cần bảo đảm bước compile sau có classpath/module path chứa mọi dependency cần thiết và được chạy sau khi processor đã sinh source hoàn chỉnh.

Chọn `-proc:only` khi muốn tách code generation thành một giai đoạn riêng, kiểm tra output của processor trước khi compile hoặc xây dựng pipeline có nhiều bước compiler độc lập.

## 5. `-proc:full`: xử lý annotation rồi compile

`-proc:full` yêu cầu `javac` thực hiện cả hai giai đoạn:

1. Tìm và chạy annotation processor trên source/class được đưa vào.
2. Lặp các processing round nếu processor sinh source mới.
3. Sau round cuối, compile source ban đầu và tất cả source Java được sinh.

```bash
javac \
  -proc:full \
  --processor-path processors/build/processor.jar \
  -processor com.example.processor.MapperProcessor \
  -s build/generated/sources \
  -d build/classes \
  src/main/java/com/example/Order.java
```

Kết quả:

- `Order.class` được tạo từ source đầu vào.
- `OrderMapper.java` và các source khác do processor sinh được compile thành `.class` trong cùng lần gọi.
- Resource do processor tạo được ghi vào output location theo API `Filer`.

Chọn `-proc:full` khi source đầu vào phụ thuộc vào mã được sinh trong cùng lần compile và muốn compiler quản lý toàn bộ vòng đời xử lý annotation.

## 6. Ví dụ luồng xử lý với một processor sinh source

Giả sử `MapperProcessor` đọc annotation `@GenerateMapper` trên `Order` và sinh `OrderMapper.java`.

```text
Order.java
   |
   |  @GenerateMapper
   v
javac + MapperProcessor
   |
   +-- processing round 1: phát hiện @GenerateMapper
   |       |
   |       +-- sinh OrderMapper.java
   |
   +-- processing round 2: xử lý source mới sinh
   |
   +-- final round: processor hoàn tất
   |
   +-- javac compile (chỉ với -proc:full hoặc chế độ AP+compile)
           |
           +-- Order.class
           +-- OrderMapper.class
```

Với `-proc:only`, luồng dừng trước bước compile cuối. Với `-proc:none`, luồng processing không bắt đầu và `MapperProcessor` không sinh `OrderMapper.java`.

## 7. Bảng tác động đến compile output

| Output | `-proc:none` | `-proc:only` | `-proc:full` |
| --- | --- | --- | --- |
| `.class` từ source Java đầu vào do javac compile | Có | Không | Có |
| `.java` do processor sinh qua `Filer` | Không | Có thể có | Có thể có |
| `.class` từ source Java do processor sinh, được javac compile | Không | Không | Có |
| `.class` được processor tạo trực tiếp qua `Filer` | Không có processor để tạo | Có thể có | Có thể có |
| Resource do processor sinh | Không có processor để tạo | Có thể có | Có thể có |
| Processing rounds | Không | Có | Có |

Không nên suy luận rằng `-proc:only` sẽ để lại một thư mục output rỗng. Hãy xem processor sử dụng `Filer` để tạo loại file nào, và xem bước compile tiếp theo có được cấu hình riêng hay không.

## 8. JDK 27: khi nào annotation processing tự được bật?

JDK 27 mô tả rõ các tùy chọn yêu cầu annotation processing:

- `-processor`: chỉ định trực tiếp tên processor cần chạy; tùy chọn này bỏ qua cơ chế discovery mặc định.
- `--processor-path` hoặc `-processorpath`: chỉ định classpath để tìm processor.
- `--processor-module-path`: chỉ định module path để tìm processor.
- `-proc:only` hoặc `-proc:full`: chủ động bật annotation processing.
- `-proc:none`: tắt annotation processing.

Nếu không chỉ định `-proc` nhưng có ít nhất một tùy chọn khác cấu hình rõ annotation processing, JDK 27 chạy processing và compilation. Nếu không có tùy chọn nào như vậy, compiler chỉ compile source.

Ví dụ hai lệnh dưới đây đều chạy annotation processing và compile:

```bash
# Nêu rõ cả chế độ và processor được phép chạy
javac -proc:full \
  --processor-path processors/mapper-processor.jar \
  -processor com.example.processor.MapperProcessor \
  -d out src/main/java/com/example/Order.java

# Cấu hình processor cũng đủ để yêu cầu AP; không ghi -proc vẫn compile sau AP
javac \
  --processor-path processors/mapper-processor.jar \
  -processor com.example.processor.MapperProcessor \
  -d out src/main/java/com/example/Order.java
```

Ngược lại, lệnh không có processor option:

```bash
javac -d out src/main/java/com/example/Order.java
```

sẽ compile source nhưng không tự quét classpath để chạy processor trên JDK 23 trở lên.

## 9. Giới hạn việc discovery bằng `-processor`

Nếu chỉ cung cấp `--processor-path`, compiler có thể khám phá mọi processor được đăng ký trên path đó thông qua file service provider. Điều này hữu ích khi muốn dùng cơ chế discovery, nhưng không bảo đảm chỉ có processor mà nhóm phát triển dự định chạy được thực thi.

Khi biết rõ processor cần dùng, nên chỉ định cả path và tên lớp:

```bash
javac \
  --processor-path processors/mapper-processor.jar \
  -processor com.example.processor.MapperProcessor \
  -d out \
  src/main/java/com/example/Order.java
```

`-processor` bypass default discovery và chọn các processor được nêu tên. Nếu cần chạy nhiều processor, liệt kê các tên lớp cách nhau bằng dấu phẩy.

Không nên dùng `-proc:full` một mình trên classpath lớn hoặc không đáng tin cậy chỉ để “cho build chạy lại như trước”. Lệnh đó bật xử lý annotation nhưng không giới hạn processor nào được discovery. Hãy khai báo processor path và danh sách processor cụ thể.

## 10. Cảnh báo bảo mật: annotation processor là mã được thực thi trong build

Annotation processor không chỉ là metadata parser thụ động. Nó là mã Java chạy trong tiến trình compiler và có thể thực hiện các hành động mà quyền của tiến trình build cho phép, ví dụ:

- Đọc source, file cấu hình, biến môi trường hoặc file khác mà tài khoản build có quyền truy cập.
- Ghi hoặc sửa file trong workspace và thư mục build.
- Mở kết nối mạng, tải dữ liệu hoặc gọi dịch vụ ngoài nếu môi trường cho phép.
- Tạo process khác hoặc tiêu thụ CPU/bộ nhớ.
- Sinh source, class hoặc resource có nội dung không mong muốn.

JDK 23 thay đổi mặc định để giảm việc processor vô tình được thực thi chỉ vì một dependency xuất hiện trên classpath. Nhưng khi build đã cấu hình processor path hoặc bật `-proc:full`/`-proc:only`, compiler vẫn chạy mã processor theo cấu hình đó.

Thực hành an toàn:

1. Chỉ khai báo processor mà dự án thực sự cần.
2. Pin phiên bản dependency; kiểm tra nguồn phát hành và checksum/signature theo chính sách supply-chain của tổ chức.
3. Đưa processor vào processor path riêng thay vì đặt lẫn trong runtime dependency.
4. Dùng `-processor` hoặc cấu hình `annotationProcessors` để giới hạn lớp được phép chạy.
5. Review processor như review một build plugin hoặc công cụ thực thi mã.
6. Chạy build trong CI với quyền tối thiểu, secret tối thiểu và workspace được kiểm soát.
7. Không coi annotation processing là sandbox. Tùy chọn `-proc:none` là cách chắc chắn để tắt processor trong lần compile đó.

## 11. Phân biệt phiên bản JDK với phiên bản build tool

Hành vi mặc định đến từ `javac` thực tế đang chạy, không chỉ từ giá trị `--release` của source code. Ví dụ, Maven hoặc Gradle có thể dùng JDK 27 để compile source với `--release 17`; compiler vẫn áp dụng chính sách annotation processing của JDK 27.

Vì vậy, khi điều tra processor không chạy, hãy kiểm tra cả:

- JDK/toolchain thực sự thực thi compiler.
- `--release` hoặc source/target version của dự án.
- Processor path và danh sách processor do build tool truyền vào.
- Các tùy chọn `-proc` mà build tool thêm vào compiler arguments.
- Phiên bản Maven Compiler Plugin hoặc Gradle wrapper, không chỉ phiên bản Maven/Gradle cài toàn cục.

## 12. Cấu hình với Maven 3 và Maven Compiler Plugin 3.x

Với Maven 3 và Maven Compiler Plugin 3.x, cấu hình processor qua `<annotationProcessorPaths>` và giới hạn lớp qua `<annotationProcessors>`:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>3.13.0</version>
  <configuration>
    <annotationProcessorPaths>
      <path>
        <groupId>com.example</groupId>
        <artifactId>mapper-processor</artifactId>
        <version>1.4.0</version>
      </path>
    </annotationProcessorPaths>
    <annotationProcessors>
      <annotationProcessor>com.example.processor.MapperProcessor</annotationProcessor>
    </annotationProcessors>
  </configuration>
</plugin>
```

Khi Maven Compiler Plugin truyền processor path và processor class vào `javac` JDK 23+, các tùy chọn đó đã yêu cầu annotation processing; theo quy tắc `javac`, compiler tiếp tục compile source và generated source nếu không có chế độ `proc` khác ghi đè. Nếu cấu hình hiệu lực có `<proc>none</proc>`, processor không chạy; nếu là `<proc>only</proc>`, bước compile bị bỏ qua. Khi build có hành vi khác dự kiến, hãy kiểm tra effective POM và compiler arguments thực tế thay vì suy luận chỉ từ dependency khai báo.

Nếu cần điều khiển chế độ riêng, plugin 3.x có tham số `<proc>` và user property `maven.compiler.proc`:

```xml
<configuration>
  <proc>only</proc>
</configuration>
```

Hoặc đặt property:

```xml
<properties>
  <maven.compiler.proc>full</maven.compiler.proc>
</properties>
```

`<proc>only</proc>` có nghĩa Maven gọi compiler ở chế độ chỉ xử lý annotation; task compile đó không tạo class từ source đầu vào. Chỉ dùng khi pipeline có bước compile tiếp theo. Tránh dùng `<proc>full</proc>` mà không giới hạn processor nếu classpath có thể chứa processor ngoài dự kiến.

## 13. Maven 4 và Maven Compiler Plugin 4.x

Maven 4 cùng Maven Compiler Plugin 4.x hỗ trợ khai báo processor như dependency với type riêng. Cách này thay thế dần cấu hình `<annotationProcessorPaths>` cũ, hiện đã deprecated trong plugin 4.x:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>mapper-processor</artifactId>
    <version>1.4.0</version>
    <type>classpath-processor</type>
  </dependency>
</dependencies>
```

Các type chính:

- `processor`: plugin cố gắng tự xác định processor nằm trên classpath hay module path; việc đoán không được bảo đảm luôn đúng.
- `classpath-processor`: đặt processor trên processor classpath.
- `modular-processor`: đặt processor trên processor module path.

Khi biết processor là classpath-based hay modular, nên dùng type cụ thể. Cách khai báo dependency này giúp Maven quản lý processor như một dependency build riêng và tránh đưa processor vào runtime dependency của ứng dụng.

Maven 3 với Compiler Plugin 3.x và Maven 4 với Compiler Plugin 4.x là hai cấu hình khác nhau. Không sao chép `<annotationProcessorPaths>` của plugin 3.x sang plugin 4.x như một cấu hình mới; plugin 4.x đã đánh dấu tham số đó deprecated và hướng tới processor dependency types.

## 14. Cấu hình với Gradle Java Plugin

Gradle tách processor dependency khỏi compile classpath bằng configuration `annotationProcessor`. Với test source set, dùng `testAnnotationProcessor`:

```kotlin
plugins {
    java
}

dependencies {
    implementation("com.example:mapper-api:1.4.0")
    annotationProcessor("com.example:mapper-processor:1.4.0")

    testAnnotationProcessor("com.example:test-processor:1.0.0")
}
```

Trong Groovy DSL:

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'com.example:mapper-api:1.4.0'
    annotationProcessor 'com.example:mapper-processor:1.4.0'
    testAnnotationProcessor 'com.example:test-processor:1.0.0'
}
```

Gradle đưa dependency trong `annotationProcessor` vào processor path của source set. Đây là cấu hình tường minh để JDK 23+ chạy processor. Không cần thêm `-proc:full` chỉ để kích hoạt AP trong trường hợp này.

Nếu muốn tắt annotation processing cho một `JavaCompile` task cụ thể:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.add("-proc:none")
}
```

Nếu đặt `-proc:only`, task `compileJava` sẽ không tạo class từ source; chỉ dùng khi bạn chủ động tách một task xử lý annotation khỏi task compile sau đó. Cấu hình processor trong `annotationProcessor` không nên bị nhầm với `implementation`: processor là công cụ build, còn thư viện API mà source import thường nằm ở compile/runtime dependency phù hợp.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| `-proc:none` nghĩa là không compile. | Sai. Nó compile bình thường nhưng không chạy processor. |
| `-proc:only` vẫn compile source được sinh. | Sai. Nó chạy processing rounds nhưng bỏ bước compile source cuối cùng. |
| `-proc:full` chỉ chạy processor. | Sai. Nó chạy processor rồi compile source đầu vào và source được sinh. |
| Không ghi `-proc` luôn tương đương `-proc:full`. | Sai trên JDK 23+. Không có cấu hình AP thì mặc định chỉ compile. |
| Chỉ thêm processor JAR vào classpath là đủ trên JDK 27. | Sai nếu không có tùy chọn/cấu hình yêu cầu AP. |
| Thêm `--processor-path` chỉ giới hạn processor, không bật AP. | Sai. Nó yêu cầu AP; compiler có thể discovery processor trên path đó. Dùng `-processor` để giới hạn lớp được chạy. |
| `--release 17` làm javac dùng chính sách JDK 17. | Sai. Chính sách AP phụ thuộc JDK thực thi compiler; `--release` chọn ngôn ngữ/API/bytecode mục tiêu. |
| `-proc:full` là option chỉ có trên JDK 23+. | Không hoàn toàn. Nó được backport vào một số update release như 17.0.11, 11.0.23 và Oracle 8u411. |
| Processor chỉ đọc annotation, không chạy mã tùy ý. | Sai. Processor là mã Java được thực thi trong tiến trình build. |

## 16. Quy trình chọn chế độ

1. **Không cần processor:** chọn `-proc:none` để thể hiện rõ ý định và tránh chạy processor ngoài dự kiến.
2. **Chỉ muốn sinh source/resource:** chọn `-proc:only`, cấu hình `-s` và chuẩn bị bước compile riêng.
3. **Muốn xử lý và compile trong một lần:** dùng `-proc:full`, hoặc cấu hình rõ `-processor`/processor path trên JDK 23+ để AP được bật cùng compilation.
4. **Dự án dùng Maven/Gradle:** khai báo processor bằng cơ chế riêng của build tool thay vì phụ thuộc vào việc quét classpath ngầm định.
5. **Kiểm tra bảo mật:** chỉ cho phép processor đã được review, pin phiên bản và giới hạn quyền build.

## Tài liệu tham khảo

- [Oracle Java SE 27 – The `javac` Command, `-proc` option](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): định nghĩa chính xác `none`, `only`, `full`, processor path và hành vi mặc định.
- [Oracle Java SE 27 – Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html#annotation-processing): discovery qua service provider, các processing round và thời điểm compile generated source.
- [Oracle JDK 23 Release Notes – Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): thay đổi mặc định vì lý do bảo mật.
- [Inside Java – JDK 23: Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/): giải thích `-proc:full`, mặc định mới và các bản JDK cũ đã nhận backport.
- [Apache Maven Compiler Plugin 3.13.0 – `compiler:compile`](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/compile-mojo.html): cấu hình Maven 3/Compiler Plugin 3.x bằng `annotationProcessorPaths`, `annotationProcessors` và `proc`.
- [Apache Maven Compiler Plugin 4.x – Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): cách khai báo processor dependency trong Maven 4 và cảnh báo về discovery.
- [Apache Maven Compiler Plugin 4.x – `compiler:compile`](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/compile-mojo.html): trạng thái deprecated của `annotationProcessorPaths` và các processor dependency types.
- [Gradle Java Plugin – Annotation processor configurations](https://docs.gradle.org/current/userguide/java_plugin.html): `annotationProcessor`, `testAnnotationProcessor` và processor path của source set.
