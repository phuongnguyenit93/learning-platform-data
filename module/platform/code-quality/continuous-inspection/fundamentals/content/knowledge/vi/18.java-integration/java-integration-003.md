# Phân biệt công cụ đọc mã nguồn, công cụ đọc bytecode và công cụ cần classpath

Trong dự án Java, các công cụ kiểm tra chất lượng không phải lúc nào cũng phân tích cùng một dạng đầu vào. Có công cụ đọc trực tiếp file `.java` để kiểm tra cú pháp, cấu trúc và quy ước. Có công cụ phân tích file `.class` sau khi biên dịch để tìm luồng điều khiển, cách sử dụng API hoặc mẫu lỗi ở mức bytecode. Một số công cụ cần thêm classpath để phân giải kiểu, method, annotation và dependency bên ngoài. Nếu pipeline chỉ truyền source code mà thiếu bytecode hoặc classpath mà analyzer yêu cầu, kết quả có thể thiếu chính xác, bỏ qua rule hoặc dừng với lỗi cấu hình.

Để tích hợp continuous inspection đúng cách, cần hiểu công cụ đọc dữ liệu nào, cần môi trường biên dịch nào và kết quả phụ thuộc vào những artifact nào. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn phân biệt source analysis, bytecode analysis và phân tích cần classpath; lựa chọn công cụ theo mục tiêu; đồng thời cấu hình input cho IDE, build, commit, pull request (PR) và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt source code, AST, bytecode, class file, classpath và module-path.
- Giải thích cách hoạt động và giới hạn của công cụ đọc mã nguồn.
- Giải thích cách hoạt động và giới hạn của công cụ đọc bytecode.
- Nhận biết công cụ cần classpath để phân giải kiểu và dependency.
- Phân biệt classpath là dữ liệu đầu vào hỗ trợ phân tích với một loại biểu diễn mã.
- Chọn loại analyzer phù hợp với mục tiêu kiểm tra và giai đoạn pipeline.
- Cấu hình source roots, generated sources, compiled outputs, dependency jars và JDK tương thích.
- Điều tra lỗi thiếu classpath, bytecode cũ, sai Java version và kết quả phân tích không đầy đủ.

## 2. Ba khái niệm cần tách biệt

Ba khái niệm thường được nhắc cùng nhau nhưng mô tả các khía cạnh khác nhau:

1. **Mã nguồn hay bytecode** là dạng dữ liệu mà công cụ đọc và phân tích.
2. **Classpath/module-path** là môi trường giúp compiler hoặc analyzer tìm class, thư viện và module cần thiết để hiểu các tham chiếu.
3. **Phân tích cú pháp hay ngữ nghĩa** mô tả mức hiểu biết của analyzer về chương trình.

Một công cụ có thể đọc source nhưng vẫn cần classpath để phân giải kiểu. Một công cụ đọc bytecode có thể cần classpath bổ sung để hiểu đầy đủ các class được tham chiếu. Vì vậy, không nên coi “source tool”, “bytecode tool” và “classpath tool” là ba nhóm loại trừ lẫn nhau.

### Source code

Source code là các file `.java` mà developer viết. Analyzer có thể tokenize, parse thành abstract syntax tree (AST), kiểm tra cấu trúc, biểu thức, annotation và một số quy tắc ngữ nghĩa.

### Bytecode

Bytecode là các lệnh trong file `.class` được compiler tạo ra từ source code. JVM thực thi bytecode. Analyzer đọc bytecode có thể kiểm tra các instruction, control flow, data flow và cách chương trình sử dụng API sau biên dịch.

### Classpath và module-path

Classpath là danh sách thư mục chứa class đã biên dịch và các file JAR mà Java compiler/runtime hoặc analyzer dùng để tìm kiểu và dependency. Với Java Platform Module System (JPMS), module-path xác định các module và ranh giới module tương ứng. Hai cơ chế có liên quan nhưng không thể thay thế nhau trong mọi dự án.

## 3. Source analysis – công cụ đọc mã nguồn

Source analyzer đọc file `.java` trực tiếp. Thông thường, công cụ parse source thành AST hoặc một biểu diễn cú pháp khác, sau đó chạy rule trên cấu trúc đó.

### Công cụ thường kiểm tra điều gì?

- Quy ước đặt tên, format, import và cấu trúc file.
- Cấu trúc điều kiện, vòng lặp, biểu thức và cách khai báo.
- Mẫu code smell có thể nhận diện từ AST.
- Một số lỗi tiềm ẩn dựa trên cấu trúc hoặc phân tích luồng đơn giản.
- Quy tắc annotation, modifier, visibility và convention của framework.
- Quy tắc kiến trúc nếu có thêm cấu hình package/module và mô hình phụ thuộc.

### Ví dụ công cụ

