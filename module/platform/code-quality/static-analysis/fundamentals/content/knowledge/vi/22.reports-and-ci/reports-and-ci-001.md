# Đặt phân tích vào IDE, quá trình build và pipeline CI

Một công cụ phân tích tĩnh Java chỉ có ích khi **cảnh báo đến đúng người, vào đúng thời điểm, với đúng ngữ cảnh**. Nếu lỗi được phát hiện ngay trong IDE nhưng không xuất hiện ở CI, nhóm có thể hợp nhất mã không đạt chính sách. Nếu CI chạy một bộ rule nghiêm ngặt nhưng mất quá lâu, lập trình viên có thể tìm cách tắt bước kiểm tra. Nếu pipeline báo `SUCCESS` trong khi không phân tích tệp nào, dashboard xanh nhưng không có bằng chứng chất lượng.

Trong chương **Báo cáo và CI** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, bài **“Đặt phân tích vào IDE, quá trình build và pipeline CI”** giải thích cách biến kiến thức về phân tích tĩnh mã nguồn/bytecode, luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng, quy tắc lỗi và nguy cơ bảo mật thành một quy trình phát hiện–xác minh–khắc phục có thể lặp lại. Trọng tâm là hệ sinh thái Java, nhưng nguyên tắc thiết kế cũng áp dụng cho các ngôn ngữ khác.

**Điểm mấu chốt:** ba môi trường **IDE, build và CI** không phải ba tên gọi cho cùng một thao tác. Chúng có người dùng, thời điểm, phạm vi và mức bảo đảm khác nhau. Phối hợp đúng nghĩa là **dùng cùng chính sách cốt lõi**, phân chia độ sâu theo chi phí, **ghi rõ nguồn dữ liệu và phần mã đã kiểm tra**, đồng thời không đánh đồng “không thấy cảnh báo” với “chương trình an toàn”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt giá trị của **kiểm tra tương tác trong IDE**, **kiểm tra tái hiện được trong build**, và **quality gate tại CI**.
2. Biết khi nào quy tắc chỉ cần source/AST, khi nào cần compiler/type resolution, khi nào cần compiled bytecode và khi nào cần phân tích liên thủ tục.
3. Phác thảo cấu hình Gradle/Maven đưa các công cụ như Checkstyle, PMD, SpotBugs và Error Prone vào quy trình **đúng điểm tích hợp**.
4. Mô tả thứ tự build, test, source analysis, bytecode analysis, security scan, tổng hợp kết quả và xuất báo cáo.
5. Đọc **finding** với rule ID, vị trí, severity, confidence, đường dữ liệu, phiên bản và phạm vi; hiểu mục đích của các định dạng báo cáo như XML, HTML, JSON và SARIF.
6. Chọn điều kiện **pass/fail** dựa trên mức độ rủi ro, độ tin cậy, code mới và ngoại lệ có chứng cứ.
7. Giải thích vì sao baseline, suppression, timeout, classpath thiếu hoặc bước bị skip có thể tạo kết quả CI gây hiểu nhầm.
8. Đưa ra kế hoạch triển khai từng giai đoạn cho một dự án Java có source cũ, test, mã sinh và nhiều module.

## 2. Ba vị trí triển khai trả lời ba câu hỏi khác nhau

| Vị trí | Người dùng chính | Câu hỏi được trả lời | Tốc độ mong muốn | Phạm vi thông thường |
| --- | --- | --- | --- | --- |
| **IDE** | Người đang viết code | “Dòng tôi vừa sửa có vấn đề gì?” | Giây hoặc nhanh hơn, tùy công cụ | File/module đang mở, phân tích gia tăng |
| **Build local** | Người phát triển trước khi commit/PR | “Mã và các kiểm tra đã cấu hình có chạy nhất quán trên bản hiện tại không?” | Chấp nhận lâu hơn IDE | Source set/module, compile/test, nhiều rule |
| **CI** | Nhóm review/maintainer và hệ thống merge/release | “Commit/PR này có vượt các điều kiện chất lượng được phê duyệt không?” | Cân bằng chi phí với độ tin cậy và lịch hợp nhất | Artifact, dependency, module, code mới, báo cáo lưu lại |

Không phải mọi công cụ phân tích tĩnh đều có plugin IDE. Không phải mọi rule chạy ở IDE có thể chạy đúng nếu chưa tải đủ classpath. Ngược lại, một rule AST đơn giản không cần chờ build toàn bộ để báo dấu `;` thừa hoặc tên method không đúng quy ước.

### Ví dụ: cảnh báo đến ở ba thời điểm

```java
final class InvoiceMath {
    static int average(int total, int count) {
        return total / count;
    }
}
```

- **IDE:** có thể gợi ý rủi ro chia cho zero nếu engine có kiểm tra thích hợp, hoặc chỉ hiển thị thông tin cú pháp/kiểu. Không phải mọi IDE mặc định phát hiện trường hợp này.
- **Build:** compiler xác nhận code hợp lệ, test có thể chạy `average(10, 0)`, và static analyzer có thể tìm mẫu chia cho zero tùy mức phân tích. **Biên dịch thành công không có nghĩa an toàn.**
- **CI:** chính sách có thể buộc review hoặc fail khi một lỗi runtime có độ tin cậy cao xuất hiện trên code mới, đồng thời lưu report và phiên bản rule đã sử dụng.

Đây không phải ba phép chứng minh độc lập. Cùng một vấn đề có thể xuất hiện trong nhiều báo cáo; hệ thống tổng hợp phải **tránh tính một lỗi thành nhiều lỗi khác nhau nếu chúng nói về cùng một vị trí và thuộc tính**, nhưng không gộp bừa hai lỗi cùng dòng.

## 3. Phân biệt nguồn đầu vào của từng công cụ

Một pipeline Java có thể bao gồm nhiều cơ chế khác nhau:

| Lớp kiểm tra | Dữ liệu đầu vào chủ yếu | Phát hiện thích hợp | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Formatter** | Văn bản nguồn | Dấu cách, indent, ngắt dòng | Thường **sửa cách trình bày**; không thay thế semantic analysis |
| **Checkstyle** | Source và cấu trúc cú pháp/token | Naming, imports, braces, Javadoc, layout, một số metric cấu trúc | Rule phụ thuộc cấu hình; không phải engine chứng minh nullness/SQL injection |
| **PMD / source rule engine** | Source AST, một số rule có mức thông tin ngữ nghĩa tùy engine/phiên bản | Mẫu code, vấn đề bảo trì, rule custom | Phải đọc chính xác rule/phiên bản và điều kiện cần classpath |
| **Java compiler / compiler plugin** | Source, symbol table, type checking | Lỗi biên dịch, cảnh báo compiler, bug pattern khi plugin tương ứng được bật | Chạy trong hoặc gắn vào vòng biên dịch; phụ thuộc JDK/config |
| **SpotBugs và bộ phân tích bytecode** | File `.class`, classpath, metadata liên quan | Những mẫu lỗi Java bytecode hỗ trợ | Cần **compile trước**; kết quả phụ thuộc artifact và thư viện |
| **SAST/data-flow/taint engine** | Source hoặc bytecode, CFG/call graph, thư viện và model framework | Nullness, tài nguyên, injection, luồng dữ liệu rủi ro | Độ chính xác tùy entrypoint, summaries, alias, path sensitivity |
| **Dependency scanner** | Danh sách dependency/artifact/metadata | Dependency có phiên bản hoặc điều kiện rủi ro đã biết | Không thay thế việc phân tích logic source |
| **Test runner/coverage** | Chương trình và bộ test thực thi | Hành vi được chạy với input cụ thể | Kết quả động; không tự chứng minh thuộc tính cho mọi input |

Danh sách trên là **nhóm khả năng**, không tuyên bố một công cụ cụ thể luôn làm hết mọi việc trong cột của nó. Cần kiểm tra rule set, phiên bản, API và quyền truy cập dữ liệu của engine thực tế.

### Nguyên tắc chọn điểm chạy theo dữ liệu cần thiết

- Chỉ cần **token/AST**: có thể kiểm tra sớm trên source, kể cả trước biên dịch.
- Cần **kiểu và symbol chính xác**: phải có front-end/IDE project model hoặc compiler biết source level, dependency, generated declarations.
- Cần **bytecode**: chạy sau bước compile, bảo đảm quét đúng `.class` và các class liên quan.
- Cần **call graph/source–sink**: thường tốn tài nguyên; có thể chọn scan sâu ở CI hoặc lịch kiểm tra riêng, miễn rủi ro trọng yếu vẫn được quản lý.
- Cần **hành vi runtime**: thêm test/replay để xác minh, không xem phân tích tĩnh là thay thế hoàn toàn.

