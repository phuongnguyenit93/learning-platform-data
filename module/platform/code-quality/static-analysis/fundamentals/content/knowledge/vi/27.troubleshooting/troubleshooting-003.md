# Mã nguồn và bytecode cũ gây vị trí hoặc kết luận sai

## Mục tiêu học tập

Một cảnh báo phân tích tĩnh có thể chỉ đúng vào một dòng nhìn thấy trong IDE, nhưng khi mở dòng đó, developer không tìm thấy lời gọi được mô tả. Finding khác có thể biến mất sau khi sửa code rồi xuất hiện lại ở một dòng không liên quan. Stack trace trỏ tới source đã đổi, analyzer nhắc một overload không còn tồn tại, hoặc hai máy chạy cùng commit lại đưa ra kết quả khác nhau.

Những hiện tượng này thường xuất hiện khi **mã nguồn, bytecode, metadata debug và classpath không thuộc cùng một bản build**. Java compiler biến source thành class file; analyzer có thể đọc source, bytecode hoặc kết hợp cả hai. Vị trí trong báo cáo thường cần được ánh xạ từ cấu trúc phân tích về file và dòng. Nếu source thay đổi sau khi compile, class cũ còn trong output directory, dependency bị trùng version hoặc debug metadata không đầy đủ, vị trí và kết luận có thể trở nên khó tin cậy.

Bài thuộc chương **Khắc phục sự cố**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung tập trung vào cách chẩn đoán sự lệch nhau giữa source và bytecode, từ luồng điều khiển, luồng dữ liệu đến vị trí cảnh báo; đồng thời chỉ ra cách kiểm tra build, classpath, debug information, generated source và artifact trước khi kết luận analyzer sai.

Sau bài này, bạn có thể:

- Phân biệt analyzer đọc source với analyzer đọc bytecode và hiểu vì sao chúng có thể báo vị trí khác nhau.
- Giải thích vai trò của **LineNumberTable**, **SourceFile**, **SourceDebugExtension** và debug information trong class file.
- Nhận diện bytecode cũ, output directory còn sót class, dependency sai version và class trùng tên.
- Chẩn đoán sai lệch do Java/JDK/compiler flags, multi-module build, incremental compilation và generated source.
- Dùng **javap**, build logs và dependency reports để kiểm tra artifact thực tế.
- Phân biệt source line mapping không chính xác với kết luận phân tích sai về ngữ nghĩa.
- Xử lý source đã đổi, code bị obfuscate, bytecode không có line table và source map của code sinh tự động.
- Tạo quy trình tái lập, lưu bằng chứng và chỉ kết luận khi source, class, tool và classpath đã được đồng bộ.

## 1. Hiểu hiện tượng trước khi sửa cấu hình

Khi báo cáo static analysis không khớp với code đang mở, đừng lập tức tắt rule hoặc suppress finding. Trước hết cần xác định **đang không khớp ở tầng nào**.

Có bốn nhóm hiện tượng thường gặp:

| Hiện tượng | Ví dụ | Tầng cần điều tra |
| --- | --- | --- |
| **Sai file hoặc dòng** | Cảnh báo ở dòng 80 nhưng lời gọi ở dòng 63 | Debug metadata, source mapping, stale class |
| **Sai symbol/kiểu** | Report nói gọi overload cũ, source hiện tại gọi overload khác | Bytecode hoặc classpath không cùng revision |
| **Sai đường điều khiển/luồng dữ liệu** | Analyzer nói giá trị chưa null-check dù source có guard | Class cũ, compiler transformation, model/cấu hình |
| **Kết quả không ổn định** | Máy local và CI báo khác nhau trên cùng commit | JDK, dependency resolution, build cache, generated output |

Một finding có thể vừa có **vị trí không chính xác** vừa có **ngữ nghĩa phân tích không còn tương ứng với source hiện tại**. Hai vấn đề này phải được kiểm tra riêng.

### 1.1. Cây quyết định ban đầu

```mermaid
flowchart TD
    A["Finding không khớp source đang mở"] --> B{"Analyzer đọc source hay bytecode?"}
    B -->|"Source"| C["Kiểm tra checkout, file path, generated source và source set"]
    B -->|"Bytecode"| D["Kiểm tra class artifact, timestamp/hash và classpath"]
    B -->|"Cả hai"| E["Xác minh source/class cùng revision và đúng module"]
    C --> F{"Vị trí đã khớp chưa?"}
    D --> F
    E --> F
    F -->|"Chưa"| G["Kiểm tra line table, SMAP, obfuscation mapping"]
    F -->|"Rồi"| H["Kiểm tra rule, model, CFG/dataflow và assumptions"]
    G --> I["Tái lập từ clean build và lưu bằng chứng"]
    H --> I
```

Điểm quan trọng: **một vị trí sai không tự chứng minh rule sai**, và một vị trí đúng cũng không chứng minh kết luận phân tích đúng. Hãy xác minh từng lớp.

## 2. Source analysis và bytecode analysis khác nhau thế nào?

### 2.1. Phân tích source

Source analyzer thường đọc Java source và xây dựng các mô hình như:

- Token và cú pháp.
- Abstract Syntax Tree (AST).
- Symbol, kiểu tĩnh và overload resolution.
- Control Flow Graph (CFG).
- Dataflow và nullness.
- Annotation, comment hoặc cấu hình gắn với source.

Ưu điểm là finding có thể gắn trực tiếp với dòng và cấu trúc code mà developer đang sửa. Tuy nhiên, analyzer cần parser phù hợp với Java language level, classpath và mô hình framework. Một parser không hiểu cú pháp mới hoặc symbol không resolve được có thể báo lỗi phân tích, bỏ qua rule hoặc tạo kết luận không đáng tin.

### 2.2. Phân tích bytecode

Bytecode analyzer đọc class file đã biên dịch. Nó có thể kiểm tra:

- Instruction trong method.
- Descriptor của field và method.
- Constant pool và reference tới class.
- Inheritance/interface và call graph.
- Exception table.
- Stack map frame và một số thuộc tính class.
- Metadata debug như line number và source file.

Bytecode phản ánh kết quả compiler đã tạo, vì vậy hữu ích cho kiểm tra dependency thực tế, API usage, method invocation và một số lỗi runtime. Nhưng nó không giữ lại toàn bộ cấu trúc source ban đầu. Một biểu thức có thể được chuyển thành nhiều instruction; một method source có thể tạo nhiều method tổng hợp; compiler có thể chuyển đổi cấu trúc theo semantics của Java.

### 2.3. Analyzer kết hợp source và bytecode

Một số công cụ dùng source để hiển thị vị trí, nhưng dùng class file để suy luận call graph hoặc dữ liệu kiểu. Khi đó cần cả hai đầu vào đồng bộ.

Ví dụ:
- Source revision A có guard null.
- Bytecode trong target directory vẫn được compile từ revision trước, không có guard.
- Analyzer import class file cũ nhưng hiển thị path/dòng từ source revision A.

Kết quả có thể trông như analyzer bỏ qua guard, trong khi thực tế nó đang phân tích **một chương trình khác**.