| Công cụ | Đặc điểm tích hợp điển hình | Lưu ý |
|---|---|---|
| **Checkstyle** | Phân tích cấu trúc source để kiểm tra coding conventions và style. | Thông thường không cần compile classpath cho các rule style cơ bản. Cần cấu hình ngôn ngữ và phiên bản cú pháp phù hợp. |
| **PMD** | Parse source thành AST và kiểm tra các rule về lỗi tiềm ẩn, code smell, design và style. | Một số khả năng phân giải kiểu của PMD cần auxiliary classpath; không nên mặc định mọi rule chỉ cần source. |
| **Error Prone** | Chạy trong quá trình biên dịch Java và phân tích AST cùng thông tin kiểu do compiler cung cấp. | Cần môi trường javac/build và dependency resolution phù hợp; đây không phải source-only linter độc lập. |
| **SonarJava** | Phân tích source và dùng thông tin bytecode/classpath cho nhiều kiểm tra ngữ nghĩa. | Cấu hình compiled binaries và dependencies khi analyzer yêu cầu; source parsing đơn thuần có thể chưa đủ. |

Khả năng và yêu cầu cụ thể phụ thuộc phiên bản công cụ, rule và cách tích hợp. Bảng trên mô tả cách dùng phổ biến, không phải cam kết rằng mọi rule đều có cùng input.

### Ưu điểm

- Dễ liên kết finding với dòng và cấu trúc source mà developer đang sửa.
- Có thể chạy sớm trước khi build hoàn chỉnh, nếu rule không cần semantic resolution.
- Phù hợp với style, naming, AST pattern và một số quy tắc code review tự động.
- Dễ tích hợp vào IDE hoặc pre-commit để phản hồi nhanh.

### Giới hạn

- Một AST chưa phân giải đầy đủ kiểu có thể không biết method overload nào được gọi hoặc kiểu nào được kế thừa.
- Rule phụ thuộc framework, inheritance, annotation processing hoặc API ngoài có thể cần thêm metadata.
- Source chưa biên dịch được có thể làm một số phân tích semantic không chạy.
- Code được sinh tự động, source mapping hoặc cú pháp Java mới có thể cần cấu hình riêng.

Source analysis phù hợp khi mục tiêu là kiểm tra cấu trúc và quy ước mã. Khi rule cần biết kiểu thực tế hoặc hành vi sau compile, cần xem công cụ có yêu cầu classpath hoặc bytecode không.

## 4. Bytecode analysis – công cụ đọc bytecode

Bytecode analyzer đọc file `.class` hoặc artifact JVM đã biên dịch. Nó làm việc với các lệnh và cấu trúc mà compiler tạo ra, có thể phân tích luồng điều khiển và luồng dữ liệu ở mức bytecode.

### Công cụ thường kiểm tra điều gì?

- Các instruction và thứ tự thực thi.
- Luồng dữ liệu, giá trị có thể null và cách dùng object.
- Đường đi qua điều kiện, exception handler và method call.
- Mẫu lỗi khó nhận diện chỉ từ cú pháp source.
- Cách dùng API ở mức bytecode và một số vấn đề tương thích.
- Bytecode coverage khi chạy test và thu thập instrumentation.

### Ví dụ công cụ

| Công cụ | Đầu vào chính | Mục đích |
|---|---|---|
| **SpotBugs** | Java class files/compiled output; có thể cần auxiliary classpath. | Tìm bug patterns bằng phân tích bytecode, ví dụ một số lỗi null, resource và concurrency. |
| **JaCoCo** | Class files và dữ liệu thực thi từ test/instrumentation. | Đo coverage dựa trên bytecode, sau đó ánh xạ kết quả về source khi có thông tin phù hợp. Đây là công cụ đo coverage, không phải static bug analyzer tổng quát. |
| **Soot** | Bytecode hoặc các biểu diễn trung gian mà framework hỗ trợ. | Framework phân tích và chuyển đổi chương trình Java/JVM, có thể dùng cho control-flow/data-flow và nghiên cứu phân tích tĩnh. |

### Ưu điểm

- Phân tích được chương trình sau khi compiler đã giải quyết nhiều cấu trúc ngôn ngữ.
- Có thể nhận diện mẫu lỗi ở mức instruction hoặc control-flow mà source rule không dễ biểu diễn.
- Không phụ thuộc hoàn toàn vào cách source được format hoặc chia dòng.
- Hữu ích khi cần phân tích artifact thực tế sẽ được JVM nạp.

### Giới hạn

- Cần build thành công và có class files đúng phiên bản.
- Finding ở mức bytecode có thể khó liên hệ trực tiếp với source nếu thiếu debug information hoặc source mapping.
- Compiler có thể tạo synthetic methods, bridge methods, lambda implementation hoặc cấu trúc khác với source ban đầu.
- Kết quả phụ thuộc target bytecode, compiler và các bước transform như shading hoặc instrumentation.
- Analyzer có thể cần classpath bổ sung để hiểu kiểu và dependency được tham chiếu.