## 4. Luồng tổng thể: từ thao tác gõ phím tới quyết định merge

```mermaid
flowchart TD
    A["Developer sửa Java trong IDE"] --> B["IDE diagnostics / quick local checks"]
    B --> C["Local build: compile + unit tests"]
    C --> D["Static checks: source / compiler / bytecode"]
    D --> E["Commit và pull request"]
    E --> F["CI checkout + cố định JDK/dependencies"]
    F --> G["Build/test/analysis trên đúng artifact"]
    G --> H["Thu kết quả + chuẩn hóa báo cáo"]
    H --> I{"Phạm vi quét đủ và policy gate đạt?"}
    I -->|Không| J["Fail hoặc require review; lưu bằng chứng"]
    I -->|Có| K["Pass quality gate; tiếp tục review/release"]
    J --> L["Triage: fix code, improve model, waiver có chứng cứ"]
    L --> A
```

Sơ đồ mô tả **thứ tự phụ thuộc**, không bắt buộc mọi công cụ chạy tuần tự. Một số tác vụ source lint và unit test có thể chạy song song; bytecode analyzer phải đợi artifact đã compile; aggregator phải đợi các report cần thiết hoàn tất.

Mọi quyết định **pass/fail** nên dựa trên hai lớp điều kiện:

1. **Scan validity:** công cụ đã chạy thành công trên đúng nguồn/artifact, đủ module, đủ rule, không bị skip hoặc timeout vô tình?
2. **Finding policy:** trong kết quả hợp lệ, phát hiện nào vượt ngưỡng chất lượng/rủi ro cần xử lý?

Nếu bước một chưa đạt, kết luận đúng có thể là **INCOMPLETE/UNKNOWN**, không phải “0 vấn đề”.

## 5. Thiết kế vòng phản hồi IDE

IDE là nơi cảnh báo tác động trực tiếp đến quyết định tiếp theo của lập trình viên. Người dùng cần một thông điệp **ngắn nhưng có ích**: vị trí, tên rule, giải thích, bằng chứng tối thiểu, đường sửa.

Ví dụ:

```java
String expected = new String("READY");
String actual = new String("READY");

if (expected == actual) {
    System.out.println("Matching content");
}
```

Rule kiểu-aware có thể cảnh báo rằng `String` dùng `==` để so **reference identity** thay vì nội dung. Nếu mục tiêu là so nội dung, có thể dùng `expected.equals(actual)` hoặc `Objects.equals(expected, actual)` tùy hợp đồng nullness.

**Không tự động sửa mọi `==` trên reference.** So identity có thể là chủ ý; null semantics của `a.equals(b)` và `a == b` không giống nhau.

### Những tiêu chí giúp IDE bớt gây nhiễu

1. **Ưu tiên cảnh báo có bằng chứng cục bộ mạnh.** Chẳng hạn `if (ready);` có thân rỗng rõ ràng.
2. **Không tô đỏ cả màn hình vì một dependency chưa resolve.** Nếu project model thiếu, cần thông báo giới hạn.
3. **Phân nhóm lỗi biên dịch, vấn đề chạy thật, style và metric.** Không dùng cùng ngôn từ “Critical bug” cho tên biến.
4. **Không buộc người dùng chờ phân tích toàn chương trình ở mỗi lần gõ.** Chia nhanh/chậm, debounce hoặc phân tích theo sự kiện hỗ trợ của IDE.
5. **Đặt diagnostics tại nơi sửa được.** Một trace source–sink dài có thể hiển thị sink và liên kết về source, thay vì ẩn các bước luồng dữ liệu.
6. **Quick fix cần bảo toàn hợp đồng.** Không đổi behavior một cách mù quáng, đặc biệt với null, exception, API public và security.
7. **Cùng rule ID với build/CI khi có thể.** Khác biệt config phải được ghi, không giả định mọi bản IDE plugin dùng chính xác cùng engine.

### “IDE không báo” là bằng chứng yếu

IDE có thể chỉ phân tích file đang mở, không tải xong module, không dùng classpath của CI hoặc không chạy rule tốn kém. Không có warning ở IDE **không đủ kết luận** analyzer chuyên sâu ở CI sẽ không báo.

## 6. Local build: nguồn sự thật có thể tái hiện

Build tạo một điểm kiểm tra **rộng hơn và nhất quán hơn** IDE. Tuy nhiên, phải biết cái gì thực sự chạy khi gọi tác vụ.

Mục tiêu của một cấu hình build tốt:

- **Cố định phiên bản** plugin, engine analyzer, Java toolchain và tập rule.
- Dùng **cùng cấu hình** ở local và CI hoặc ghi rõ ngoại lệ.
- Phân biệt **source tasks** và **bytecode tasks** để thứ tự đúng.
- Chọn đúng source sets: `main`, `test`, integration test, generated sources.
- Kết quả có **exit code rõ ràng**, không phụ thuộc vào việc người dùng nhìn một tệp HTML.
- Lưu report ở nơi có thể thu thập, với đường dẫn ổn định.
- Không coi việc một task bị skip là kết quả kiểm tra đạt, nếu việc quét là yêu cầu bắt buộc.

Mẫu build tiêu biểu:

```text
1. Xác định JDK và dependencies
2. Compile main + generated Java phù hợp
3. Compile tests
4. Chạy unit tests
5. Chạy source checks
6. Chạy bytecode checks trên đúng compiled classes
7. Tổng hợp report và đánh giá exit status
```

Các bước có thể được build tool sắp xếp theo dependency hoặc chạy song song khi hợp lệ. Ví dụ `checkstyleMain` thường không cần đợi class files, trong khi phân tích bytecode cần kết quả compile.

## 7. Ví dụ Gradle: gắn Checkstyle và PMD vào Java build

Một cấu hình **Groovy DSL minh họa** cho module Java có sẵn quy tắc riêng:

```groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
}

repositories {
    mavenCentral()
}

checkstyle {
    // Phải có property checkstyleVersion được pin trong build.
    toolVersion = providers.gradleProperty('checkstyleVersion').get()
    configFile = file('config/checkstyle/checkstyle.xml')
}

pmd {
    // Phải có property pmdVersion được pin trong build.
    toolVersion = providers.gradleProperty('pmdVersion').get()
    ruleSetFiles = files('config/pmd/ruleset.xml')
    ruleSets = []
}
```

Đoạn cấu hình giả định dự án đã có **các file XML đúng định dạng** và hai Gradle property chứa **phiên bản thực, tương thích**. Nó không tự tạo ra rule file hoặc chọn version cho dự án. Các thuộc tính/DSL có thể thay đổi theo phiên bản Gradle/PMD; kiểm tra tài liệu tương ứng khi triển khai.

Một số lệnh điển hình trên hệ Unix:

```bash
./gradlew --no-daemon checkstyleMain
./gradlew --no-daemon pmdMain
./gradlew --no-daemon test
./gradlew --no-daemon check
```

Trên Windows thường dùng `gradlew.bat` thay vì `./gradlew`. Với Gradle Java project và các plugin Checkstyle/PMD chính thức, task `check` thường được nối với các task kiểm tra liên quan; **phải kiểm tra task graph và log thật**. Không khẳng định một plugin bổ sung hoặc mọi source set đều đã được quét chỉ vì command `check` trả thành công.

### Vì sao nên dùng Gradle Wrapper?

`gradlew`/`gradlew.bat` giúp dùng **bản Gradle đã được dự án chọn**, giảm lệch giữa máy người viết và runner. Nhưng wrapper không tự cố định **JDK**, plugin analyzer, rule files hay network dependency. Muốn reproducibility, phải quản lý các yếu tố đó nữa.

### Cấu hình từng source set

Dự án có thể có:

```text
src/main/java       -> mã production
src/test/java       -> mã unit test
src/integrationTest  -> source set tích hợp, nếu build định nghĩa
build/generated     -> mã sinh, tùy tool và layout
```

Việc plugin quét source set nào phụ thuộc build script. Kiểm tra bằng output task và report, không suy đoán từ tên thư mục. Nếu test code được miễn một rule naming, đó là **ngoại lệ chính sách**; không có nghĩa mọi công cụ khác cũng phải bỏ qua test.

## 8. Checkstyle: kiểm tra quy ước, không phải chứng minh lỗi runtime