### 2.4. Hỏi tool đang dùng input nào

Trước khi điều tra finding, xác định:

1. Tool nhận source directory, class directory hay JAR?
2. Có yêu cầu compile trước không?
3. Nó có tự build project hay chỉ đọc artifact đã có?
4. Nó lấy source root và classpath từ Maven/Gradle/IDE nào?
5. Nó có dùng debug line table để ánh xạ vị trí không?
6. Nó có phân tích test/generated source không?
7. Nó có dùng source archive hoặc decompiler khi thiếu source không?

Tên công cụ không đủ để suy ra toàn bộ input. Đọc cấu hình và log của đúng phiên bản đang chạy.

## 3. Vì sao bytecode cũ làm finding sai?

Giả sử source ban đầu:

```java
static int length(String value) {
    return value.length();
}
```

Sau đó developer sửa:

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu class file chưa được biên dịch lại, bytecode vẫn chứa đường gọi String.length() không có guard. Một bytecode analyzer có thể tiếp tục báo null dereference dù source hiện tại đã sửa.

Tương tự, một finding về method call có thể nhắc tới overload cũ vì .class vẫn tham chiếu descriptor cũ. Source hiện tại không còn call đó, nhưng analyzer chưa hề đọc bytecode mới.

### 3.1. Những nguyên nhân phổ biến của stale bytecode

- Chạy analyzer trực tiếp trên target/classes hoặc build/classes sau khi sửa source nhưng chưa compile.
- Copy class file thủ công từ build trước.
- Incremental build không nhận ra input thay đổi do task/input declaration sai.
- Build bị ngắt giữa chừng, output directory chứa hỗn hợp class mới và cũ.
- Đổi package hoặc xóa source nhưng class cũ vẫn nằm trong thư mục output.
- Module phụ thuộc vào JAR local đã cũ thay vì output mới của module upstream.
- IDE compile vào một output directory, CLI analyzer đọc directory khác.
- CI cache hoặc artifact reuse không gắn đúng source revision.

### 3.2. Class cũ vẫn có thể được nạp sau khi source đã xóa

Nếu OldService.java bị xóa nhưng OldService.class còn trong output directory, class cũ có thể vẫn xuất hiện trong classpath. Một analyzer quét toàn bộ thư mục class có thể báo finding ở class không còn source tương ứng.

Điều này cũng có thể làm runtime behavior khác source checkout: ứng dụng đóng gói artifact chứa class cũ, hoặc một classpath directory đứng trước JAR mới khiến JVM nạp class ngoài dự kiến.

### 3.3. Không dùng timestamp làm bằng chứng duy nhất

Timestamp giúp phát hiện bất thường nhưng không đủ để chứng minh class tương ứng với source:

- Copy artifact có thể giữ timestamp cũ hoặc mới.
- File system và build cache có quy tắc timestamp khác nhau.
- Hai source khác nhau có thể có timestamp giống nhau.
- Compiler có thể không rebuild vì input tracking khác timestamp.

Khi cần độ tin cậy, dùng **revision, hash artifact, build log và nguồn classpath**. Timestamp chỉ là một tín hiệu điều tra.

## 4. Đồng bộ source và class theo revision

Mỗi lần phân tích cần xác định một bộ đầu vào có thể truy vết:

```text
SOURCE_REVISION:
  commit:
  working_tree_clean:
  submodules_or_generated_inputs:

BUILD:
  command:
  JDK_VENDOR_AND_VERSION:
  compiler_version:
  language_level:
  target_or_release:
  build_profile:

ARTIFACT:
  module:
  output_directory_or_jar:
  artifact_hash:
  build_timestamp:
  source_revision_metadata:

ANALYZER:
  name_and_version:
  input_mode:
  rule_profile:
  classpath_origin:
  analysis_status:
```

Đây là mẫu evidence, không phải format bắt buộc của một analyzer cụ thể.

### 4.1. Nguyên tắc “cùng một snapshot”

Source, class files, dependency JAR, generated source và analyzer configuration phải được tạo hoặc resolve từ cùng một build snapshot. Nếu một thành phần được lấy từ build trước, phải ghi rõ và chứng minh nó vẫn tương thích.

### 4.2. Build sạch để loại bỏ output cũ

Với Maven, ví dụ quy trình:

```bash
mvn -B -ntp clean verify
```

clean yêu cầu Maven xóa output build chuẩn trước khi chạy lifecycle. Tuy nhiên, nó không tự xóa các thư mục tùy chỉnh nằm ngoài build directory, class file được copy thủ công hoặc output do một plugin ghi vào vị trí không khai báo.

Với Gradle:

```bash
./gradlew clean build
```

Trên Windows có thể dùng gradlew.bat. Cần xác nhận task clean thực sự xóa output mà analyzer đang đọc. Nếu analyzer đọc một thư mục external hoặc cache tùy chỉnh, hãy kiểm tra và xử lý riêng theo build design.

**Không xóa output tùy tiện trong khi build đang chạy.** Trước hết xác định đường dẫn và owner của artifact; tránh xóa dữ liệu build dùng chung hoặc cache không thuộc module đang điều tra.

### 4.3. Rebuild đúng module và dependency upstream

Trong Maven multi-module, nếu analyzer chạy trên module orders nhưng dependency nội bộ lấy từ JAR local cũ, build module đơn lẻ có thể không phản ánh code upstream hiện tại. Khi phù hợp, có thể build module cùng dependency reactor:

```bash
mvn -B -ntp -pl orders -am clean verify
```

-pl chọn project, -am yêu cầu build các project mà project được chọn phụ thuộc. Cần dùng đúng module path/artifact ID theo cấu trúc thực tế.

Trong Gradle multi-project, chạy task trên project đúng và xác minh dependency graph. Không giả định output của module upstream luôn là bản mới chỉ vì task của module downstream thành công.

## 5. Kiểm tra class file bằng javap

javap là công cụ đi kèm JDK để hiển thị thông tin class file. Nó giúp xác minh class thực tế mà analyzer/JVM đang nhìn thấy.

### 5.1. Xem bytecode và line number table

```bash
javap -classpath target/classes -c -l -p com.example.orders.OrderService
```

Các tùy chọn:
- -classpath: chỉ định nơi tìm class.
- -c: hiển thị bytecode instruction.
- -l: hiển thị line number table và local variable table nếu có.
- -p: hiển thị cả member không public.

Output có thể chứa dạng:

```text
LineNumberTable:
  line 18: 0
  line 19: 8
  line 20: 16
```

Đây chỉ là minh họa. Mỗi entry ánh xạ một bytecode offset tới số dòng source được compiler ghi nhận. Nó không phải bản đồ một-một giữa từng instruction và từng dòng.

### 5.2. Xem descriptor và method invocation

```bash
javap -classpath target/classes -c -p -s com.example.orders.OrderService
```

-s hiển thị internal type signatures/descriptors. Có thể đối chiếu:
- Method descriptor mà bytecode gọi.
- Kiểu trả về.
- Field descriptor.
- Overload thực tế được compile.

Nếu report nêu method find(Ljava/lang/String;)... nhưng source hiện tại gọi overload nhận UUID, hãy xác định analyzer đang đọc class file từ đâu trước khi kết luận.