Bytecode analysis thường phù hợp sau build. Nếu pipeline chỉ chạy scanner trên source mà không tạo compiled output, các rule yêu cầu class files sẽ không có đủ dữ liệu.

## 5. Classpath – môi trường phân giải kiểu và dependency

Classpath không phải một dạng mã thứ ba. Nó là tập các vị trí mà compiler hoặc analyzer tra cứu để tìm class và tài nguyên cần thiết.

Classpath có thể gồm:

- Thư mục output chứa class của project, ví dụ `build/classes/java/main` hoặc `target/classes`.
- Thư viện bên thứ ba dạng JAR.
- Output của các module nội bộ mà module hiện tại phụ thuộc.
- Các thư viện test nếu đang phân tích test source hoặc test bytecode.
- Một số generated classes hoặc annotation processor outputs.

Với Java module system, module-path cung cấp các module đã đóng gói hoặc module directories. Một số analyzer và build tool cần nhận cả classpath lẫn module-path hoặc dùng cấu hình tương đương do build system cung cấp.

### Vì sao analyzer cần classpath?

Giả sử source có:

```java
import com.example.payment.PaymentClient;

class CheckoutService {
    private final PaymentClient client;

    CheckoutService(PaymentClient client) {
        this.client = client;
    }
}
```

Parser có thể nhận ra tên `PaymentClient` là một kiểu được dùng trong source. Nhưng để phân giải chính xác kiểu đó, biết superclass, interface, method overload, annotation hoặc contract của nó, analyzer cần tìm class definition trong project output hoặc dependency JAR. Nếu thiếu classpath, analyzer có thể báo unresolved symbol, bỏ qua một rule hoặc đưa ra kết quả kém chính xác.

### Những loại phân giải thường phụ thuộc classpath

- Xác định kiểu thực tế của biểu thức và biến.
- Phân giải overload, override và method invocation.
- Xác định quan hệ kế thừa và interface implementation.
- Đọc annotation và metadata của thư viện.
- Theo dõi luồng dữ liệu qua API ngoài.
- Phân tích dependency giữa các module và package.
- Kiểm tra cách gọi framework hoặc thư viện cụ thể.

Không phải mọi rule đều cần classpath. Một rule kiểm tra khoảng trắng hoặc tên biến có thể chạy chỉ với source. Một rule cần biết method nào được gọi hoặc kiểu nào được kế thừa thường cần semantic information.

## 6. Classpath và module-path trong Java

### Classpath

Classpath truyền thống tìm class và resource theo danh sách thư mục/JAR. Khi dùng `javac`, có thể chỉ định bằng `-classpath` hoặc `-cp`:

```sh
javac -cp "lib/payment-api.jar;lib/common.jar" -d build/classes src/main/java/com/example/CheckoutService.java
```

Ví dụ trên dùng dấu phân cách `;` của Windows. Trên Linux/macOS, classpath thường dùng `:`. Trong build tool, nên để Maven hoặc Gradle quản lý classpath thay vì tự ghép chuỗi thủ công.

### Module-path

JPMS dùng module-path để tìm named modules. Compiler có thể nhận `--module-path` và các tùy chọn liên quan đến module:

```sh
javac --module-path "mods;lib" -d out --module-source-path src <source-files>
```

Đây là dạng lệnh minh họa; thay `<source-files>` bằng danh sách source file phù hợp với cấu trúc module và shell đang dùng. Dấu phân cách `;` trong ví dụ là của Windows; Linux/macOS thường dùng `:`. Analyzer phải hỗ trợ JPMS và nhận đúng module graph. Không nên thay module-path bằng classpath tùy tiện vì điều đó có thể làm mất ý nghĩa của `module-info.java`, readability và exports.

### Khi dự án dùng cả hai

Một project có thể có classpath cho dependencies truyền thống và module-path cho named modules. Build tool thường giải quyết phần lớn cấu hình này. Khi tích hợp analyzer độc lập, hãy kiểm tra tài liệu để biết cách truyền module-path, classpath và compiled outputs.

## 7. Công cụ source-only, bytecode và hybrid

Trên thực tế, nhiều công cụ không nằm gọn trong một nhóm. Có thể phân loại theo đầu vào chính và thông tin bổ sung cần thiết:

| Kiểu tích hợp | Đầu vào chính | Cần build? | Có thể cần classpath? | Ví dụ điển hình |
|---|---|---|---|---|
| **Source-oriented** | `.java`, source roots và cấu hình parser. | Không nhất thiết cho rule cú pháp/style. | Có thể, nếu rule cần type resolution. | Checkstyle; PMD cho các rule source-based. |
| **Compiler-integrated** | Source cùng compiler model. | Có, vì chạy trong hoặc gắn với compile. | Có, compiler cần dependency để phân giải kiểu. | Error Prone. |
| **Bytecode-oriented** | `.class`, compiled output hoặc JAR. | Có. | Có thể, để phân giải class được tham chiếu. | SpotBugs; Soot. |
| **Hybrid source + semantic/bytecode** | Source, compiled binaries và dependency metadata. | Thường có. | Thường có. | SonarJava trong các cấu hình cần Java binaries. |
| **Runtime instrumentation/coverage** | Bytecode để instrument và dữ liệu thực thi từ test. | Có. | Cần class files tương ứng; dependency tùy môi trường chạy. | JaCoCo. |

Điểm cần nhớ: classpath là một input có thể được yêu cầu ở nhiều kiểu tích hợp. Không nên suy luận rằng công cụ đọc source thì không bao giờ cần classpath hoặc công cụ đọc bytecode thì tự động hiểu toàn bộ dependency.

## 8. Chọn công cụ theo mục tiêu kiểm tra

| Mục tiêu | Kiểu công cụ phù hợp | Lý do |
|---|---|---|
| Format, naming, import order | Source-oriented | Cấu trúc source đủ để kiểm tra. |
| AST pattern và code smell đơn giản | Source-oriented | Rule làm việc trực tiếp với cấu trúc cú pháp. |
| Lỗi phụ thuộc kiểu, overload hoặc inheritance | Compiler-integrated hoặc source analyzer có semantic resolution | Cần biết kiểu thực tế và quan hệ symbol. |
| Bug pattern trong bytecode/control flow | Bytecode-oriented | Analyzer kiểm tra representation sau compile. |
| Coverage của unit/integration test | Runtime instrumentation/coverage | Cần ghi nhận lệnh/nhánh được thực thi. |
| Kiểm tra API/framework và dependency | Hybrid hoặc analyzer có classpath | Cần hiểu metadata và kiểu của thư viện. |
| Kiểm tra kiến trúc module/package | Source/dependency graph hoặc bytecode, tùy công cụ | Cần biết cấu trúc package và các quan hệ phụ thuộc. |

Một pipeline có thể kết hợp nhiều loại công cụ. Source lint chạy sớm để phản hồi nhanh; compiler-integrated checks chạy cùng build; bytecode analyzer chạy sau compile; coverage chạy khi test; quality gate tổng hợp report cuối cùng.

## 9. Ví dụ luồng phân tích trong dự án Java

Giả sử một dịch vụ Java dùng Maven hoặc Gradle, có source chính, test source, dependency JAR và generated code.

```mermaid
flowchart TD
    A[Checkout source và build config] --> B[Resolve dependencies]
    B --> C[Source analysis]
    B --> D[Compile main/test]
    D --> E[Compiled class files]
    E --> F[Bytecode analysis]
    E --> G[Run tests + coverage instrumentation]
    G --> H[Coverage report]
    C --> I[Collect findings]
    F --> I
    H --> J[Validate reports]
    I --> J
    J --> K[Quality gate]
```

Trong luồng này:

- Source analysis có thể chạy trước compile nếu các rule không cần type resolution.
- Compiler-integrated checks chạy trong quá trình compile và sử dụng dependency graph của build.
- Bytecode analysis cần class files vừa được tạo.
- Coverage cần instrument class files và thu thập execution data từ test.
- Quality gate chờ các report bắt buộc, kiểm tra metadata và áp dụng policy.

Nếu một source analyzer cần classpath, bước đó cũng phải chờ dependency resolution hoặc build metadata tương ứng. Không nên ép mọi công cụ chạy cùng một thời điểm nếu yêu cầu input khác nhau.

## 10. Cấu hình source roots và generated sources

Analyzer cần biết đâu là source code do nhóm duy trì và đâu là mã được sinh tự động.

Các source roots thường gặp trong dự án Java:

- `src/main/java`: source production.
- `src/test/java`: source test.
- Thư mục generated source do annotation processor hoặc plugin tạo.
- Source set riêng theo module hoặc profile build.

Nếu analyzer bỏ sót generated source cần kiểm tra, kết quả có thể thiếu. Nếu tính toàn bộ generated code vào report mà không có chính sách, findings có thể bị nhiễu. Nhóm cần xác định rõ:

- Source nào thuộc phạm vi quality gate.
- Test source có profile/rule riêng không.
- Generated source có cần phân tích hay chỉ cần kiểm tra generator/template.
- Thư mục build output có bị đưa nhầm vào source roots không.
- Exclusion nào được phép và ai phê duyệt.