`Checkstyle` phù hợp các rule như:
- Tên class và method.
- Import và quy ước wildcard import.
- Dấu ngoặc nhọn, khoảng trắng, số ký tự mỗi dòng.
- Quy ước Javadoc.
- Một số cấu trúc/metric theo rule đã bật.

Một ví dụ XML nhỏ về **cấu trúc cấu hình**:

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <module name="LineLength">
        <property name="max" value="120"/>
    </module>
    <module name="TreeWalker">
        <module name="TypeName"/>
        <module name="MethodName"/>
        <module name="NeedBraces"/>
        <module name="AvoidStarImport"/>
    </module>
</module>
```

Đây là ví dụ định hướng; cần kiểm tra tương thích với phiên bản Checkstyle và chính sách nguồn thực. `LineLength` thuộc nhóm check cấp file, thường được đặt dưới `Checker`; các check cú pháp như `MethodName` và `NeedBraces` dùng AST dưới `TreeWalker`. Đặt sai module parent có thể làm cấu hình lỗi khởi tạo.

**Điều mà `Checkstyle PASS` có nghĩa:** những quy ước đã bật đạt theo scope và gate của lần chạy. Nó **không** chứng minh chương trình không có NPE, lỗi phân quyền, SQL injection hay lỗi concurrency.

## 9. PMD: rule nguồn có thể kiểm tra pattern và bảo trì

PMD có các rule dựa trên biểu diễn source và nhiều nhóm cảnh báo tùy phiên bản/ngôn ngữ. Khi dùng PMD trong build, cần trả lời:

1. **Ruleset nào đang bật?** Đừng mặc định mọi rule mặc định đều phù hợp ứng dụng.
2. **Java source level nào được hỗ trợ?** Code dùng cú pháp mới hơn engine có thể khiến parse thất bại hoặc bỏ qua file.
3. **Các rule có cần type resolution không?** Một số rule cần semantic information tốt hơn AST thuần.
4. **Rule custom có hoạt động với phiên bản hiện tại không?** API AST và rule framework có thể thay đổi theo bản nâng cấp.
5. **Severity của PMD mang ý nghĩa gì theo policy?** Mùi mã hoặc độ phức tạp cao khác lỗi runtime đã xác minh.

Ví dụ:

```java
final class OrderReport {
    void run(int amount) {
        if (amount > 0) {
            if (amount < 10) {
                if (amount % 2 == 0) {
                    System.out.println(amount);
                }
            }
        }
    }
}
```

Một rule về **nesting** hoặc **complexity** có thể báo đây là mã khó bảo trì theo ngưỡng nhóm, dù logic đơn giản vẫn có thể đúng với mọi `amount`. Không gắn nhãn “confirmed bug” chỉ vì một rule complexity có mức `High` trong báo cáo.

## 10. SpotBugs và kiểm tra trên bytecode: phải có đúng artifact

SpotBugs phân tích compiled Java bytecode để tìm các bug pattern mà engine hỗ trợ. Vì vậy, thứ tự phụ thuộc quan trọng là:

```text
Source + annotation processing
            │
            ▼
     Compiler tạo .class
            │
            ▼
  Bytecode analyzer + classpath
            │
            ▼
       Finding/report
```

Nếu CI không compile module bị thay đổi, tool có thể quét **class files cũ** hoặc bỏ sót class. Nếu dependency/classpath thiếu, khả năng suy luận về API cũng có thể giảm hoặc task báo lỗi.

### Tích hợp trong Gradle

Có plugin cộng đồng để chạy SpotBugs trên Gradle, nhưng plugin này **không phải plugin Java lõi**. Một snippet dùng `plugins { id 'com.github.spotbugs' version '...' }` chỉ có ý nghĩa nếu chọn phiên bản cụ thể tương thích với Gradle/JDK của dự án và bảo đảm plugin được áp cho đúng module. Sau đó cần xác minh:

- Những task cho `main`/`test` nào được tạo.
- Chúng có phụ thuộc compile tương ứng không.
- Chúng được nối vào `check` chưa hay phải thêm phụ thuộc theo chính sách.
- Report, severity threshold, exclusions và exit behavior.
- Classpath, generated bytecode và module thực sự được quét.

**Không nên đưa một plugin ID vào build rồi cho rằng toàn bộ báo cáo SpotBugs đã nằm trong `check`.** Hãy xem task graph và kết quả thử với một finding có chủ đích.

### Tương quan với source report

Bytecode có thể mang line-number/debug metadata để định vị phát hiện trong source, nhưng không phải mọi artifact đều còn đầy đủ vị trí gốc. Với mã được sinh hoặc compiler transformation, cần kiểm tra mapping trước khi hiển thị đường dẫn/tên method như bằng chứng chắc chắn.

## 11. Compiler plugins như Error Prone: tích hợp tại biên dịch

Một số rule được triển khai dưới dạng plugin vào `javac` hoặc compilation pipeline. Chúng có thể tận dụng:
- Cây cú pháp đang được compiler xử lý.
- Kiểu tĩnh, symbol và overload resolution.
- Các pattern dễ nhận diện tại compile time.
- Chính sách build fail khi phát hiện lỗi ở mức đã chọn.

Điều này khác chạy một bytecode scanner **sau biên dịch**. Nếu dự án muốn dùng Error Prone, cần cấu hình plugin/annotation processor hoặc integration tương ứng đúng với build tool/JDK. Đừng coi `javac` mặc định đã tự chạy mọi rule Error Prone.

### Chú ý annotation processing và mã sinh

Trong Java build, annotation processor có thể tạo source/class bổ sung. Một source checker chạy quá sớm có thể không thấy generated code; một compiler plugin có thể thấy những đơn vị biên dịch khác nhau tùy compiler/integration. Cần xác định **thứ tự** và **đúng tập source/class** mà công cụ nhận được.

Đừng bật cùng rule dưới hai plugin rồi đếm hai cảnh báo trùng như hai vấn đề độc lập mà không điều tra.

## 12. Maven: phân biệt goal tạo báo cáo và goal chặn build

Maven tổ chức build theo **lifecycle phases** và **plugin goals**. Một plugin có thể:
- Chạy khi người dùng gọi goal trực tiếp.
- Được cấu hình chạy tự động ở một phase.
- Chỉ tạo report khi gọi reporting goal.
- Báo violation nhưng không làm build thất bại nếu gate không được bật.

Ví dụ XML khái niệm cấu hình goal `check` ở phase `verify`:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-checkstyle-plugin</artifactId>
      <version>PIN_COMPATIBLE_VERSION</version>
      <executions>
        <execution>
          <id>verify-style</id>
          <phase>verify</phase>
          <goals>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

`PIN_COMPATIBLE_VERSION` là **placeholder**, phải thay bằng một phiên bản số hợp lệ và bổ sung cấu hình rule file nếu cần. Snippet không phải file Maven sẵn sàng đưa nguyên vẹn vào production.

Các lệnh thường thấy:

```bash
mvn -B verify
mvn -B checkstyle:check
```

Chỉ gọi `mvn verify` sẽ chạy Checkstyle ở phase đó **nếu goal đã được bind hoặc plugin lifecycle liên quan thực sự cấu hình**. Không mặc định mọi plugin khai báo trong `pom.xml` đều tự chạy ở `verify`.

### Mục tiêu báo cáo và quality gate khác nhau

Có tệp `target/site/...` chứa nhiều warning **không đồng nghĩa** CI đang fail. Ngược lại, một task plugin lỗi vì không tải được dependency khác với task chạy thành công và phát hiện một code violation. Cần đọc goal, plugin execution, exit code và log.

## 13. Xây pipeline CI tối thiểu nhưng có ý nghĩa

Một pipeline Java thường cần:

1. **Checkout chính xác commit/PR** được đánh giá.
2. Thiết lập **JDK và build tool** đã được dự án phê duyệt.
3. Khôi phục dependency/cache theo cơ chế được kiểm soát.
4. Compile/test theo task thực tế.
5. Chạy source/bytecode/security analyzers đã được chọn.
6. Thu report cùng metadata.
7. Xác định scan completeness rồi mới áp gate.
8. Hiển thị finding tại PR và lưu artifact phục vụ triage.

Ví dụ **GitHub Actions tham khảo**, giả định repository có Gradle Wrapper, Java 21 tương thích và task `check` đã được cấu hình với các plugin cần dùng:

```yaml
name: Java quality

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Setup JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Build, test and configured checks
        run: ./gradlew --no-daemon clean check