### 5.3. Xem metadata chi tiết

```bash
javap -classpath target/classes -v com.example.orders.OrderService
```

-v hiển thị constant pool và các class attributes chi tiết hơn, có thể tìm:
- SourceFile.
- LineNumberTable.
- LocalVariableTable.
- SourceDebugExtension.
- RuntimeVisibleAnnotations.
- RuntimeInvisibleAnnotations.
- BootstrapMethods.
- InnerClasses, EnclosingMethod, NestHost/NestMembers tùy class version.

Không phải mọi class đều chứa mọi attribute. Sự vắng mặt có thể do compiler flags, toolchain hoặc loại class.

### 5.4. Xem class file version

Trong output verbose, major version cho biết class file version. Nếu analyzer hoặc runtime báo unsupported class version, kiểm tra JDK/compiler tạo artifact và phiên bản analyzer có hỗ trợ định dạng đó không.

Ví dụ một class compile bằng JDK mới có thể không đọc được bởi tool cũ. Không nên giải quyết bằng cách đổi target tùy tiện trước khi xác định toolchain và yêu cầu Java runtime của sản phẩm.

### 5.5. Kiểm tra class được tìm từ đâu

Khi có nhiều class cùng tên, hãy xác định thứ tự classpath và artifact được resolve. javap có thể nhận nhầm class nếu classpath chứa bản khác ở trước. Dùng đường dẫn/classpath tường minh và kiểm tra JAR chứa class.

Ví dụ liệt kê nội dung JAR:

```bash
jar tf libs/orders-model.jar
```

Để xác minh class entry cụ thể:

```bash
jar tf libs/orders-model.jar | findstr OrderService.class
```

findstr là lệnh Windows. Trên shell Unix-like có thể dùng grep. Kết quả tìm thấy một tên class trong JAR chỉ chứng minh entry tồn tại; cần tiếp tục kiểm tra version/hash và dependency thực tế của build.

## 6. LineNumberTable: vì sao dòng cảnh báo có thể lệch?

Class file không giữ nguyên source như một tài liệu văn bản thông thường. Compiler có thể ghi LineNumberTable để ánh xạ bytecode offset tới số dòng source.

### 6.1. Một dòng source có thể sinh nhiều instruction

Ví dụ:

```java
int total = calculatePrice(item) + calculateTax(item);
```

Một dòng source có thể sinh nhiều lệnh bytecode: tải biến, gọi method, cộng số, lưu kết quả. Analyzer có thể phát hiện vấn đề ở instruction giữa biểu thức nhưng chỉ có số dòng chung cho cả dòng source.

### 6.2. Nhiều dòng source có thể ánh xạ tới cùng vùng bytecode

Compiler có thể gộp hoặc tổ chức instruction sao cho một nhóm bytecode offset được gắn với cùng line number. Không thể luôn suy ra chính xác cột hoặc biểu thức con từ line table.

### 6.3. Dòng source có thể dịch chuyển sau compile

Nếu class file được compile từ source cũ, line table giữ số dòng của source cũ. Source hiện tại thêm comment, import, annotation hoặc code phía trên; cùng bytecode cũ vẫn trỏ số dòng cũ, nhưng editor đang hiển thị nội dung khác.

Đây là lý do **source revision và class revision phải khớp** trước khi đánh giá finding.

### 6.4. Debug information có thể bị lược bỏ

Compiler có thể tạo class không có line number hoặc local variable debug data. Khi đó:
- Stack trace có thể hiển thị Unknown Source hoặc chỉ tên file tùy metadata.
- Analyzer có thể báo ở method/class thay vì dòng cụ thể.
- Local variable names có thể không còn trong class file.
- Decompiler không thể tái tạo chính xác tên biến hoặc cấu trúc source gốc.

Thiếu debug metadata không nhất thiết làm bytecode analyzer không thể phân tích; nó chủ yếu ảnh hưởng khả năng ánh xạ và giải thích.

### 6.5. Cấu hình debug info của javac

javac hỗ trợ tùy chọn -g để tạo debug information; có thể chọn các phần như source line, local variable và source file. Build tool có thể dùng cấu hình compiler khác nhau giữa local và CI.

Nếu line number table thiếu, kiểm tra compiler args/effective build config. Không thêm debug data chỉ để “sửa rule” nếu analyzer đang phân tích đúng và chỉ thiếu vị trí; hãy quyết định theo nhu cầu debug, artifact size và chính sách phát hành.

## 7. Source file metadata không phải source mapping đầy đủ

### 7.1. SourceFile

Class file có thể chứa attribute SourceFile, thường chỉ ghi tên file source, không đảm bảo đường dẫn đầy đủ hoặc nội dung source tương ứng. Hai module có thể có file cùng tên như User.java; tên file không đủ để xác định đúng source root.

### 7.2. SourceDebugExtension và SMAP

Code sinh tự động hoặc ngôn ngữ chạy trên JVM có thể dùng SourceDebugExtension chứa thông tin source mapping, thường theo định dạng SMAP. Mapping có thể ánh xạ dòng bytecode về file nguồn khác, ví dụ:
- Java source sinh từ template.
- JSP/generated servlet.
- Một số compiler ngôn ngữ JVM.
- Code được sinh bởi framework hoặc annotation processor có cơ chế mapping riêng.

Không phải mọi Java compiler hay analyzer đều đọc và sử dụng SMAP giống nhau. Khi finding nằm trong generated class, xác định tool có hiểu SourceDebugExtension không và mapping có được tạo ở đúng build step không.

### 7.3. Generated source và annotation processor

Một annotation processor có thể tạo Java source hoặc class file trong build. Khi source gốc không chứa method mà analyzer báo, có thể method được sinh ra.

Hãy kiểm tra:
- Generated source directory của module.
- Processor và version.
- Thời điểm processor chạy.
- Compiler options và processor path.
- Generated output có bị stale giữa hai build không.
- Analyzer đọc generated source hay class output.

Đừng xóa generated source trước khi lưu bằng chứng nếu đang cần tái lập lỗi mapping. Có thể rebuild để tạo lại, nhưng trước đó ghi lại path và revision của processor/input.

## 8. Code được obfuscate hoặc instrumented

Một số pipeline biến đổi class sau compile:
- Obfuscation/renaming.
- Shading/relocation.
- Bytecode instrumentation.
- Coverage instrumentation.
- Aspect weaving.
- Enhancement của ORM hoặc framework.
- Agent instrumentation ở runtime.

Nếu analyzer đọc **class sau transformation** nhưng source mapping thuộc **class trước transformation**, finding có thể trỏ sai method/dòng hoặc tên class đã bị đổi.

### 8.1. Phân biệt artifact trước và sau transformation

Ví dụ pipeline:

```mermaid
flowchart LR
    S["Java source"] --> C["Compiler"]
    C --> B["Original class files"]
    B --> I["Instrumentation / weaving"]
    I --> O["Transformed class files"]
    O --> P["Packaged artifact"]
    B -. "Analyzer có thể đọc" .-> A["Static analyzer"]
    O -. "Analyzer cũng có thể đọc" .-> A
```