Không nên loại trừ toàn bộ generated code hoặc test code chỉ để giảm số finding mà không hiểu tác động.

## 11. Cấu hình compiled outputs và classpath đúng

Bytecode analyzer và semantic analyzer cần đúng compiled output của source revision hiện tại.

### Những output cần xác định

- Main classes, thường nằm trong `target/classes` với Maven hoặc `build/classes/java/main` với Gradle.
- Test classes, thường nằm trong `target/test-classes` hoặc `build/classes/java/test`.
- Compiled output của các module nội bộ.
- Dependency JAR đúng version đã resolve từ lock/version constraints.
- Generated classes và annotation processor output nếu có.
- Module-path hoặc classpath tương ứng với target đang phân tích.

Đường dẫn trên là ví dụ phổ biến, có thể khác khi project tùy biến build directory hoặc dùng plugin khác.

### Không dùng bytecode cũ

Một lỗi nguy hiểm là scanner đọc class files từ lần build trước trong khi source đã thay đổi. Khi đó report có thể gắn với commit mới nhưng thực chất phân tích artifact cũ. Success criteria nên xác nhận:

- Build hoàn tất trên commit đang phân tích.
- Class files được tạo trong cùng run hoặc có build identity khớp.
- Không có stale output từ thư mục build cũ.
- Analyzer nhận đúng module outputs và dependency versions.
- Report lưu commit SHA, build ID hoặc metadata tương đương.

Clean build có thể giúp điều tra stale artifact, nhưng không nhất thiết phải clean mọi lần nếu cache được quản lý và xác minh đúng.

## 12. Maven và Gradle: để build tool cung cấp môi trường

Maven và Gradle đã biết source sets, dependencies, compile tasks và output directories. Khi có thể, dùng plugin hoặc task tích hợp với build tool để tránh tự tạo classpath thủ công.

### Maven

Trong Maven, các thông tin quan trọng thường đến từ:

- `pom.xml` và dependency management.
- Maven compiler plugin cùng `release`/source-target configuration.
- Main/test source roots.
- Output `target/classes` và `target/test-classes`.
- Generated sources và annotation processor configuration.
- Các profile build đang bật trong CI.

Một số analyzer plugin có goal gắn với lifecycle hoặc nhận classpath từ Maven project model. Cần dùng đúng goal và cấu hình của plugin phiên bản đã chọn; không giả định một lệnh chạy độc lập tự động nhận được toàn bộ Maven model.

### Gradle

Trong Gradle, các thông tin quan trọng thường đến từ:

- `plugins`, `dependencies` và dependency configurations.
- Java toolchain và `options.release` hoặc source compatibility.
- `sourceSets` cho main, test và generated sources.
- `compileJava`, `compileTestJava` và output directories.
- Module configuration nếu dùng JPMS.
- Task graph để bảo đảm analyzer chạy sau task cần thiết.

Plugin Gradle thường có thể lấy classpath từ source set hoặc task dependency. Kiểm tra task graph và plugin documentation để xác nhận analyzer thật sự chờ compile outputs, không chỉ chạy vì task được khai báo trong build file.

### Nguyên tắc chung

- Pin plugin và analyzer version.
- Dùng dependency resolution của build tool.
- Để analyzer nhận đúng source set và compiled output.
- Không ghép classpath bằng cách quét toàn bộ JAR trong máy developer.
- Ghi rõ profile, build variant và JDK được dùng trong CI.

## 13. Java version, compiler và target bytecode

Một dự án có thể dùng JDK mới để build nhưng target bytecode hoặc runtime thấp hơn. Analyzer cần biết cả phiên bản cú pháp lẫn target thực tế.

Các khái niệm cần phân biệt:

| Thành phần | Ý nghĩa | Ảnh hưởng đến phân tích |
|---|---|---|
| **JDK running the build** | JDK thực sự chạy Maven/Gradle/javac. | Ảnh hưởng compiler, tool APIs và khả năng plugin chạy. |
| **Source/release level** | Cú pháp/API mà source được phép sử dụng theo cấu hình compile. | Parser và semantic checks phải hiểu đúng language level. |
| **Target bytecode** | Phiên bản class file được tạo ra. | Bytecode analyzer phải hỗ trợ class file version. |
| **Runtime target** | JVM mà ứng dụng phải chạy trên đó. | Compatibility checks cần kiểm tra API và hành vi không có ở runtime đích. |
| **Analyzer runtime requirement** | JDK mà chính analyzer/plugin cần để chạy. | Có thể khác JDK target của ứng dụng. |

Ví dụ, source dùng cú pháp Java 21 nhưng build tạo bytecode target thấp hơn theo cấu hình phù hợp. Một analyzer parser cũ có thể không hiểu cú pháp mới; một bytecode analyzer cũ có thể không đọc class file version mới. Ngược lại, analyzer chạy trên JDK mới không có nghĩa nó tự động xác minh ứng dụng tương thích với runtime cũ.