```

**Cần hiểu giới hạn của ví dụ:**
- Version action nêu trong snippet là một cách dùng mẫu, không phải tuyên bố đây là version mới nhất; môi trường bảo mật cao nên **pin action bằng SHA được duyệt**, theo chính sách.
- Runner và JDK phải phù hợp **build thực tế**, không phải dự án nào cũng dùng Java 21.
- `./gradlew clean check` không tự chạy một SAST ngoài build nếu pipeline chưa tích hợp task tương ứng.
- Nếu repository không có `gradlew`, source rule XML, plugin hoặc classpath thích hợp, job chưa đạt mục đích.
- Tác vụ `check` có thể chạy hoặc bỏ qua task tùy cấu hình; cần **xác minh danh sách task và report thực tế**.
- Nếu analyzer chạy riêng, thêm bước **riêng** sau dependencies/compile cần thiết, không tự tuyên bố `check` bao phủ nó.

### Vì sao cần tối thiểu hóa quyền?

Một CI job xử lý **mã của pull request có thể chưa đáng tin**, tải dependency và thực thi build script/plugin. Cấp quyền ghi repository hoặc quyền truy cập secrets không cần thiết làm tăng hậu quả khi job bị lạm dụng. Đặc biệt với pull request từ nguồn ngoài, cần tách rõ bước có quyền cao và bước chỉ đọc, không tự chạy mã PR trong ngữ cảnh có credentials nhạy cảm.

Đây là vấn đề **bảo vệ pipeline**, khác với quy tắc phân tích source, nhưng quyết định độ tin cậy của kết quả.

## 14. Một báo cáo CI “PASS” phải chứa những chứng cứ nào?

Xét báo cáo tưởng tượng:

```text
Java Static Analysis: SUCCESS
Findings shown: 0
```

Hai dòng đó **chưa đủ**. Có thể analyzer không quét file, dùng rule trống, fail-open sau timeout, hoặc toàn bộ warnings bị suppress.

Bản báo cáo tốt hơn nên cho biết:

```text
Commit: <actual commit hash>
Build artifact: <actual artifact identifier>
JDK: <selected version>
Analyzer: <tool and version>
Ruleset: <configuration version or hash>
Modules selected: api, service, worker
Modules actually scanned: api, service, worker
Source sets: main + test (where configured)
Compiled classes scanned: <actual count>
Task status: completed, not skipped
Skipped/failed modules: none
Timeout/budget: not exceeded
Findings before suppression: <count if available>
Findings excluded by approved waiver: <count>
Findings in new code: <count>
Policy gate: PASS / FAIL / REVIEW_REQUIRED
```

Những chỗ `<...>` là **placeholder**, không phải kết quả thực. Với công cụ không hỗ trợ đếm đầy đủ từng chỉ số, phải ghi rõ “không có dữ liệu” thay vì tự điền 0.

### Hai lớp kiểm tra

**A. Scan validity gate**
- Task có thực sự chạy không?
- Đúng artifact và commit không?
- Đúng module, source set và classpath không?
- Đúng analyzer/rule version không?
- Có lỗi cấu hình, parse error, timeout hoặc partial scan không?

**B. Finding policy gate**
- Findings nào thuộc phạm vi code mới?
- Mức độ rủi ro/độ tin cậy được đánh giá thế nào?
- Có waiver được phê duyệt và còn hiệu lực không?
- Được fail, warn, require review hay accept theo policy nào?

**Không nên lấy `0 findings` để vượt qua bước A.**

## 15. Lưu kết quả: console, HTML, XML, JSON và SARIF

Một kết quả phân tích có thể phục vụ nhiều nhóm người:

| Định dạng | Dùng khi nào? | Điểm cần kiểm tra |
| --- | --- | --- |
| **Console text** | Lập trình viên chạy lệnh và cần feedback nhanh | Có rule ID và vị trí đủ rõ không? |
| **HTML** | Người review muốn xem report đọc bằng trình duyệt | Có link từ finding tới source và scope không? |
| **XML (tool-specific)** | Build integration, parser, CI report collector | Schema/namespace/version, escaped paths, suppression |
| **JSON (tool-specific)** | Dashboard, API hoặc tự động phân tích | Field nào là optional, dữ liệu line/column có đáng tin không? |
| **SARIF** | Trao đổi static-analysis findings giữa công cụ và hệ thống review hỗ trợ chuẩn | Phiên bản schema, rule IDs, locations, fingerprints, flows |

**SARIF** (*Static Analysis Results Interchange Format*) là định dạng JSON chuẩn hóa để trao đổi kết quả phân tích tĩnh. Nó có thể mô tả công cụ, rule, result, vị trí và trong một số trường hợp thông tin đường dẫn/luồng dữ liệu. **Không phải mọi công cụ đều xuất SARIF trực tiếp**, và không phải mọi hệ thống nhận SARIF đều hiển thị đầy đủ các chi tiết giống nhau.

### Một finding có thể chứa những gì?

```json
{
  "ruleId": "JAVA_EXAMPLE_NULL_001",
  "level": "warning",
  "message": "Receiver may be null before dereference",
  "file": "src/main/java/example/AccountService.java",
  "line": 42,
  "context": "caller -> guard -> dereference",
  "analysisScope": "selected commit and configured entrypoints"
}
```

Đây là **JSON minh họa**, **không phải một object SARIF hợp lệ hoàn chỉnh**. Tên field cụ thể phụ thuộc tool. Một đối tượng SARIF thật yêu cầu cấu trúc chuẩn, thường có `version`, `runs`, `tool` và `results`; không nên đổi tên file `.json` thành `.sarif` rồi tin rằng hệ thống sẽ đọc được.

### Vì sao không chỉ báo dòng và message?

Một cảnh báo taint từ HTTP request tới SQL sink có thể cần **chuỗi source–propagation–sink**. Nếu aggregator chỉ giữ dòng sink, người sửa có thể không biết input từ đâu. Cần bảo tồn:
- Rule identity và loại thuộc tính.
- Nguồn dữ liệu và sink, khi analyzer có.
- Call chain/steps của trace.
- Vị trí source tương ứng với commit.
- Trạng thái suppressed/triaged.
- Severity/confidence do engine cung cấp và cách tổ chức ánh xạ chúng.

Nếu report không có trace, đừng **tự suy diễn** ra một đường call từ tên method.

## 16. Chuẩn hóa đường dẫn và tránh báo cáo “lỗi ma”

Trong CI, kết quả có thể chứa đường dẫn tuyệt đối của runner:

```text
/home/runner/work/project/service/src/main/java/Service.java
```

Trong máy người phát triển có thể là đường Windows khác. Hệ thống review nên ưu tiên **đường dẫn tương đối trong repository** cùng commit để liên kết đúng file. Cần quản lý:
- Đường dẫn từ generated source so với source gốc.
- Line number thay đổi do format hoặc patch.
- Character encoding, ký tự Unicode và tabs.
- Class bytecode không có source mapping đầy đủ.
- Nhiều module có cùng tên file.
- Cùng rule phát hiện một issue từ nhiều engine.

### Fingerprint và duplicate findings

Một fingerprint tốt nên ổn định khi file đổi dòng không liên quan, nhưng vẫn đủ cụ thể để không gộp hai lỗi khác nhau. Nó có thể dùng rule ID, symbol, location/context và các thuộc tính tool-specific.

**Không lấy duy nhất số dòng làm định danh vĩnh viễn.** Một dòng code được dịch chuyển làm các finding giống nhau bị đếm mới. Ngược lại, ghép chỉ theo `ruleId + file` có thể làm nhiều lỗi trong cùng file bị gộp sai.

Baseline và lịch sử triage phải được **so khớp có kiểm chứng**, không giả định fingerprint không bao giờ đổi khi nâng tool.

## 17. Thiết kế quality gate theo impact và confidence

Không nên cho mọi finding cùng một quyết định.

| Loại phát hiện | Đặc điểm | Hướng xử lý thường hợp lý |
| --- | --- | --- |
| **Lỗi biên dịch** | Không tạo artifact hợp lệ | Fail build |
| **Bug pattern mạnh trên code mới** | Có bằng chứng rõ theo semantics/hợp đồng | Fail hoặc yêu cầu sửa trước merge theo policy |
| **Security finding tác động cao** | Có thể ảnh hưởng bảo mật dù chưa replay | Yêu cầu review, có thể fail theo chính sách rủi ro |
| **Potential issue chưa đủ chứng cứ** | CFG/model còn cho khả năng lỗi | Điều tra, yêu cầu triage; không tự gọi FP |
| **Style violation** | Sai convention đã thống nhất | Formatter, lint gate hoặc warning tùy mục tiêu |
| **Code smell/metric threshold** | Dấu hiệu về bảo trì, không tự là bug | Cảnh báo, review, kế hoạch refactor |
| **False positive đã chứng minh** | Rule/model hiểu sai trong scope cụ thể | Sửa model/rule hoặc waiver hẹp |
| **True positive được chấp nhận** | Vi phạm thật nhưng có quyết định chịu rủi ro | Có owner/approver, phạm vi và ngày/trigger review |

Đối với security, nhãn “High” của một tool có thể là **tác động giả định**, không chắc chắn có đường khai thác. Với code smell, “High” có thể là **điểm vi phạm policy**, không tương đương vulnerability. Hệ thống báo cáo nên hiển thị **impact, confidence và disposition** như các thuộc tính khác nhau nếu dữ liệu cho phép.

### Ví dụ gate có điều kiện

```text
IF analysis did not complete on required scope:
    result = INCOMPLETE
    prohibit treating result as a clean scan