Hãy xác định analyzer cần kiểm tra:
- Code do team viết trước transformation.
- Bytecode thực sự được đóng gói.
- Bytecode sau weaving/instrumentation.
- Artifact cuối cùng được deploy.

Mỗi mục tiêu trả lời một câu hỏi khác nhau. Không thay input sang artifact sau transformation mà vẫn kỳ vọng line mapping của source gốc hoạt động hoàn hảo.

### 8.2. Obfuscation mapping

Obfuscator thường có mapping file để liên kết tên class/member đã đổi với tên ban đầu. Nếu cần giải thích stack trace hoặc finding:
- Lưu mapping đúng với artifact/release.
- Không dùng mapping từ build khác.
- Kiểm tra tool hỗ trợ mapping format đó không.
- Giữ nguyên artifact và mapping như một cặp có version/hash.

Mapping sai version có thể tạo ra vị trí và tên source sai dù file mapping có vẻ hợp lệ.

### 8.3. Không phân tích nhầm artifact coverage

Coverage tool có thể instrument class để thêm probe. Nếu analyzer đọc class đã instrument, nó có thể thấy instruction hoặc branch không tồn tại trong source gốc. Dùng class trước instrumentation cho source-level reasoning nếu đó là mục tiêu; dùng class sau instrumentation nếu muốn kiểm tra artifact thực tế, nhưng cần hiểu noise và mapping.

## 9. Java version, compiler và bytecode target không khớp

Java compiler version và bytecode target ảnh hưởng class file, API có thể dùng và một số transformation.

### 9.1. Phân biệt source, target và --release

- -source chọn mức cú pháp/ngôn ngữ Java được chấp nhận.
- -target chọn class file target.
- --release (JDK 9+) kết hợp language level, target class file và API platform phù hợp cho release được chọn.

Chỉ đặt target không tự bảo đảm code chỉ dùng API có trong Java target. Ví dụ code có thể compile bằng JDK mới nhưng tham chiếu API không có ở runtime cũ nếu không dùng release/API checking phù hợp.

### 9.2. Analyzer có thể không hiểu class version

Nếu class file được tạo bởi JDK mới hơn khả năng parser của analyzer, có thể xảy ra:
- Lỗi parse/unsupported version.
- Bỏ qua class.
- Không tạo call graph đầy đủ.
- Kết quả incomplete hoặc sai lệch do fallback.

Hãy nâng analyzer lên version hỗ trợ hoặc compile theo target được dự án hỗ trợ. Không hạ bytecode target chỉ để che lỗi tool nếu việc đó không phù hợp runtime/dependency.

### 9.3. Build local và CI dùng JDK khác nhau

Một developer có thể dùng JDK 21 trong IDE, còn CI dùng JDK 17; Maven toolchain hoặc Gradle toolchain có thể chọn JDK khác với java trên PATH.

Kiểm tra:
- java -version.
- javac -version.
- Toolchain được khai báo.
- Maven compiler configuration hoặc Gradle Java toolchain.
- CI image và setup action.
- JDK thực sự chạy analyzer, không chỉ JDK compile.

### 9.4. Kiểm tra bytecode major version

Lệnh:

```bash
javap -verbose target/classes/com/example/Service.class
```

Tìm major version. So sánh với phiên bản class reader mà analyzer hỗ trợ. Đừng suy từ version JDK trên máy mà không kiểm tra class file thực tế: toolchain có thể compile bằng JDK khác.

## 10. Multi-module build và classpath trùng class

Một dự án Maven/Gradle có thể có nhiều module, mỗi module tạo class/JAR riêng. Nếu analyzer lấy sai classpath, nó có thể phân tích nhầm class cùng fully qualified name.

### 10.1. Hai JAR cùng chứa một class

Giả sử:
- orders-api-1.4.jar chứa com.example.Order.
- orders-api-1.5.jar cũng chứa com.example.Order.
- Module hiện tại compile theo 1.5 nhưng analyzer classpath lại ưu tiên 1.4.

Analyzer có thể resolve method/field theo API cũ, tạo cảnh báo sai hoặc bỏ sót call path. JVM cũng có thể nạp class đầu tiên theo thứ tự classpath, nên đây không chỉ là vấn đề của analyzer.

### 10.2. Kiểm tra dependency tree Maven

```bash
mvn -pl orders dependency:tree
```

Dùng output để kiểm tra version được resolve, dependency transitives và conflict. Với dependency cụ thể, có thể lọc theo group/artifact hoặc dùng các tùy chọn của Maven Dependency Plugin đúng phiên bản.

### 10.3. Kiểm tra dependency insight Gradle

```bash
./gradlew :orders:dependencyInsight --dependency orders-api --configuration runtimeClasspath
```

Tên configuration phải phù hợp project (ví dụ compileClasspath hoặc runtimeClasspath). Không phải module nào cũng có cùng configuration.

### 10.4. Xác định classpath analyzer thực sự dùng

Dependency tree của build không nhất thiết giống classpath do IDE hoặc analyzer tự dựng. Xem:
- Log debug của plugin.
- Classpath file/argument được tạo.
- Module output directories.
- JAR version và thứ tự.
- Test vs main classpath.
- Annotation processor path nếu tool cần.
- Dependency scope bị loại hoặc thêm.

### 10.5. Duplicate class có thể đến từ shaded JAR

Một thư viện shaded có thể chứa bản copy của class dưới package cũ hoặc relocated package. Nếu có class trùng FQN, cần xác định class loader/build resolution thực tế. Không chỉ xóa một dependency theo cảm tính; kiểm tra ai cần nó và artifact cuối cùng chứa gì.

## 11. Incremental compilation và build cache

Incremental build giúp tiết kiệm thời gian bằng cách chỉ biên dịch phần thay đổi. Nhưng nếu input/output của task khai báo sai hoặc cache key thiếu thành phần, output có thể không tương ứng source/config hiện tại.

### 11.1. Dấu hiệu đáng nghi

- Chạy clean build thì finding biến mất.
- Chạy lại incremental build thì finding quay lại.
- Xóa một source nhưng class tương ứng vẫn nằm trong output.
- Đổi annotation processor nhưng generated source không đổi.
- Đổi compiler args mà task không được thực thi lại.
- Local và CI có cache khác nhau.
- Module downstream phân tích class của upstream từ cache cũ.

### 11.2. So sánh clean build và incremental build

Dùng cùng revision, toolchain và dependency:

1. Lưu report của incremental build.
2. Chạy clean build.
3. Chạy analyzer với đúng input vừa tạo.
4. So sánh class inventory, hash và findings.
5. Nếu khác nhau, xác định task/output/cache nào gây lệch.

Đây là phép kiểm tra chẩn đoán; không mặc định clean build luôn đúng nếu generated input hoặc environment vẫn khác.

### 11.3. Gradle build cache

Gradle cache dựa trên khai báo input/output và tính xác định của task. Nếu custom task không khai báo đủ input, cache có thể trả output không còn phù hợp. Hãy kiểm tra task implementation/plugin và build scan/log khi cần. Tránh tắt toàn bộ cache vĩnh viễn trước khi xác định task nào khai báo sai.