## 14. Annotation processing và generated bytecode

Một số dự án dùng annotation processor để tạo source hoặc class trong quá trình compile. Ví dụ, processor có thể sinh builder, metamodel, mapper hoặc mã truy cập dữ liệu.

Điều cần kiểm tra:

- Analyzer source chạy trước hay sau generated-source task?
- Generated source có nằm trong source roots mà analyzer nhận không?
- Bytecode analyzer có đọc class files sau khi annotation processing hoàn tất không?
- Classpath có chứa processor và dependency cần thiết không?
- IDE và CI có cùng cấu hình processor không?
- Generated code được đưa vào metric hoặc loại trừ theo chính sách nào?

Nếu analyzer chạy trước khi generated types được tạo, nó có thể báo unresolved symbol hoặc bỏ qua kiểm tra. Nếu dùng output cũ, report có thể không khớp source hiện tại. Cần đặt dependency giữa các task chính xác và xác minh log.

## 15. Phân tích main source và test source

Main code và test code có mục tiêu khác nhau, vì vậy có thể cần source set và classpath riêng.

| Phạm vi | Source | Classpath thường cần | Mục tiêu |
|---|---|---|---|
| **Main** | `src/main/java` và generated main sources. | Main compile classpath và main outputs. | Kiểm tra production code, API, security và maintainability. |
| **Test** | `src/test/java` và generated test sources. | Test compile classpath, main outputs và test dependencies. | Kiểm tra chất lượng test, assertion, resource và test-specific smells. |
| **Integration test** | Source set integration test nếu tách riêng. | Main outputs, integration dependencies và test runtime. | Kiểm tra contract/tích hợp với service hoặc database. |

Nếu chỉ phân tích main source nhưng report coverage lấy từ unit và integration test, hãy bảo đảm source mapping và class files khớp. Không nên dùng test classpath thay cho main classpath hoặc ngược lại mà không hiểu tác động.

## 16. Lỗi thường gặp khi thiếu hoặc sai classpath

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| `Cannot resolve symbol` hoặc unresolved type | Thiếu dependency JAR, module output hoặc sai source set. | Kiểm tra compile classpath và module dependencies. |
| Analyzer báo thiếu method/field | Đang dùng version dependency khác hoặc classpath không đầy đủ. | So sánh dependency tree và resolved versions của CI. |
| Nhiều finding không liên quan sau khi đổi build | Analyzer không resolve type hoặc framework metadata. | Đọc scanner log, kiểm tra auxiliary classpath và source roots. |
| Không có finding dù source có vấn đề đã biết | Analyzer không nhận source hoặc module output; rule không được bật. | Kiểm tra file count, profile và phạm vi scan. |
| Bytecode version unsupported | Analyzer quá cũ so với class file target. | Nâng analyzer/plugin hoặc build target theo chính sách tương thích. |
| Report không khớp code mới | Class files cũ hoặc artifact từ run khác. | Kiểm tra clean/build task, commit SHA và artifact identity. |
| Lỗi chỉ xuất hiện trong CI | IDE và CI dùng JDK, profile, dependency hoặc source set khác nhau. | So sánh toolchain, task graph, environment và resolved dependencies. |
| Lỗi với JPMS | Analyzer chỉ nhận classpath hoặc thiếu module-path. | Kiểm tra hỗ trợ JPMS và cấu hình module graph. |

Không nên xử lý mọi lỗi unresolved symbol bằng cách thêm tất cả JAR trên máy vào classpath. Cách đó có thể che xung đột version, đưa dependency không liên quan vào phân tích hoặc làm kết quả khác giữa developer và CI.

## 17. Tích hợp vào IDE, commit, PR và CI

Mỗi điểm kiểm tra có thể dùng loại analyzer phù hợp với thời gian và dữ liệu sẵn có.

| Điểm kiểm tra | Analyzer phù hợp | Mục tiêu |
|---|---|---|
| **IDE khi gõ code** | Source parser/linter; compiler checks khi có thể. | Phản hồi nhanh về cú pháp, style và một số lỗi rõ ràng. |
| **Pre-commit** | Source lint và checks nhanh. | Ngăn lỗi dễ sửa trước khi commit. |
| **Local build** | Compiler-integrated analysis và test. | Xác minh type resolution, compile và hành vi. |
| **PR CI** | Source analysis, compile checks, bytecode analysis và coverage theo nhu cầu. | Đánh giá source và artifact của đúng commit. |
| **Main branch/full scan** | Bộ analyzer đầy đủ cùng classpath/module graph hoàn chỉnh. | Theo dõi chất lượng tổng thể và nợ kỹ thuật. |