ELSE IF confirmed high-impact new defect exists:
    result = FAIL (subject to formally approved exception policy)

ELSE IF new high-impact finding needs investigation:
    result = REVIEW_REQUIRED or FAIL under local risk policy

ELSE IF only approved low-risk style exceptions remain:
    result = PASS_WITH_RECORDED_EXCEPTIONS

ELSE:
    result = PASS
```

Đây là **pseudocode chính sách**, không phải quy định bắt buộc của mọi tổ chức. Mỗi ngưỡng và quyền phê duyệt phải được định nghĩa rõ trước khi áp dụng.

## 18. Code mới và baseline: giảm nợ cũ mà không che bug

Một dự án nhiều năm có thể có hàng nghìn finding lịch sử. Bật fail tất cả ngay có thể làm CI đỏ liên tục và tạo động cơ suppress hàng loạt.

Một chiến lược thực tế:

1. **Chụp baseline** với commit, analyzer version, rule config và đúng scope.
2. Phân loại nợ cũ theo tác động và nhóm sở hữu.
3. Áp gate mạnh hơn trên **code mới hoặc code đang thay đổi**.
4. Không mặc định tất cả finding cũ đã được chấp thuận về mặt rủi ro.
5. Có lịch giảm backlog và những điểm kiểm tra riêng cho vấn đề bảo mật cao.
6. Đảm bảo warning “đã tồn tại” không tự che một issue mới chỉ vì fingerprint tương tự.

### Baseline không phải false positive

Một NPE đã tồn tại ở code cũ vẫn có thể là **true positive**. Chuyển vào baseline chỉ giúp **quản lý thứ tự triển khai**, không biến nó thành bug đã sửa. Một false positive có proof lại cần hướng xử lý khác: điều chỉnh model hoặc suppression hẹp có chứng cứ.

### Định nghĩa “new code” cần cụ thể

Có thể dựa trên:
- Dòng được thêm/sửa trong PR.
- File được chạm tới.
- Các finding xuất hiện lần đầu sau baseline.
- Một thời kỳ phát hành hoặc nhánh chuẩn.

Các định nghĩa này khác nhau. Ví dụ lỗi cũ trong method đã bị sửa một dòng khác có thể được coi là “new” theo policy file-scope nhưng không theo policy line-scope. Hãy **ghi định nghĩa và lý do**, tránh số liệu chỉ đúng trong dashboard.

## 19. Triage một finding từ IDE tới CI

Ví dụ nullness:

```java
import java.util.Objects;