### 11.4. Maven incremental/compiler plugin

Maven compiler plugin, annotation processor và plugin tạo bytecode có thể có cấu hình incremental khác nhau. Kiểm tra phiên bản, execution phase, generated source directory và log compile. clean là bước cô lập tốt, nhưng phải xác nhận mọi output mà analyzer đọc đều được tạo lại.

## 12. Source bị thay đổi sau compile: một ví dụ điều tra

Giả sử analyzer báo NullPointerException ở OrderService.java:42. Source hiện tại:

```java
static String displayName(Customer customer) {
    if (customer == null) {
        return "unknown";
    }
    return customer.name().trim();
}
```

Developer tin rằng guard đã xử lý null. Điều tra:

1. Kiểm tra analyzer đọc source hay class.
2. Ghi commit và trạng thái working tree.
3. Xác định đường class output của module.
4. Dùng javap -c -l trên class tương ứng.
5. Xem bytecode có nhánh kiểm tra null trước call không.
6. Kiểm tra classpath có một OrderService khác không.
7. Chạy clean build và phân tích lại.
8. Nếu finding còn, xem customer.name() có thể trả null không; guard trên customer không bảo đảm name() non-null.
9. Nếu finding biến mất, so sánh hash và build log để xác định stale class.

Ví dụ này cho thấy có ít nhất hai giả thuyết khác nhau:
- **Stale bytecode:** class không chứa guard mới.
- **Nullness path thực sự:** receiver customer không null, nhưng giá trị trả từ name() vẫn có thể null trước trim().

Đừng dừng ở giả thuyết đầu tiên chỉ vì source có một null guard.

## 13. Phân biệt sai line mapping với sai kết luận dataflow

Khi finding nằm ở dòng bất ngờ, cần xem liệu analyzer có mô tả đúng instruction/path nhưng ánh xạ sai dòng hay không.

### 13.1. Ví dụ line mapping sai nhưng kết luận có thể đúng

Source:

```java
String normalized = input.trim();
String result = normalized.toLowerCase();
return result;
```

Bytecode analyzer phát hiện input có thể null tại trim(), nhưng line table không đầy đủ hoặc source đã dịch chuyển. Report có thể gắn finding vào dòng 2 thay vì dòng 1. Kết luận nullness vẫn có thể đúng; vị trí cần xác minh bằng bytecode offset và mapping.

### 13.2. Vị trí đúng nhưng kết luận có thể sai

Analyzer chỉ vào đúng input.trim() nhưng dùng classpath có annotation model cũ, hoặc thiếu summary của một method bảo đảm non-null. Khi đó line mapping đúng nhưng dataflow assumption có thể sai.

### 13.3. Phân loại kết quả điều tra

| Vị trí | Kết luận | Hướng xử lý |
| --- | --- | --- |
| Sai | Có thể đúng | Sửa source mapping/debug metadata; giữ nguyên finding trong lúc điều tra |
| Sai | Sai | Đồng bộ source/classpath, sau đó xem lại rule/model |
| Đúng | Có thể đúng | Review path và điều kiện |
| Đúng | Sai | Tạo minimal reproducer, kiểm tra model/contract và rule |
| Không xác định | Không xác định | Ghi incomplete/inconclusive; không suppress như false positive |

Tách hai câu hỏi giúp tránh sửa nhầm rule để giải quyết lỗi hiển thị.

## 14. Generated code, Lombok và annotation processor

Generated code làm source/bytecode relationship phức tạp hơn vì class có thể chứa method không thấy trong file Java viết tay.

### 14.1. Annotation processor tạo source

Một processor có thể tạo:
- Java source mới.
- Class file trực tiếp.
- Metadata hoặc resource dùng ở compile/runtime.

Hãy xem output directory do compiler/build plugin cấu hình, ví dụ target/generated-sources/annotations trong một số Maven setup hoặc thư mục generated tương ứng của Gradle. Không mặc định mọi dự án dùng cùng path.

### 14.2. Lombok và AST transformation

Lombok có thể thêm getter, constructor, builder hoặc method vào quá trình compile mà source file không viết tường minh. Analyzer source-only có thể không nhìn thấy method như bytecode analyzer. IDE plugin có thể hiển thị AST đã được mở rộng khác với parser ngoài IDE.

Khi finding nhắc tới method generated:
- Xác định analyzer đọc source hay class.
- Kiểm tra Lombok version và annotation processor setup.
- Xem delombok output nếu phù hợp.
- So sánh method bytecode và annotation/source metadata.
- Không sửa generated class trực tiếp; sửa source annotation/config rồi rebuild.

### 14.3. Generated source stale

Nếu đổi schema/template/annotation nhưng generated source không được tạo lại, bytecode mới có thể vẫn chứa method cũ. Kiểm tra task dependency và input tracking, không chỉ timestamp của file Java viết tay.

### 14.4. Khi nào loại generated code khỏi scan?

Có thể loại một số generated source nếu:
- Code được tạo hoàn toàn từ input đã kiểm tra.
- Rule chỉ áp dụng cho code do developer sở hữu.
- Kết quả trên generated code gây nhiễu không hành động được.

Nhưng phải ghi rõ exclusion và vẫn đánh giá rủi ro ở generator/template/input. Generated code không mặc nhiên an toàn; một generator lỗi có thể lặp lại lỗi trên mọi module.

## 15. Obfuscation, shading và source archive

### 15.1. Obfuscation

Nếu artifact đã obfuscate:
- Class/method name có thể không còn giống source.
- Control flow có thể bị biến đổi.
- Line mapping có thể cần mapping file.
- Decompiler output không phải source gốc.

Không dùng line number từ class obfuscated để sửa source trước khi giải mã mapping đúng release.

### 15.2. Shading/relocation

Shading có thể đổi package/class name trong JAR đóng gói. Analyzer chạy trước shading và analyzer chạy trên shaded artifact có thể tạo findings với FQN khác nhau. Xác định mục tiêu là kiểm tra code team viết hay artifact cuối cùng.

### 15.3. Source archive không đảm bảo khớp class

JAR có thể chứa source JAR riêng hoặc source attachment trong IDE. Source archive có thể thuộc version khác với binary JAR. Khi mở source từ IDE, hãy xác minh version và checksum, không chỉ tên artifact.

### 15.4. Decompiler chỉ là phương tiện quan sát

Decompiler tái dựng cấu trúc Java từ bytecode, có thể tạo tên biến giả, đổi cấu trúc loop/condition hoặc không khôi phục annotation/comment. Dùng decompiler để hiểu bytecode, không coi output của nó là source gốc hoặc bằng chứng chính xác về intent.

## 16. Stack trace và vị trí runtime cũng có thể bị lệch

Stack trace Java thường dùng metadata line number trong class file. Vì vậy, source và bytecode lệch nhau cũng ảnh hưởng debug runtime.

Các nguyên nhân:
- Deploy artifact từ commit khác source checkout.
- Class bị instrument/obfuscate.
- Không có line table.
- Source attachment của IDE sai version.
- Nhiều JAR chứa cùng class và runtime nạp nhầm bản.
- Container image chứa JAR cũ dù CI build mới.