Một pipeline tham chiếu:

```mermaid
flowchart TD
    A[Checkout commit] --> B[Resolve dependencies và JDK]
    B --> C[Source lint không cần semantic resolution]
    B --> D[Compile + annotation processing]
    D --> E[Class files và module outputs]
    E --> F[Bytecode/semantic analysis]
    E --> G[Tests + coverage instrumentation]
    C --> H[Collect reports]
    F --> H
    G --> H
    H --> I[Validate revision và completeness]
    I --> J[Quality gate]
    J --> K[PR status]
```

Source lint có thể chạy song song với dependency resolution nếu rule không cần classpath. Semantic source analysis và bytecode analysis cần chờ đúng input. Coverage cần chạy test trên class files được build từ commit hiện tại. Gate phải chờ report và metadata đã được xác minh.

## 18. Contract đầu vào cho từng loại công cụ

| Loại công cụ | Input bắt buộc thường gặp | Output cần kiểm tra |
|---|---|---|
| Source parser/linter | Source roots, Java language level, rule profile, encoding và exclusions. | File đã phân tích, syntax/parser errors, findings và tool version. |
| Source semantic analyzer | Source roots, JDK model, classpath/module-path, generated sources và build metadata. | Resolved symbols, findings, unresolved dependencies và scan scope. |
| Compiler-integrated analyzer | Source, compiler/JDK, build options, dependency graph và processor config. | Compile status, diagnostics, findings và compiler version. |
| Bytecode analyzer | Compiled class files, target class version, auxiliary classpath và module outputs nếu cần. | Class files đã phân tích, findings và warning về missing classes. |
| Coverage tool | Compiled classes, test execution data, source mapping và test scope. | Coverage report, class/source mapping và execution metadata. |

Success criteria cần xác nhận analyzer đã nhận đủ input. Một lệnh scanner trả exit code 0 nhưng bỏ qua module vì thiếu class files không nên được xem là phân tích hoàn tất.

## 19. Ví dụ kiểm tra cấu hình bằng lệnh Java

### Xác định JDK đang dùng

```sh
java -version
javac -version
```

Hai lệnh giúp biết runtime/compiler đang được shell tìm thấy. Trong CI, cần kiểm tra đúng JDK mà build task thực sự sử dụng; Gradle toolchain hoặc Maven toolchain có thể chọn JDK khác với `JAVA_HOME` mặc định.

### Kiểm tra class file

```sh
javap -verbose -classpath target/classes com.example.CheckoutService
```

`javap` có thể hiển thị thông tin class, method và bytecode. Đường dẫn và tên class phải khớp output build thực tế. Với Gradle, thay `target/classes` bằng output tương ứng.

### Xem dependency của Maven

```sh
mvn dependency:tree
```

Lệnh giúp kiểm tra dependency graph đã resolve. Với Gradle, có thể dùng task dependency insight hoặc dependencies report cho configuration tương ứng. Cần xem đúng configuration main/test và đúng build profile.

Các lệnh trên hỗ trợ điều tra; chúng không thay thế cấu hình analyzer. Sau khi xác minh, cần bảo đảm scanner dùng chính dependency/toolchain đã được build tool resolve.

## 20. Ví dụ: vì sao một source analyzer cần classpath

Giả sử một rule cần phát hiện việc gọi API không an toàn của thư viện `PaymentClient`. Source có lời gọi:

```java
client.execute(request);
```

Nếu parser chỉ biết cú pháp, nó thấy một method invocation tên `execute`. Nhưng có thể nhiều kiểu khác nhau đều có method cùng tên. Để xác định lời gọi thực sự trỏ đến `com.vendor.payment.PaymentClient.execute`, analyzer cần resolve kiểu của `client` và tìm định nghĩa method trong dependency JAR.

Khi classpath thiếu hoặc chứa sai version:

- Analyzer có thể không biết method được gọi.
- Rule nhận diện API cụ thể có thể không chạy.
- Analyzer có thể báo unresolved symbol hoặc giảm độ chính xác.
- Developer và CI có thể nhận kết quả khác nhau nếu dependency resolution khác.

Do đó, một công cụ đọc source vẫn có thể cần classpath. Tên gọi “source analyzer” chỉ mô tả representation đầu vào chính, không đảm bảo nó chỉ cần file `.java`.

## 21. Ví dụ: vì sao bytecode analyzer vẫn có thể cần classpath

SpotBugs đọc bytecode của class đã biên dịch để tìm bug patterns. Tuy nhiên, class đó có thể gọi method hoặc kế thừa kiểu từ dependency bên ngoài. Auxiliary classpath giúp analyzer tìm những class liên quan khi phân tích.

Nếu thiếu dependency:

- Một số class không thể được phân giải.
- Một số detector có thể mất thông tin về kiểu hoặc hierarchy.
- Report có thể chứa warning về missing classes.
- Kết quả có thể không đầy đủ tùy rule và cấu trúc chương trình.

Vì vậy, bytecode đầu vào và classpath bổ sung là hai thành phần khác nhau nhưng có thể cùng cần thiết. Hãy đọc log và tài liệu của phiên bản SpotBugs/plugin đang sử dụng để xác định mức độ ảnh hưởng của missing classes.

## 22. Kiểm soát tính nhất quán giữa IDE và CI

Developer có thể dùng JDK, dependency cache và IDE model khác với CI. Nếu không đồng bộ, cùng một source có thể tạo kết quả khác nhau.

Hãy thống nhất:

- JDK/toolchain được dùng để build và phân tích.
- Java source/release level và target bytecode.
- Dependency versions và lock/constraint strategy.
- Source sets, generated sources và exclusions.
- Analyzer/plugin version và quality profile.
- Classpath/module-path cho main, test và từng module.
- Build variant/profile và annotation processor configuration.

IDE có thể chạy subset rule nhanh để phản hồi tức thì. CI vẫn cần chạy cấu hình có thẩm quyền và đầy đủ hơn. Nếu hai môi trường không thể giống hoàn toàn, cần ghi rõ khác biệt và không dùng kết quả IDE thay cho required CI check.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ mọi source analyzer không cần classpath. | Semantic rules có thể thiếu thông tin kiểu và bỏ sót lỗi. | Kiểm tra yêu cầu type resolution của từng analyzer/rule. |
| Nghĩ bytecode analyzer tự hiểu mọi dependency. | Missing classes làm giảm khả năng phân tích. | Truyền auxiliary classpath và module outputs khi cần. |
| Dùng classpath tự ghép từ máy developer. | CI và local khác nhau, dependency conflict bị che. | Dùng build tool model và dependency resolution đã kiểm soát. |
| Scanner đọc class files cũ. | Report không đại diện cho source revision hiện tại. | Gắn build artifact với commit và xác minh output mới. |
| Không phân biệt source level và target bytecode. | Parser hoặc analyzer không hỗ trợ cú pháp/class version. | Khai báo source/release, target và analyzer compatibility riêng. |
| Bỏ qua generated sources/annotation processing. | Unresolved type hoặc thiếu phân tích phần mã được tạo. | Đặt task dependency và source roots đúng. |
| Dùng classpath thay cho module-path tùy tiện. | Mất thông tin ranh giới và readability của JPMS. | Cấu hình module-path theo hỗ trợ của build tool/analyzer. |
| Coi report rỗng là không có vấn đề. | Source scope có thể chưa được analyzer nhận. | Xác minh file count, class count, exclusions và scanner log. |
| Chỉ phân tích main nhưng dùng report test không khớp. | Coverage/source mapping không chính xác. | Tách main/test source set và classpath rõ ràng. |

## 24. Checklist tích hợp công cụ phân tích Java

### Xác định loại công cụ

- [ ] Biết công cụ đọc source, bytecode hay kết hợp cả hai.
- [ ] Biết rule nào cần semantic resolution hoặc classpath.
- [ ] Phân biệt static analyzer, compiler-integrated checker và coverage tool.
- [ ] Đã kiểm tra Java version và class file version được hỗ trợ.

### Chuẩn bị input

- [ ] Source roots main/test/generated được xác định.
- [ ] JDK, source/release level và target bytecode được ghi rõ.
- [ ] Main/test compiled outputs thuộc đúng commit.
- [ ] Dependency classpath và module-path được build tool cung cấp đúng.
- [ ] Annotation processing hoàn tất trước bước cần generated classes.
- [ ] Exclusions và phạm vi phân tích được công bố.

### Xác minh kết quả

- [ ] Analyzer version và profile version được lưu.
- [ ] Scanner log không có missing class/source hoặc parser warning chưa xử lý.
- [ ] Số file/class được phân tích phù hợp với scope dự kiến.
- [ ] Report gắn với commit SHA và build ID hiện tại.
- [ ] Coverage report ánh xạ đúng source và class files.
- [ ] IDE và CI dùng cấu hình tương thích, khác biệt được ghi nhận.

Source analysis giúp kiểm tra cấu trúc và quy tắc trên mã developer viết; bytecode analysis kiểm tra representation mà compiler tạo ra; classpath và module-path cung cấp thông tin để compiler/analyzer phân giải kiểu và dependency. Khi phân biệt đúng ba khía cạnh này, nhóm có thể chọn công cụ phù hợp, cung cấp đủ input và tránh những report thiếu dữ liệu trong continuous inspection. Kết quả đáng tin cậy cần gắn với đúng source revision, build outputs, Java version và dependency graph.