final class UserNames {
    static int count(String text) {
        Objects.requireNonNull(text, "text");
        return text.length();
    }
}
```

Giả sử IDE không báo, nhưng CI bytecode scanner báo “possible NPE” tại `text.length()`.

Một quy trình kiểm tra:

1. **Xác minh cùng code và build.** IDE và CI có thực sự dùng cùng revision? Có generated code hoặc bytecode cũ không?
2. **Đọc chính xác rule claim.** Nó cảnh báo NPE tại `length()` hay cảnh báo method có đường ném NPE?
3. **Xem Java semantics.** `Objects.requireNonNull(text)` ném nếu text null; trên đường bình thường tới `length()`, text khác null.
4. **Xem state ở sink.** Không có gán lại local `text` hoặc thay đổi receiver giữa guard và lời gọi.
5. **Nếu cảnh báo tại `length()`,** đây có thể là false positive do thiếu model hậu điều kiện guard; không nên thêm guard trùng chỉ để hết cảnh báo.
6. **Sửa model nếu có thể.** Tạo case “safe after guard” và case “unsafe before guard”.
7. **Nếu waiver cần thiết,** chỉ giới hạn finding đó, ghi reason, evidence, owner và trigger khi guard/model thay đổi.
8. **Chạy lại CI** và kiểm tra ca NPE thật vẫn bị rule phát hiện nơi khác.

Điều đã chứng minh **không phải** “`count(null)` không ném NPE”: với đầu vào null, nó ném tại guard. Cách diễn đạt finding phải chính xác về **vị trí và thuộc tính**.

## 20. Triage một security trace: đường source–sink

Xét đoạn JDBC:

```java
void search(HttpServletRequest request, Connection connection)
        throws SQLException {

    String keyword = request.getParameter("q");
    String sql = "SELECT id FROM docs WHERE title = '" + keyword + "'";

    try (Statement st = connection.createStatement();
         ResultSet rows = st.executeQuery(sql)) {
        // Đọc kết quả...
    }
}
```

Code giả định các import/dependency cần thiết đã có. Nếu handler thật sự nhận request và `keyword` do người dùng kiểm soát, phép ghép chuỗi trực tiếp vào SQL tạo nguy cơ injection.

Một report SAST tốt sẽ giúp người review thấy:

```text
Entrypoint: HTTP handler
Source: request.getParameter("q")
Propagation: keyword -> string concatenation -> sql
Sink: Statement.executeQuery(sql)
Concern: untrusted input influences SQL syntax
Required validation: route/config, input constraints, sink feasibility
```

Nếu pipeline chỉ báo “`executeQuery` is dangerous” mà không theo dõi nguồn dữ liệu, độ tin cậy về SQL injection cụ thể thấp hơn. Ngược lại, không tìm được payload exploit trong test **chưa đủ** gọi false positive.

Sửa nguyên nhân cho **giá trị dữ liệu**:

```java
String sql = "SELECT id FROM docs WHERE title = ?";
try (PreparedStatement st = connection.prepareStatement(sql)) {
    st.setString(1, keyword);
    try (ResultSet rows = st.executeQuery()) {
        // Đọc kết quả...
    }
}
```

Sau fix, chạy integration test với input đặc biệt và so kết quả, đồng thời kiểm tra analyzer không còn tìm đường dữ liệu không tin cậy vào **cú pháp SQL** tại sink ấy. Không suppress toàn bộ `Statement.executeQuery` trên repository vì một cảnh báo cụ thể.

## 21. Ngoại lệ và suppression phải có quản trị

Một suppression có thể làm:
- Biến mất một cảnh báo sai đã chứng minh.
- Ẩn một vi phạm style đã được chấp nhận.
- Ẩn một bug thật mà nhóm chấp nhận rủi ro tạm thời.
- Hoặc **vô tình ẩn bug mới** khi phạm vi quá rộng.

Vì vậy, một hồ sơ tối thiểu nên có:

| Trường | Ý nghĩa |
| --- | --- |
| **Finding identity** | Rule ID, đường dẫn/symbol, fingerprint nếu có |
| **Technical verdict** | `TRUE_POSITIVE`, `FALSE_POSITIVE` hoặc `UNKNOWN` |
| **Disposition** | Sửa, cải thiện model, suppress FP, chấp nhận TP tạm thời |
| **Reason** | Vì sao quyết định phù hợp |
| **Evidence** | Trace, test, hợp đồng, lập luận CFG, configuration |
| **Owner/approver** | Ai chịu trách nhiệm, ai được quyền duyệt |
| **Scope** | Một finding/method/module và bản deploy cụ thể |
| **Review trigger** | Ngày hết hạn, thêm caller, thay contract, nâng analyzer |
| **Follow-up** | Bug fix, rule regression test hoặc migration ticket |

**Đừng đổi accepted true positive thành false positive** để giảm số vấn đề bảo mật còn tồn tại. Chúng trả lời hai câu hỏi khác nhau: tool có đúng không, và tổ chức có chấp nhận giữ vi phạm không.

### Test phạm vi ngoại lệ

Nếu suppress rule tại một dòng, hãy tạo một **positive control** có vi phạm tương tự ngoài phạm vi và kiểm tra rule vẫn báo. Điều này đặc biệt quan trọng khi suppression dùng regex path, global ignore hoặc broad rule category.

Không phải engine nào cũng có mechanism waiver giống nhau; nên chuyển nguyên tắc quản trị thành cú pháp được tool thực tế hỗ trợ, thay vì dùng một annotation chung cho tất cả.

## 22. Phân biệt fail vì lỗi mã với fail vì hạ tầng

Một pipeline có thể **đỏ** vì nhiều nguyên nhân:

| Tình trạng | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Code violation** | Naming rule hoặc bug pattern được cấu hình làm gate fail | Sửa code/triage ngoại lệ đúng chính sách |
| **Compilation error** | Type mismatch, cú pháp Java không hợp lệ | Sửa build/code trước khi tin bytecode report |
| **Analyzer configuration error** | XML ruleset sai, rule class không nạp được | Sửa cấu hình; chưa có kết quả quét hợp lệ |
| **Infrastructure failure** | Không tải được dependency, runner mất kết nối | Chạy lại/sửa hạ tầng, không gọi bug FP |
| **Timeout / resource exhaustion** | SAST chỉ quét được nửa module | Ghi `INCOMPLETE`, tăng resource/chia scope có kiểm soát |
| **Task skipped** | `checkstyleMain SKIPPED` vì source root sai hoặc điều kiện task | Kiểm tra nguyên nhân và yêu cầu coverage |
| **Report upload failure** | Engine chạy xong nhưng artifact không xuất được | Giữ trạng thái kiểm tra mã và trạng thái publish riêng |
| **Policy gate failure** | Findings hợp lệ vượt threshold | Triage rule và approval; không tự tắt engine |

Nếu hệ thống không phân biệt các loại fail, người review dễ “sửa CI” bằng cách tắt bước phân tích. Điều này biến lỗi môi trường thành **lỗ hổng quan sát**.

**Fail-open** khi scanner lỗi có thể phù hợp với một số rule không quan trọng theo chính sách riêng, nhưng không nên âm thầm coi quét bảo mật quan trọng chưa hoàn tất là scan sạch. Hãy ghi rõ khi nào fail-open và ai đã phê duyệt.

## 23. CI hiệu năng: không biến kiểm tra thành gánh nặng

Phân tích tĩnh có thể có độ phức tạp lớn, nhất là khi cần call graph, points-to, path sensitivity hoặc SMT. Một pipeline có thể chia thành tầng:

- **Tầng nhanh:** compile, unit tests thiết yếu, Checkstyle/format, source rules nhanh.
- **Tầng trung bình:** PMD/SpotBugs, kiểm tra sâu hơn trong mỗi PR hoặc build chính.
- **Tầng chuyên sâu:** SAST liên thủ tục, security, dependency review hoặc scan theo lịch/nhánh phù hợp với chính sách rủi ro.

Phân tầng không có nghĩa “SAST chạy ít nên lỗi bảo mật được phép lọt vào production”. Với thành phần nhạy cảm, có thể cần quality gate chuyên sâu **bắt buộc trước release**. Thiết kế phải dựa trên rủi ro và cam kết của nhóm.

### Các kỹ thuật cải thiện hiệu năng

1. **Incremental analysis** ở IDE khi công cụ hỗ trợ và cache đúng đắn.
2. **Build cache** cho kết quả có đầu vào xác định; không tái dùng report sai commit/ruleset.
3. **Parallel task execution** khi không có phụ thuộc artifact.
4. **Selective scan** cho PR cùng một scan định kỳ/toàn diện để chống bỏ sót liên module.
5. **Pin phiên bản và cache dependency** nhằm giảm công việc lặp, nhưng kiểm tra tính toàn vẹn của cache.
6. **Budget rõ ràng:** timeout, memory, max path depth; nếu giới hạn bị chạm, report phải nói phân tích chưa hoàn chỉnh.
7. **Dedupe findings** ở aggregator thay vì chạy nhiều rule tương đương gây nhiễu.
8. **Theo dõi thời gian từng bước**, tỉ lệ skip và lỗi tool theo module.

### Rủi ro của quét chỉ diff

Một lỗi có thể nằm ở file cũ nhưng chỉ trở nên reachable sau khi PR thêm caller mới. Nếu chỉ quét những dòng đã sửa, một path source–sink liên thủ tục có thể bị bỏ qua. Vì vậy, **new-code gate** là cách quản lý ưu tiên, không nhất thiết là **toàn bộ phạm vi phân tích dữ liệu**.

## 24. Độ tái hiện và thay đổi phiên bản

Một báo cáo chỉ có thể so sánh công bằng giữa hai lần chạy khi biết:

- **Commit và branch** được phân tích.
- **JDK/toolchain** và language level.
- **Build tool/Wrapper** và plugin versions.
- **Analyzer version**, rule IDs, enabled rules và configuration hash.
- **Classpath/dependency versions**, generated sources và annotation processing.
- **Entrypoints**, source roots, bytecode artifacts và environment profile.
- **Resource budgets**, timeouts và mode phân tích.
- **Policy gate**, baseline và suppression đã áp.

Ví dụ sau khi nâng SpotBugs, số cảnh báo giảm 100→40. Điều này có thể vì engine giảm false positive, rule bị xóa/chuyển category, artifact bị bỏ, timeout bị rút ngắn hoặc suppression match khác. **Không được suy ra code tốt hơn từ số 40** nếu chưa đối chiếu cấu hình.

### Bộ ca kiểm soát dương/âm

Khi thay rule/config, giữ một tập ví dụ:

```java
// Positive control cho nullness:
static int unsafe(String x) {
    return x.length();      // Nếu null là đầu vào hợp lệ, đây là nguy cơ NPE.
}