### 16.1. Xác minh artifact đang chạy

Lưu:
- Image digest hoặc artifact checksum.
- Build revision.
- JAR name/version.
- JDK runtime.
- Dependency list.
- Build metadata trong manifest nếu có.
- Mapping file nếu obfuscation được dùng.

Không dùng git HEAD hiện tại để suy ra artifact đang chạy production được build từ revision ấy.

### 16.2. Kiểm tra class loading khi cần

Trong môi trường debug được phép, có thể bật class loading log theo phiên bản JDK hoặc dùng công cụ quan sát classloader để xác định nguồn class. Cú pháp logging thay đổi theo JDK; đọc tài liệu đúng version trước khi dùng trong production.

Không bật verbose class loading lâu dài ở hệ thống có lưu lượng lớn nếu chưa đánh giá dung lượng log và chi phí vận hành.

## 17. Kiểm tra classpath và thứ tự resolution

Một source root đúng nhưng classpath sai vẫn có thể làm analyzer hiểu sai symbol.

### 17.1. Classpath có class cùng tên

Ví dụ hai thư viện chứa com.example.util.Strings. Nếu analyzer chọn bản khác với compiler, overload và method summary có thể không khớp.

### 17.2. Compile classpath và runtime classpath

Hai classpath có thể khác nhau:
- Compile dependency có thể không được đóng gói runtime.
- Runtime dependency có thể đến từ container/application server.
- Test classpath có thể chứa mock hoặc test fixture.
- Annotation processor có path riêng.

Rule cần phân tích theo mục tiêu cụ thể: source compilation, test, runtime behavior hay artifact đóng gói.

### 17.3. Kiểm tra dependency mediation

Maven và Gradle có cơ chế chọn version khi nhiều dependency yêu cầu các version khác nhau. Xem kết quả resolve thực tế thay vì đọc riêng từng khai báo trong POM/build script.

### 17.4. Đừng tự thêm toàn bộ JAR vào classpath

Thêm tất cả JAR tìm thấy trong thư mục libs có thể tạo duplicate class và khiến resolution không xác định theo ý muốn. Dùng classpath đã được build tool resolve và ghi lại chính xác.

## 18. Khi source và bytecode không thể ánh xạ một-một

Một số transformation khiến việc ánh xạ vị trí vốn dĩ không chính xác tuyệt đối:

- Lambda được biên dịch thành synthetic method hoặc invokedynamic.
- Inner/anonymous class có class file riêng.
- Bridge method được tạo do generic/covariant override.
- Switch expression, string concatenation hoặc pattern matching được hạ thành bytecode.
- Compiler tạo accessor hoặc helper synthetic.
- Aspect weaving hoặc instrumentation chèn instruction.
- Compiler optimization làm thay đổi cấu trúc nội bộ nhưng giữ semantics.

### 18.1. Synthetic và bridge method

Compiler có thể tạo method không được viết trực tiếp trong source để thực hiện generic bridge hoặc access semantics. Analyzer có thể báo ở method synthetic; developer cần truy về declaration/override liên quan.

Kiểm tra flags/metadata của method bằng javap -v. Không giả định mọi method hiển thị trong class file đều có một khai báo cùng tên trong source.

### 18.2. Lambda và method reference

Lambda có thể được biểu diễn bằng invokedynamic và bootstrap metadata, không nhất thiết là anonymous class theo cách compiler cũ. Analyzer cần hiểu bytecode pattern phù hợp class version. Nếu report trỏ tới synthetic method, tìm lambda expression trong source bằng line table và class metadata.

### 18.3. Switch và string concatenation

Cấu trúc bytecode cho switch hoặc string concatenation có thể khác nhau giữa Java versions/compiler versions. Một analyzer dựa trên pattern bytecode cụ thể có thể cần cập nhật để nhận diện class file mới. Trước khi sửa source, xác minh tool support và class version.

## 19. Quy trình chẩn đoán từng bước

Khi finding không khớp source, thực hiện theo thứ tự để tránh thay nhiều biến cùng lúc.

### Bước 1 — Ghi lại trạng thái ban đầu

Lưu:
- Finding ID, rule ID, path, line, message.
- Commit, branch và trạng thái working tree.
- Tool/analyzer version và profile.
- Build command, JDK, module.
- Report đầy đủ và analysis status.

Không suppress hoặc xóa output trước khi có bản lưu.

### Bước 2 — Xác định loại analyzer và input

Trả lời:
- Source, bytecode hay mixed?
- Input directory/JAR nào?
- Classpath đến từ đâu?
- Analyzer có tự compile không?
- Có generated source/obfuscation không?

### Bước 3 — Kiểm tra đúng source root

- Path trong report có trỏ đúng module không?
- Có file cùng tên ở source set khác không?
- IDE mở file từ working tree hay source attachment của dependency?
- File có được generated hoặc transformed không?

### Bước 4 — Kiểm tra class output

- Xác định class file tương ứng.
- Dùng javap -c -l -p.
- Xem line table, descriptor và bytecode tại vị trí nghi ngờ.
- Kiểm tra class version và source metadata.
- Xác định classpath có duplicate FQN không.

### Bước 5 — Clean build có kiểm soát

- Chạy đúng build tool/JDK được khai báo.
- Build đúng module và dependency upstream.
- Xác nhận generated source được tái tạo.
- Xác nhận output analyzer đọc là output vừa tạo.
- Không dùng cache/artifact không rõ nguồn.

### Bước 6 — Chạy lại analyzer trên cùng snapshot

Dùng cùng:
- Source revision.
- Class artifacts.
- Dependency graph.
- Analyzer version.
- Rule profile.
- Analysis options.

Nếu kết quả thay đổi, so sánh input hash và logs để tìm nguyên nhân.

### Bước 7 — Nếu vẫn còn finding, kiểm tra semantics

- Rule có đúng thuộc tính cần xét?
- Nullness contract có đầy đủ?
- Exceptional CFG có được tính?
- Source/sink model có đúng?
- Call graph có bỏ qua reflection/framework entrypoint?
- Có sanitizer/guard hoặc alias nào analyzer chưa hiểu?
- Finding là may-path hay definite-path?

### Bước 8 — Kết luận và lưu evidence

Chọn một trạng thái:
- Stale artifact.
- Wrong classpath/version.
- Source mapping/debug metadata issue.
- Generated/obfuscated mapping issue.
- Analyzer limitation/unsupported bytecode.
- Rule/model false positive.
- Confirmed finding.
- Inconclusive/incomplete.

Chỉ khi có bằng chứng mới gắn nhãn false positive hoặc fixed.

## 20. Các lệnh chẩn đoán tham khảo

Các lệnh dưới đây là ví dụ; điều chỉnh path, module và tool version theo dự án.

### 20.1. Kiểm tra JDK

```bash
java -version
javac -version
```

Nếu Maven/Gradle dùng toolchain riêng, kết quả trên PATH không đủ; xem build log/toolchain configuration.

### 20.2. Kiểm tra class metadata và line table

```bash
javap -classpath target/classes -v -l com.example.Service
```

Tìm SourceFile, LineNumberTable, SourceDebugExtension, major version và method attributes.

### 20.3. Kiểm tra bytecode method

```bash
javap -classpath target/classes -c -p com.example.Service
```

Đối chiếu branch và invocation tại vùng analyzer báo.

### 20.4. Build Maven module cùng dependency

```bash
mvn -B -ntp -pl orders -am clean verify
```

Kiểm tra project selector đúng với cấu trúc reactor và profile đang dùng.

### 20.5. Xem dependency tree

```bash
mvn -pl orders dependency:tree
```

Xác định version thực tế, conflict và dependency transitives.

### 20.6. Gradle dependency insight

```bash
./gradlew :orders:dependencyInsight --dependency orders-api --configuration compileClasspath
```

Đổi configuration nếu analyzer cần runtime/test classpath.

### 20.7. Xem JAR có chứa class không

```bash
jar tf libs/orders-api.jar
```

Để kiểm tra duplicate class, so sánh nhiều JAR và classpath resolution; lệnh liệt kê một JAR riêng không chứng minh nó là bản JVM/analyzer chọn.

## 21. Những lỗi khắc phục dễ làm tình hình tệ hơn

| Cách xử lý vội | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Suppress finding vì dòng báo sai | Che một lỗi có thể vẫn thật | Xác minh bytecode và source mapping trước |
| Chỉ rebuild class đang sửa | Dependency upstream vẫn cũ | Build đúng module và dependency graph |
| Xóa mọi thư mục cache | Mất bằng chứng, tốn thời gian, ảnh hưởng dự án khác | Xác định output stale và xử lý có phạm vi |
| Nâng JDK nhưng giữ analyzer cũ | Parser có thể không hỗ trợ class version mới | Kiểm tra compatibility matrix/version |
| Thêm tất cả JAR vào classpath | Tạo duplicate classes và resolution khác | Dùng classpath build tool đã resolve |
| Mở decompiler rồi sửa theo output | Decompiler không tái tạo source gốc | Dùng source revision và bytecode làm evidence |
| Loại toàn bộ generated code | Có thể bỏ qua lỗi generator/input | Xác định generator, scope và rủi ro |
| Chạy analyzer trên artifact sau obfuscation mà không mapping | Tên/vị trí không còn tương ứng source | Dùng artifact trước transform hoặc mapping đúng release |
| Coi clean build luôn là bằng chứng đầy đủ | Cache/custom output vẫn có thể lệch | Kiểm tra output thực tế và hash |
| Kết luận FP khi không có line number | Thiếu metadata không làm finding sai | Xác minh path/bytecode và ghi location uncertain |

## 22. Bằng chứng cần giữ để tránh tái diễn

Một báo cáo điều tra tốt nên ghi:

```text
INCIDENT_OR_FINDING_ID:
REPOSITORY_AND_MODULE:
SOURCE_REVISION:
WORKING_TREE_STATE:
SOURCE_FILE_AND_HASH:
BUILD_COMMAND_AND_PROFILE:
JDK_AND_COMPILER_VERSION:
LANGUAGE_AND_RELEASE_LEVEL:
ANALYZER_NAME_AND_VERSION:
RULE_PROFILE:
ANALYZER_INPUT_MODE:
CLASS_OUTPUT_OR_JAR:
CLASS_HASH_AND_MAJOR_VERSION:
DEBUG_ATTRIBUTES_PRESENT:
CLASSPATH_OR_DEPENDENCY_REPORT:
GENERATED_SOURCE_OR_TRANSFORM:
FINDING_BEFORE:
FINDING_AFTER_CLEAN_BUILD:
ROOT_CAUSE:
REMEDIATION:
REGRESSION_CHECK:
LIMITATIONS:
OWNER:
```

Không điền hash hoặc revision theo phỏng đoán. Nếu không lưu được artifact, ghi rõ bằng chứng nào thiếu và vì sao.

### 22.1. Artifact provenance

Nếu có thể, gắn metadata build vào artifact:
- Commit/revision.
- Build ID.
- JDK/compiler.
- Build profile.
- Toolchain version.
- Dependency lock/resolution record.
- Build timestamp và artifact checksum.

Một manifest/provenance record giúp xác định class file được tạo từ build nào. Không ghi secret hoặc thông tin nhạy cảm vào metadata công khai của artifact.

### 22.2. Lưu report và input snapshot

Khi cần tái lập một finding khó:
- Lưu report nguyên bản.
- Lưu analyzer config/rule profile.
- Lưu class artifact hoặc JAR tương ứng theo chính sách lưu trữ.
- Lưu source revision.
- Lưu dependency graph và build logs.
- Ghi tool version.

Điều này giúp nhóm khác tái hiện mà không cần đoán source/classpath cũ.

## 23. Bài tập thực hành có lời giải

### Bài 1 — Source đã có null guard nhưng analyzer vẫn báo

Source hiện tại có if value == null return ..., nhưng bytecode report cho thấy đường tới String.length() không có nhánh guard.

**Yêu cầu:** nêu ba kiểm tra đầu tiên.

**Gợi ý đáp án:** xác định analyzer đọc class nào; dùng javap -c -l trên output đúng module; kiểm tra class timestamp/hash/revision và clean rebuild. Nếu bytecode sau clean build có guard mà finding còn, chuyển sang kiểm tra dataflow/model.

### Bài 2 — Finding trỏ sai dòng sau khi thêm comment

Một developer thêm 20 dòng comment đầu file. Finding bytecode vẫn trỏ line cũ.

**Yêu cầu:** nguyên nhân có thể là gì?

**Gợi ý đáp án:** class file chưa được compile lại từ source mới, nên LineNumberTable vẫn chứa line number cũ. Rebuild đúng module và xác nhận mapping; không suppress rule chỉ vì dòng lệch.

### Bài 3 — Method được báo không tồn tại trong source

Report nhắc một method getCode() nhưng source hiện tại không khai báo.

**Yêu cầu:** liệt kê khả năng.

**Gợi ý đáp án:** method được sinh bởi Lombok/annotation processor, class file cũ, method bridge/synthetic, source attachment sai version hoặc analyzer đọc dependency JAR khác. Kiểm tra javap -p -v, generated source, classpath và artifact provenance.

### Bài 4 — Local pass, CI fail với unsupported class version

Local compile bằng JDK 17, CI compile bằng JDK 21; analyzer trên CI không đọc được class.

**Yêu cầu:** hướng khắc phục.

**Gợi ý đáp án:** xác minh class major version và analyzer support. Nâng analyzer hoặc thống nhất toolchain/target phù hợp yêu cầu runtime. Không đổi source code để né parser error.

### Bài 5 — Finding xuất hiện sau khi xóa class cũ

Một source class đã bị xóa nhưng analyzer vẫn báo finding trong class tương ứng.

**Yêu cầu:** điều tra đâu?

**Gợi ý đáp án:** kiểm tra output directory có stale .class, custom copy task, build cache và classpath. Clean output đúng phạm vi, rebuild, liệt kê class inventory và xác nhận analyzer đọc artifact mới.