// Negative control tại dereference:
static int guarded(String x) {
    Objects.requireNonNull(x);
    return x.length();      // Không thể dereference null trên normal path.
}
```

Cần xác định **hợp đồng input** và rule claim. Test rule phải kiểm tra ca lỗi được phát hiện và ca an toàn không bị báo sai, đồng thời bảo đảm analyzer chạy đúng trên mã mẫu.

## 25. Mã sinh, test và nhiều module: phạm vi phải hiện rõ

Một hệ thống Java lớn có thể có:

```text
root
├── api
├── domain
├── application
├── infrastructure
└── worker
```

Có thể tồn tại:
- Generated DTO, mapper hoặc source từ annotation processing.
- Test utilities có convention khác production.
- Module không tạo executable nhưng cung cấp **library API**.
- Module được đóng gói riêng theo deployment.
- Bytecode của dependency đi qua nhiều class loader.
- Cấu hình framework tạo callback hoặc proxy.

Một báo cáo `PASS` cho `api` và `domain` **không tự áp dụng** cho `worker`. Ngay cả khi `worker` không phải entrypoint HTTP, nó có thể là scheduled task hoặc message listener.

### Generated code: không đồng nhất chính sách

Có thể cho mã sinh miễn một số **style rules** vì sửa tay không bền vững, nhưng vẫn cần cân nhắc giữ mã sinh trong **data-flow context** nếu nó xử lý input hoặc nối luồng tới sink. Loại generated source khỏi mọi scanner chỉ để giảm noise có thể gây false negative.

### Test code: mục tiêu riêng

Có thể áp naming/import rules và một số bug checks cho test, nhưng không nhất thiết dùng mọi production security assumption. Test code có thể cố ý chứa input nguy hiểm để xác minh validator. Dù vậy, lệnh nguy hiểm trong test vẫn có thể làm rò secrets hoặc phá môi trường CI; không mặc định test luôn “vô hại”.

## 26. Quản trị an toàn của chính pipeline phân tích

Một scanner được chạy trong CI cũng là **phần mềm** đọc source, artifact và đôi khi dữ liệu nhạy cảm. Vì vậy:

- Dùng plugin/analyzer/dependency từ nguồn được tin cậy; pin và cập nhật có review.
- Giảm tối đa quyền và secrets của job xử lý mã PR chưa đáng tin.
- Không gửi source hoặc kết quả chứa thông tin nhạy cảm tới endpoint ngoài mà chưa được phê duyệt.
- Quản lý quyền truy cập report: trace có thể chứa đường dẫn, fragment code hoặc tên thành phần nội bộ.
- Phân biệt job chỉ đọc code với job có quyền upload báo cáo hoặc thay trạng thái PR.
- Không thực thi script lấy từ report như một lệnh shell.
- Kiểm tra lỗ hổng trong build plugins, cũng như trong dependencies của ứng dụng.
- Dùng policy cho artifact retention, tránh report bị rò rỉ hoặc mất bằng chứng quá sớm.

Đây là bước quản trị **supply chain và CI security**. Nó bổ trợ phân tích tĩnh, không phải bằng chứng rằng source Java đã an toàn.

## 27. Lộ trình đưa phân tích tĩnh vào dự án hiện có

Một cách triển khai từng giai đoạn:

### Giai đoạn 1 — Khảo sát hiện trạng

- Xác định module Java, source set, JDK và build tool.
- Liệt kê kiểm tra đã chạy: compiler warnings, Checkstyle, PMD, bytecode scanners, SAST, dependency checks.
- Ghi những check nào chỉ chạy local/IDE và những check nào chạy CI.
- Đo số module thực quét, thời gian và tỉ lệ task failure/skip.
- Xác định các rủi ro quan trọng: API public, xử lý HTTP, SQL, tài chính, dữ liệu người dùng.

### Giai đoạn 2 — Chuẩn hóa rule và config

- Chọn ruleset có giá trị, tránh rule trùng hoặc trái nhau.
- Pin engine/plugin version và JDK.
- Đặt source/style policy cho main/test/generated.
- Xây positive và negative controls.
- Định nghĩa format báo cáo, rule ID, severity/confidence mapping.

### Giai đoạn 3 — Phản hồi ở IDE và build local

- Bật cảnh báo nhanh có ích trong IDE.
- Hướng dẫn lập trình viên chạy task local thống nhất.
- Dạy cách phân loại false positive, true positive, accepted risk.
- Không ép tất cả một lúc nếu backlog quá lớn.

### Giai đoạn 4 — CI ở chế độ quan sát

- Chạy scan đúng artifact trên pull request.
- Lưu report, đo tỉ lệ FP, số issue mới và thời gian quét.
- Xác minh scope completeness và task không bị skip.
- Ghi baseline của finding cũ nhưng không tự chấp nhận rủi ro.

### Giai đoạn 5 — Quality gate có căn cứ

- Chặn lỗi biên dịch và rule có mức tin cậy/ảnh hưởng đã chọn.
- Yêu cầu review đối với security finding rủi ro cao.
- Giữ cơ chế ngoại lệ hẹp, có chủ sở hữu và mốc rà soát.
- Theo dõi tác động lên thời gian PR, tỉ lệ suppress và lỗi thực được ngăn.

### Giai đoạn 6 — Cải tiến liên tục

- Phân tích warning gây nhiễu và cải thiện model/rule.
- Chuyển finding thường gặp thành unit/integration test phù hợp.
- Kiểm tra các trường hợp bị bỏ sót sau sự cố.
- Rà soát baseline, waiver hết hạn, entrypoints mới.
- Đối chiếu số liệu với lịch sử lỗi sản phẩm, không chỉ tổng warning.

## 28. Các lỗi cấu hình và diễn giải thường gặp

| Ngộ nhận | Vì sao sai? | Việc cần làm |
| --- | --- | --- |
| “IDE xanh thì CI cũng xanh.” | Engine, project model và scope có thể khác | So config, classpath, rule và report |
| “Compile thành công thì không có bug.” | Compiler không kiểm tra mọi thuộc tính runtime | Bổ sung test và bug/security analysis phù hợp |
| “`check` chạy nghĩa mọi scanner đã chạy.” | Plugin ngoài có thể chưa nối task | Kiểm tra task graph và report |
| “SpotBugs quét source nên không cần build.” | Tool phân tích bytecode | Compile trước, kiểm tra class files |
| “Có HTML report nghĩa gate đã chặn.” | Reporting và fail policy khác nhau | Kiểm tra exit status và lifecycle binding |
| “0 warning nghĩa code an toàn.” | Có thể không có rule/file hoặc có suppression | Kiểm tra scan validity |
| “Cảnh báo High là bug bảo mật chắc chắn.” | Severity/confidence không đồng nhất | Đọc claim, trace và hợp đồng |
| “Mọi warning đều phải fail.” | Style/smell/metric khác bug | Thiết kế policy theo impact |
| “Chỉ quét diff sẽ không bỏ sót lỗi mới.” | Đường gọi mới có thể đi qua code cũ | Kết hợp phân tích rộng với new-code gate |
| “Baseline xóa nợ cũ.” | Nó chỉ phân loại thời điểm phát hiện | Có owner và lộ trình giảm nợ |
| “Suppression là sửa lỗi.” | Chỉ đổi báo cáo | Sửa code/model hoặc quản trị ngoại lệ |
| “Generated code không cần phân tích gì.” | Có thể tham gia luồng dữ liệu và sink | Chia policy theo tool/thuộc tính |
| “Đổi version analyzer chỉ ảnh hưởng số cảnh báo.” | Rule, AST, call graph và fingerprint thay đổi | Regression test và ghi metadata |
| “Đã scan `main` thì mọi service đều có trong graph.” | Framework callbacks có thể không được model | Xác minh HTTP/listener/scheduler roots |
| “Task bị skip nhưng job success là đủ.” | Có thể không quét module quan trọng | Báo incomplete hoặc sửa scope |
| “Tắt timeout để chạy nhanh hơn là được.” | Có thể cắt bớt kết quả | Phân tầng, budget và report giới hạn |

## 29. Bài tập thực hành và đáp án

### Bài 1 — Chọn tầng thích hợp

Một dự án Java có hai nhu cầu: kiểm tra tên class theo `UpperCamelCase` và phát hiện nguy cơ SQL injection từ tham số HTTP đến JDBC sink. Bạn chọn kiểu công cụ và tầng chạy nào?

**Gợi ý đáp án:** Naming là source/style rule thích hợp cho IDE và local build, sau đó gate ở CI nếu chính sách yêu cầu. SQL injection cần source–sink/data-flow và mô hình framework/API; có thể cung cấp feedback IDE nếu engine hỗ trợ nhưng nhất thiết phải có scan phù hợp ở CI hoặc trước release. Một formatter không thay thế taint analysis.

### Bài 2 — Checkstyle PASS có nghĩa gì?

Pipeline chạy Checkstyle trên `src/main/java`, không báo violation. Có thể kết luận test code đạt quy ước và không có NPE trong ứng dụng không?

**Gợi ý đáp án:** Không. Chỉ biết tập quy ước đã bật không báo trong scope quét. `src/test/java` chưa được xác minh; NPE thuộc tính runtime cần kiểm tra khác.

### Bài 3 — Gradle check task

Một dự án có plugin `java`, `checkstyle` và `pmd`, CI gọi `./gradlew check`. Tại sao vẫn phải xem task graph/log?

**Gợi ý đáp án:** Cần xác nhận source sets, tasks được tạo/skip, config và rule version. Scanner ngoài như SpotBugs/SAST không tự xuất hiện chỉ vì task `check` thành công; có thể có module chưa áp plugin.

### Bài 4 — Bytecode scanner báo không thấy class

CI chạy bytecode analyzer trước `compileJava` và báo số class đã quét bằng 0. Đây là kết quả an toàn hay lỗi pipeline?

**Gợi ý đáp án:** Đây là **scan incomplete/invalid**, không thể nói “không có bug”. Cần compile đúng artifact và nối dependency order trước khi quét.

### Bài 5 — Maven tạo report nhưng build vẫn xanh

`mvn verify` thành công, thư mục report có 14 warning Checkstyle. Có nhất thiết build đã kiểm tra và chặn những warning ấy không?

**Gợi ý đáp án:** Không. Có thể chỉ chạy goal tạo report hoặc cấu hình gate không fail. Phải xem goal, execution binding, fail options, log và exit code, không chỉ sự tồn tại của report.

### Bài 6 — SARIF là gì?

Vì sao một file JSON bất kỳ không thể mặc nhiên được coi là SARIF hợp lệ?

**Gợi ý đáp án:** SARIF có schema chuẩn, yêu cầu cấu trúc dữ liệu nhất định như thông tin phiên bản, runs, tool/results và locations theo quy định. JSON tùy ý thiếu các field/shape này không tương thích chỉ vì đổi đuôi file.

### Bài 7 — “0 findings” sau đổi config

Sau khi bật cache và refactor pipeline, số finding giảm từ 80 xuống 0. Bạn xác minh những gì trước khi báo thành tích?

**Gợi ý đáp án:** So commit, analyzer/rule version, ruleset, source sets, classpath, roots, compiled artifacts, timeout, task status, suppression/baseline và scanner output. Dùng positive control để xác nhận lỗi thật vẫn bị phát hiện.

### Bài 8 — Cảnh báo sau guard

```java
static int length(String x) {
    Objects.requireNonNull(x);
    return x.length();
}
```

Scanner báo NPE tại `x.length()`. Nên tự động thêm `if (x != null)` nữa không?

**Gợi ý đáp án:** Không cần nếu guard đúng ngữ nghĩa và không có gán lại. Trên đường tới `length()`, `x` không null. Nên kiểm tra claim, model summary và nếu cần dùng waiver hẹp. Nhưng `length(null)` vẫn ném NPE ở guard.

### Bài 9 — Code mới và lỗi trong code cũ

PR chỉ sửa controller để gọi một method cũ có SQL sink từ input request. Quét diff chỉ nhìn dòng controller, không đi vào callee cũ. Vì sao có thể bỏ sót?

**Gợi ý đáp án:** Luồng source–sink đi qua **mã cũ** nhưng trở nên reachable từ entrypoint mới. Gate đánh giá “lỗi mới” không đồng nghĩa engine chỉ cần phân tích các dòng mới. Cần call graph/data-flow vượt phạm vi diff khi thuộc tính đòi hỏi.

### Bài 10 — Khi nào fail vì infrastructure?

Analyzer không thể tải dependency và bỏ qua module `worker`, sau đó output vẫn ghi “SUCCESS/0 warnings”. Có nên pass gate bảo mật quan trọng không?

**Gợi ý đáp án:** Không nên coi đây là scan sạch. Báo incomplete hoặc fail theo chính sách, sửa dependency/classpath và chạy lại. Phân biệt infrastructure failure với code violation và lưu metadata bị thiếu.

### Bài 11 — Hai cảnh báo cùng dòng

Checkstyle cảnh báo tên biến không theo convention, trong khi SAST báo input có thể vào SQL sink trên cùng dòng. Có thể gộp thành một finding không?

**Gợi ý đáp án:** Không. Hai rule kiểm tra **thuộc tính khác nhau**, có hướng sửa và mức độ ảnh hưởng khác nhau. Dedupe chỉ khi xác nhận findings đại diện cùng một lỗi/nguyên nhân, không vì cùng file:line.

### Bài 12 — Quyết định baseline

Dự án có 400 warning cũ, 5 warning mới. Có thể đưa 400 warning vào baseline để CI tập trung code mới không? Phải làm gì để tránh che rủi ro thật?

**Gợi ý đáp án:** Có thể dùng baseline để quản lý nợ cũ, nhưng phải lưu version/scope, triage rủi ro cao, có owner và kế hoạch giảm backlog. Không gắn nhãn false positive cho tất cả. Bảo đảm finding mới không match nhầm baseline cũ.

### Bài 13 — Generated source

Mã mapper được sinh có nhiều violation `LineLength`, nhưng cũng nằm giữa HTTP request và SQL sink. Có nên exclude cả generated module khỏi mọi scanner không?

**Gợi ý đáp án:** Không. Có thể áp ngoại lệ style riêng cho generated code để giảm noise, nhưng giữ mã/bytecode hoặc summary trong công cụ data-flow để bảo toàn đường source–sink. Xác minh scope từng tool.

### Bài 14 — Chọn tiêu chí merge

Một PR có một finding security tác động cao chưa được xác minh, hai naming violations chắc chắn và một metric complexity vượt threshold. Bạn ưu tiên thế nào?

**Gợi ý đáp án:** Review security finding và đường nguồn–đích trước, quyết định fail/review theo risk policy. Naming có thể dùng formatter/lint gate. Metric là tín hiệu bảo trì, không tự chứng minh bug. Không cho mức độ nghiêm trọng kiểu style thay việc xác minh rủi ro bảo mật.

### Bài 15 — SpotBugs và classpath

Một bytecode analyzer quét module thành công nhưng không có dependency JAR cần thiết. Độ tin cậy có thể ảnh hưởng thế nào?

**Gợi ý đáp án:** Thiếu classpath có thể làm sai hoặc thiếu type/call resolution, giảm khả năng suy luận và sinh FP/FN tùy rule. Cần kiểm tra log missing classes, classpath và artifact trước khi tin kết quả.

### Bài 16 — Chính sách ngoại lệ

Một finding nullness được xác nhận là FP do analyzer chưa hiểu `requireNonNull`. Nhóm muốn tắt toàn bộ rule nullness để CI xanh. Bạn đề nghị gì?

**Gợi ý đáp án:** Ưu tiên sửa model/library summary với positive/negative regression cases. Nếu chưa thể, suppress chính finding có bằng chứng, owner và trigger khi guard/analyzer thay đổi; giữ rule cho các lỗi nullness khác.

### Bài 17 — Minh bạch kết quả

CI báo 12 warnings, 7 được approved waiver, 3 FP được xác minh và 2 unknown. Có thể viết “5 lỗi thật còn lại” không?

**Gợi ý đáp án:** Không. Approved waiver có thể là TP hoặc FP; 3 FP đã chứng minh không là lỗi runtime; 2 unknown chưa kết luận. Cần tách **technical verdict** và **disposition** trước khi cộng số TP/FP.

### Bài 18 — Tạo checklist rollout

Bạn phụ trách một dự án Java đa module chưa có analyzer nào trong CI. Hãy nêu các bước thiết lập có thể kiểm chứng.

**Gợi ý đáp án:** Chọn mục tiêu/rule, inventory module/source set, pin JDK và tool versions, tạo config dùng chung, bật IDE feedback nhanh, cấu hình Gradle/Maven tasks và bytecode dependencies, dùng positive/negative controls, chạy CI chế độ quan sát, xác minh coverage, lập baseline có trách nhiệm, định nghĩa gate/risk owner, lưu report và kiểm tra lại khi nâng version.

## 30. Checklist vận hành hằng ngày

Trước khi coi kết quả phân tích tĩnh Java đáng tin, hãy xác nhận:

- **Đúng mục tiêu:** Rule đang kiểm tra style, lỗi chương trình, security hay metric?
- **Đúng mã:** Commit, module, source set, generated source và bytecode artifact tương ứng?
- **Đúng môi trường:** JDK, Gradle/Maven, classpath, framework config và entrypoint?
- **Đúng công cụ:** Analyzer version, ruleset, disabled rules, exclusions và library summaries?
- **Đã chạy thật:** Task hoàn tất, không skip, không timeout, không fail-open ngoài chính sách?
- **Báo cáo hữu ích:** Rule ID, vị trí, source/sink và trace khi có, severity/confidence?
- **Gate hợp lý:** Phân biệt lỗi biên dịch, issue rủi ro cao, style, smell và metric?
- **Ngoại lệ minh bạch:** FP đã chứng minh hay TP được chấp nhận, owner/approver và review trigger?
- **Regression coverage:** Cảnh báo thật tương tự vẫn được engine phát hiện sau sửa model/suppression?
- **Có kế hoạch tiếp theo:** Fix code, sửa model, điều tra hoặc chấp nhận rủi ro có kiểm soát?

## 31. Tổng kết

Tích hợp phân tích tĩnh là xây dựng **một hệ thống phản hồi và ra quyết định**, không chỉ cài một plugin rồi đếm cảnh báo.

- **IDE** giúp phát hiện sớm và đưa cảnh báo tới đúng dòng code; cần tốc độ và ít nhiễu.
- **Build** cung cấp cách chạy có thể tái hiện, nối source checks, compiler plugins, tests và bytecode analyzers đúng thứ tự.
- **CI** bảo vệ điều kiện hợp nhất/phát hành, xuất báo cáo, theo dõi scope, quản lý baseline và ngoại lệ có chứng cứ.
- **Report** phải cho biết không chỉ *có bao nhiêu finding*, mà còn *công cụ đã quét gì, phiên bản nào, bằng chứng và giới hạn nào*.
- **Quality gate** nên tách scan validity khỏi finding severity, confidence và disposition; không tự coi warning count bằng 0 là an toàn.
- **Cải tiến liên tục** đòi test rule/model, rà soát false positives/negatives, nâng công cụ có kiểm soát và giữ khả năng phát hiện lỗi thật.

**Ghi nhớ:** Một pipeline phân tích tĩnh tốt giúp người phát triển **sửa lỗi thật sớm**, giúp nhóm **không bị ngập trong cảnh báo sai**, và giúp CI **không bỏ sót phạm vi hoặc âm thầm che rủi ro**. Giá trị của nó nằm ở **ngữ nghĩa, bằng chứng, phạm vi và hành động sau cảnh báo**, chứ không chỉ ở một biểu tượng xanh trên pull request.