### Bài 6 — Dependency tree đúng nhưng analyzer resolve sai API

Maven dependency tree cho thấy version mới, nhưng finding nhắc method chỉ có ở version cũ.

**Yêu cầu:** tại sao dependency tree chưa đủ?

**Gợi ý đáp án:** analyzer có thể dùng classpath riêng, IDE model, local output hoặc một JAR khác. Kiểm tra plugin debug log, classpath argument, duplicate FQN và thứ tự resolution.

### Bài 7 — Không có line number table

javap -l không hiển thị LineNumberTable.

**Yêu cầu:** kết luận gì và làm gì tiếp?

**Gợi ý đáp án:** class có thể được compile không có line debug info. Finding có thể vẫn đúng nhưng location không xác định. Kiểm tra compiler debug flags, build config và nhu cầu tái build với line info; không coi việc thiếu dòng là false positive.

### Bài 8 — Lombok getter bị báo

Analyzer bytecode báo getter mà source không có.

**Yêu cầu:** cần xác minh gì?

**Gợi ý đáp án:** xác định Lombok và annotation processor version, delombok/generated output nếu phù hợp, javap trên class và source mapping. Sửa source annotation/config, không chỉnh class generated trực tiếp.

### Bài 9 — Finding trên class obfuscated

Class trong artifact có tên ngắn như a.b.c, còn source là OrderService.

**Yêu cầu:** cần file gì để ánh xạ?

**Gợi ý đáp án:** mapping file đúng với chính artifact/release và công cụ hỗ trợ format đó. Kiểm tra hash/version; mapping từ build khác không đáng tin.

### Bài 10 — Clean build khác incremental build

Cùng commit, incremental build có 12 findings, clean build có 7.

**Yêu cầu:** kết luận ban đầu hợp lý là gì?

**Gợi ý đáp án:** có dấu hiệu output/cache/task input không đồng bộ. So sánh class inventory/hash, generated source, compiler args và analyzer inputs; chưa được kết luận 5 finding còn lại là false positive.

### Bài 11 — Finding đúng dòng nhưng sai kết luận?

Analyzer chỉ đúng dòng input.trim(), source có null guard cho object cha.

**Yêu cầu:** vì sao guard có thể chưa đủ?

**Gợi ý đáp án:** guard chỉ chứng minh object cha non-null. name() có thể trả null; cần xem contract return và dataflow của giá trị trả về. Vị trí đúng không đồng nghĩa finding sai.

### Bài 12 — Analyzer chạy trên class sau instrumentation

Report nhắc instruction không tồn tại trong source.

**Yêu cầu:** xác định mục tiêu phân tích trước khi sửa gì?

**Gợi ý đáp án:** analyzer đang đọc class trước hay sau instrumentation/weaving. Nếu muốn kiểm tra code team viết, phân tích pre-transform class; nếu muốn kiểm tra artifact cuối, giữ post-transform nhưng cần mapping và hiểu synthetic instructions.

### Bài 13 — Hai JAR cùng chứa class FQN

Classpath có hai version của Order.class.

**Yêu cầu:** tại sao có thể làm kết quả không ổn định?

**Gợi ý đáp án:** compiler, analyzer và runtime có thể resolve khác bản theo thứ tự classpath/module loader. Xác định dependency được chọn và loại bỏ version conflict/duplicate theo build policy.

### Bài 14 — Có nên suppress finding khi line mapping không chắc?

**Yêu cầu:** đưa ra quy trình.

**Gợi ý đáp án:** lưu finding; xác định input source/bytecode; kiểm tra line metadata và classpath; tái lập clean build; đánh giá semantic path; chỉ suppress nếu có bằng chứng false positive hoặc exception policy rõ. Nếu chưa đủ dữ liệu, ghi inconclusive.

## 24. Checklist chẩn đoán source/bytecode mismatch

- [ ] Ghi finding ID, rule, path, line, commit và tool version.
- [ ] Xác định analyzer đọc source, bytecode hay cả hai.
- [ ] Xác định đúng source root và class output/JAR.
- [ ] Xác nhận source và bytecode thuộc cùng revision/build.
- [ ] Kiểm tra working tree và generated inputs.
- [ ] Dùng javap -c -l -p kiểm tra instruction và line table.
- [ ] Dùng javap -v xem source/debug attributes và class major version.
- [ ] Xác định classpath analyzer thực tế dùng.
- [ ] Kiểm tra duplicate FQN và dependency version conflict.
- [ ] Kiểm tra Java/JDK/compiler/toolchain và release level.
- [ ] Kiểm tra annotation processor, Lombok và generated source.
- [ ] Kiểm tra obfuscation, shading, instrumentation và mapping file.
- [ ] So sánh incremental build với clean build có kiểm soát.
- [ ] Xác nhận scanner hoàn tất và không bỏ module/class.
- [ ] Tách line mapping issue khỏi semantic/dataflow issue.
- [ ] Không suppress trước khi có bằng chứng.
- [ ] Lưu report, artifact hash, config và dependency evidence.
- [ ] Re-run analyzer trên cùng snapshot sau khi sửa nguyên nhân.

## 25. Tổng kết

1. **Finding không khớp source có thể do source/class không cùng revision**, không nhất thiết do rule phân tích sai.
2. **Source analyzer và bytecode analyzer nhìn các biểu diễn khác nhau.** Một số công cụ kết hợp cả hai nên cần đồng bộ source, class và classpath.
3. **LineNumberTable chỉ ánh xạ bytecode offset tới số dòng**, không phải bản đồ một-một cho từng biểu thức. Thiếu debug info làm location kém chính xác nhưng không tự phủ định finding.
4. **Stale class, incremental output, generated source và classpath trùng version** có thể tạo kết luận dựa trên một chương trình khác với source đang mở.
5. **Java/JDK/compiler version phải tương thích với analyzer.** Kiểm tra class major version và toolchain thực tế, không chỉ version trên PATH.
6. **Obfuscation, shading và instrumentation** có thể đổi tên, cấu trúc và vị trí; cần artifact/mapping đúng release.
7. **javap là công cụ quan trọng để xác minh class thực tế**: bytecode, descriptor, line table, source metadata và class version.
8. **Clean build là bước cô lập hữu ích nhưng chưa phải bằng chứng duy nhất.** Phải xác nhận đúng output và dependency mà analyzer đọc.
9. **Tách sai vị trí khỏi sai ngữ nghĩa.** Sau khi mapping đúng, vẫn cần kiểm tra CFG, dataflow, nullness contract, source/sink và giới hạn analyzer.
10. **Chỉ kết luận false positive khi có bằng chứng.** Nếu source/classpath hoặc analysis chưa hoàn tất, ghi incomplete/inconclusive và tái lập trước khi suppress.

Khi một finding trỏ tới dòng không khớp hoặc mô tả một method không còn tồn tại, hãy hỏi: **“Analyzer đang đọc chính xác source, class file và dependency nào; chúng được tạo từ revision và toolchain nào; vị trí được ánh xạ qua metadata gì?”**. Xác định được chuỗi đầu vào đó là bước quan trọng nhất để khắc phục kết luận sai mà không vô tình che một lỗi thật.
