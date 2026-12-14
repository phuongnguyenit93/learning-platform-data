# Không có kết quả do đầu vào rỗng hoặc luật chưa được bật

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta tìm hiểu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật. Khi đưa công cụ vào IDE, build và CI, một tình huống dễ gây nhầm lẫn là **chạy scan thành công nhưng không thấy bất kỳ finding nào**.

Kết quả rỗng có thể hoàn toàn đúng: phạm vi đã quét không chứa vi phạm mà rule đang kiểm tra. Nhưng nó cũng có thể là dấu hiệu scanner không nhận được file, task không thực sự chạy, bytecode chưa được tạo, rule chưa được bật, profile sai, finding bị filter/suppress hoặc phân tích chưa hoàn tất.

Bài thuộc chương **Khắc phục sự cố**, với đề mục **“Không có kết quả do đầu vào rỗng hoặc luật chưa được bật”**. Ta sẽ đi từ đầu vào đến cấu hình rule, task execution, log, report và kiểm chứng bằng fixture dương tính. Mục tiêu là phân biệt ba trạng thái:

- **Phân tích hoàn tất và không phát hiện vi phạm** trong phạm vi đã định.
- **Không có đối tượng hoặc rule phù hợp để phân tích**, nên kết quả rỗng không mang ý nghĩa an toàn.
- **Phân tích chưa hoàn tất hoặc không chạy**, nên chưa thể kết luận.

**Không có finding không đồng nghĩa code an toàn.** Chỉ khi biết scanner đã đọc đúng đầu vào, chạy đúng rule, hoàn tất phân tích và trả report đúng phạm vi, kết quả rỗng mới có ý nghĩa trong giới hạn của rule đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **zero findings**, **zero input**, **rule disabled**, **filtered output** và **incomplete scan**.
2. Xác minh scanner có thực sự được gọi trong Gradle/Maven, IDE hoặc CI.
3. Kiểm tra source roots, source sets, generated source, compiled classes và classpath.
4. Xác định rule/profile/configuration thực tế được nạp, thay vì chỉ nhìn file cấu hình trong repository.
5. Kiểm tra rule ID, trạng thái enable/disable, severity threshold và điều kiện áp dụng.
6. Phân biệt finding bị ẩn bởi suppression, baseline, report filter hoặc chế độ chỉ báo code mới.
7. Đọc log, exit code, report metadata và số target đã phân tích để xác định scan completeness.
8. Dùng positive/negative control fixtures để kiểm chứng rule có chạy và có khả năng phát hiện.
9. Xử lý khác biệt giữa IDE, local build và CI do JDK, module, profile hoặc cache.
10. Tạo quy trình chẩn đoán có thể tái hiện mà không kết luận an toàn từ report rỗng.

## 2. Phân biệt các trạng thái “không có kết quả”

Trước khi sửa cấu hình, hãy xác định chính xác điều đang xảy ra.

| Trạng thái | Điều đã xảy ra | Có thể kết luận gì? |
| --- | --- | --- |
| **Zero findings** | Scanner phân tích đủ target/rule và không tìm thấy vi phạm | Không có finding trong phạm vi, cấu hình và khả năng đã chạy |
| **Zero input** | Không có file/class nào được đưa vào scanner | Không thể kết luận về code |
| **Rule disabled** | Rule không được thực thi | Không thể kết luận về thuộc tính của rule |
| **Filtered/suppressed** | Finding có thể tồn tại nhưng bị ẩn hoặc loại khỏi report/gate | Cần xem raw results và policy |
| **Skipped/incomplete** | Một phần target/rule không được phân tích hoặc bị timeout | Chưa có kết luận đầy đủ |
| **Execution failure** | Task/process không chạy hoặc bị lỗi | Không có kết quả phân tích hợp lệ |
| **Report unavailable** | Phân tích có thể chạy nhưng report không được ghi/đọc đúng | Cần kiểm tra output path và upload |

### 2.1. Một report rỗng có nhiều cách hình thành

~~~text
No visible findings
  ├─ Scanner did not execute
  ├─ No eligible files/classes discovered
  ├─ Required bytecode/classpath missing
  ├─ Selected rule is disabled or absent
  ├─ Rule ran and found no matching condition
  ├─ Finding filtered/suppressed/baselined
  ├─ Report generated elsewhere or not uploaded
  └─ Scan stopped before relevant code was analyzed
~~~

Các nhánh có nguyên nhân và cách khắc phục khác nhau. Đừng bắt đầu bằng cách sửa rule hoặc xóa cache khi chưa xác định nhánh nào xảy ra.

### 2.2. “Build thành công” không chứng minh scanner đã chạy

Một build có thể thành công dù task phân tích không được gắn vào lifecycle, bị disable theo profile hoặc không nằm trong task graph. Ngược lại, scanner có thể chạy và tạo report nhưng exit code vẫn bằng 0 vì policy không chặn warning.

Hãy kiểm tra **task/process thực sự được thực thi**, không suy từ trạng thái build tổng thể.

## 3. Quy trình chẩn đoán tổng quát

Dùng trình tự sau để tránh thay nhiều biến cùng lúc:

1. Xác định run ID, command, revision, tool version và report path.
2. Xác minh task/plugin/process scanner đã thực thi.
3. Xác minh số file/class được phát hiện và phạm vi module/source set.
4. Xác minh bytecode, JDK và classpath nếu rule cần chúng.
5. Xác minh config/profile và rule ID đang bật.
6. Kiểm tra exclude, suppression, baseline, severity và report filters.
7. Kiểm tra parse/resolution errors, timeout, skipped targets và completeness.
8. Chạy positive control đã biết phải tạo finding.
9. Chạy negative control đã biết không được tạo finding.
10. Chỉ kết luận khi raw result, scope và trạng thái hoàn tất đã được xác nhận.

~~~mermaid
flowchart TD
    A["Không thấy finding"] --> B{"Scanner/task đã thực thi?"}
    B -->|Không| C["Sửa task, plugin, profile hoặc CI invocation"]
    B -->|Có| D{"Có file/class hợp lệ?"}
    D -->|Không| E["Kiểm tra source roots, module, bytecode, include"]
    D -->|Có| F{"Rule cần kiểm tra đã bật?"}
    F -->|Không| G["Sửa ruleset/profile và xác minh config được nạp"]
    F -->|Có| H{"Có filter, suppression hoặc baseline?"}
    H -->|Có| I["Kiểm tra raw findings và policy"]
    H -->|Không| J{"Scan hoàn tất và không lỗi?"}
    I --> J
    J -->|Không| K["Xử lý parse, resolution, timeout hoặc report"]
    J -->|Có| L["Chạy positive control và xác minh oracle"]
    L --> M{"Positive control được phát hiện?"}
    M -->|Không| N["Rule/model/configuration hoặc capability có vấn đề"]
    M -->|Có| O["Zero findings có ý nghĩa trong scope đã kiểm tra"]
~~~

Sơ đồ là quy trình khái niệm. Tên trạng thái và cách xuất log phụ thuộc scanner.

## 4. Xác minh scanner có thực sự được gọi

Đầu tiên, kiểm tra **command và task thực thi**, không chỉ sự hiện diện của plugin trong build file.

### 4.1. Gradle

Liệt kê task có liên quan:

~~~bash
./gradlew tasks --all
~~~

Xem task graph trước khi chạy:

~~~bash
./gradlew <analysisTask> --dry-run
~~~

Chạy task với log chi tiết:

~~~bash
./gradlew <analysisTask> --info
~~~

`<analysisTask>` là tên task thực tế do plugin/dự án tạo ra. Không có một tên chung đúng cho mọi plugin. Kiểm tra output để xác nhận task có nằm trong execution graph và process/tool có được khởi chạy.

Nếu build có task tổng hợp như `check`, xem task dependencies và execution log. Việc task tổng hợp hoàn tất không chứng minh mọi task analysis mong muốn đã chạy.

### 4.2. Maven

Kiểm tra effective POM để biết plugin/config/profile sau khi hợp nhất:

~~~bash
mvn help:effective-pom
~~~

Chạy đúng goal/plugin đã cấu hình với debug log:

~~~bash
mvn -X <configured-goal>
~~~

`<configured-goal>` là goal thực tế được bind hoặc gọi trong dự án. Kiểm tra log execution, profile active và module selection. Một plugin được khai báo trong `pom.xml` nhưng goal không được gọi thì không tạo kết quả phân tích.

### 4.3. Kiểm tra exit code cùng log

Exit code bằng 0 có thể có nghĩa:

- Task đã chạy và không có lỗi vận hành.
- Không có finding blocking theo policy.
- Không có target để phân tích.
- Task được cấu hình skip.
- Tool tạo report nhưng warning không làm build fail.

Cần đọc log và report metadata để biết trường hợp nào. Exit code không thay thế số file, rule execution và completion status.

### 4.4. IDE và CI có thể gọi cấu hình khác nhau

IDE có thể dùng plugin riêng, JDK khác, profile mặc định khác hoặc chỉ phân tích file đang mở. CI có thể chạy task full project, nhưng cũng có thể dùng profile tối giản hoặc bỏ qua module.

So sánh command/task thực tế, tool/plugin version, JDK, config file, active profile, project/module scope, suppression/baseline, cache và incremental mode.

## 5. Kiểm tra đầu vào: scanner đã tìm thấy file nào?

Một trong những nguyên nhân phổ biến nhất của report rỗng là **file không nằm trong phạm vi scanner**.

### 5.1. Phân biệt source roots

Một dự án Java có thể có:

~~~text
src/main/java
src/test/java
src/integrationTest/java
src/generated/java
build/generated/sources/annotationProcessor/java/main
target/generated-sources/annotations
~~~

Scanner có thể chỉ quét `src/main/java`. Nếu code cần kiểm tra nằm ở source set khác, nó sẽ không xuất hiện trong report.

Hãy xác minh source roots trong cấu hình build và scanner, thay vì chỉ kiểm tra file có tồn tại trên ổ đĩa.

### 5.2. Kiểm tra module selection

Một lệnh Gradle/Maven có thể chỉ chạy một module hoặc một tập module được chọn. Ví dụ, build có 12 module nhưng command chỉ phân tích module `api`.

Ghi lại:

~~~text
Expected modules:
  api, domain, worker, ...

Selected modules:
  ...

Analyzed modules:
  ...

Skipped/excluded modules:
  ...
~~~

Nếu danh sách analyzed không bằng expected, phải giải thích chênh lệch trước khi xem report là đầy đủ.

### 5.3. Include/exclude patterns

Một cấu hình có thể chỉ chọn:

~~~text
**/src/main/java/**/*.java
~~~

Nhưng code thực tế nằm ở:

~~~text
**/src/integrationTest/java/**/*.java
~~~

Hoặc package bị loại bởi pattern rộng. Kiểm tra include/exclude cả ở build plugin lẫn scanner config. Một pattern exclude áp dụng sai có thể loại toàn bộ thư mục mà không tạo lỗi cú pháp.

### 5.4. File extension và generated source

Một tool source-based có thể chỉ nhận `.java`; một tool bytecode-based cần `.class`; một công cụ khác cần cả source lẫn bytecode để map vị trí.

Generated source có thể được tạo sau khi task scanner chạy. Nếu task dependency không yêu cầu generation trước, scanner có thể nhìn thấy **0 generated files** dù build cuối cùng tạo chúng.

Kiểm tra task ordering và output của generator. Không mặc định generated code được quét tự động.

## 6. Kiểm tra bytecode, compilation và classpath

Một số analyzer Java làm việc trên source; một số làm việc trên bytecode; một số cần cả hai. Thiếu bytecode là nguyên nhân thường gặp khi rule không có kết quả hoặc bỏ qua class.

### 6.1. Source-based analysis

Source-based analyzer thường cần source roots đúng, Java source level/parser hỗ trợ syntax, encoding/imports, symbol/type resolution và dependency classpath nếu rule cần hiểu API.

Không có source file phù hợp thì số target có thể bằng 0.

### 6.2. Bytecode-based analysis

Bytecode analyzer thường cần compiled classes hoặc JAR:

~~~text
build/classes/java/main
build/classes/java/test
target/classes
target/test-classes
~~~

Các đường dẫn là ví dụ; build output thực tế phụ thuộc plugin và cấu hình. Nếu chạy scanner trước compile, thư mục class có thể chưa tồn tại hoặc chứa bytecode cũ. Cần bảo đảm task analysis phụ thuộc đúng compile task và dùng artifact từ **cùng revision**.

### 6.3. Kiểm tra classpath và dependency

Thiếu classpath có thể làm analyzer không resolve được callee, annotation, framework type hoặc method model. Một số tool dừng scan; một số tiếp tục với trạng thái unknown/unresolved.

Kiểm tra dependency có được resolve không, version có đúng lockfile không, classpath/module path có được truyền cho scanner không, generated classes có nằm trong classpath không và dependency JAR có tương thích bytecode version không.

**Không resolve được một method không đồng nghĩa method đó không có luồng dữ liệu.**

### 6.4. JDK và Java source level

Scanner/parser cũ có thể không hiểu construct của Java version dự án dùng. Ví dụ source có record, pattern matching hoặc switch expression nhưng parser không hỗ trợ. Có thể scanner bỏ file, báo parse error hoặc không tạo AST đầy đủ.

Ghi rõ:

~~~text
JDK runtime:
Java source level:
Compiler --release / target:
Class file version:
Scanner supported language level:
~~~

Không nâng source level chỉ để làm scanner hết lỗi nếu điều đó làm thay đổi cách build thực tế. Hãy dùng phiên bản scanner hỗ trợ đúng toolchain.

## 7. Kiểm tra rule có được bật không

Sau khi xác nhận có input, kiểm tra **rule ID cụ thể** có được cấu hình chạy hay không.

Một tool có thể có hàng trăm rules nhưng profile hiện tại chỉ bật một nhóm. Việc plugin được cài không có nghĩa mọi rule đều active.

### 7.1. Phân biệt rule tồn tại và rule được thực thi

| Trạng thái | Ý nghĩa |
| --- | --- |
| Rule có trong tool | Engine biết rule đó |
| Rule có trong config | Có tham chiếu hoặc cấu hình rule |
| Rule enabled | Profile yêu cầu chạy rule |
| Rule executed | Scanner thực sự đánh giá rule trên target |
| Rule produced finding | Có vi phạm thỏa điều kiện rule |
| Finding visible | Report không bị filter/suppress |

Các bước này khác nhau. Nếu chỉ kiểm tra file cấu hình có tên rule, chưa đủ chứng minh rule đã được chạy.

### 7.2. Kiểm tra rule ID chính xác

Rule ID có thể phân biệt chữ hoa/chữ thường, có namespace hoặc thay đổi giữa phiên bản. Hãy lấy ID từ tài liệu/log/report của **đúng phiên bản** đang chạy.

Ví dụ khái niệm:

~~~text
Rule family: nullness
Rule ID: possible-null-dereference
Profile: security-and-correctness
Expected state: enabled
~~~

Đừng tìm một tên rule gần giống rồi cho rằng đó là cùng thuộc tính.

### 7.3. Severity không phải trạng thái enable

Một rule có thể được bật nhưng severity thấp hoặc chỉ tạo informational finding. Một quality gate chỉ chặn severity từ High trở lên có thể không fail build dù rule đã phát hiện.

Phân biệt detection enable/disable, severity mapping, confidence threshold, build failure threshold và report display filter.

Không thấy build fail không có nghĩa rule không chạy.

## 8. Kiểm tra cấu hình và profile thực tế

Một file config đúng trong repository không đảm bảo scanner đã nạp file đó.

Nguồn cấu hình có thể đến từ build plugin configuration, file ruleset trong repository, CLI arguments, environment variables, IDE workspace settings, CI variables, organization/server profile hoặc default configuration của tool.

### 8.1. Cấu hình minh họa cho Checkstyle

Một ruleset Checkstyle tối giản có thể khai báo check bên trong `TreeWalker`:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="UnusedImports"/>
    </module>
</module>
~~~

Ví dụ này minh họa một check source-level. Nó không bật mọi rule bug/security và không thay thế taint analysis. Nếu scanner chạy Checkstyle với ruleset chỉ chứa `UnusedImports`, không nên kỳ vọng nó báo SQL injection hoặc nullness như một SAST/data-flow engine.

### 8.2. Cấu hình profile bị ghi đè

Một số hệ thống có thứ tự ưu tiên giữa CLI, project config và server profile. Ví dụ, file local bật rule nhưng CI truyền profile khác; kết quả thực tế theo profile CI.

Kiểm tra log startup để tìm:

- Đường dẫn config được nạp.
- Profile name và version.
- Rule count/enabled count.
- CLI overrides.
- Environment-specific overrides.
- Warning về config không hợp lệ hoặc rule không tồn tại.

### 8.3. Kiểm tra config parsing

Một file config có thể tồn tại nhưng chứa lỗi hoặc tham chiếu sai rule. Scanner có thể dừng ngay, bỏ qua rule lỗi, dùng default config hoặc tiếp tục nhưng ghi warning.

Hãy tìm các log như `unknown rule`, `invalid configuration`, `cannot load ruleset`, `profile not found` hoặc thông báo tương đương theo tool. Không giả định default profile là profile mong muốn.

## 9. Rule có chạy nhưng điều kiện không được thỏa

Ngay cả khi rule enabled và có input, rule vẫn có thể không phát finding vì điều kiện phát hiện không xuất hiện.

Ví dụ rule SQL injection cần source không tin cậy tới sink SQL qua một đường chưa được xử lý an toàn. Một method chỉ có chuỗi SQL hằng không thỏa thuộc tính đó.

### 9.1. Kiểm tra source, propagation và sink

Với taint rule, xác minh:

- Source có được nhận diện?
- Dữ liệu có được theo dõi qua assignment/return/field không?
- Call graph có bao gồm callee không?
- Sink API có được model đúng?
- Sanitizer/validator có đang được nhận diện quá rộng?
- Có guard/path condition loại đường không?
- Có context/alias sensitivity cần thiết không?

Một source không được model hoặc sink không được nhận diện có thể làm rule im lặng dù code có rủi ro.

### 9.2. Nullness rule cần trạng thái tại đúng program point

~~~java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

Đây là trường hợp không nên báo NPE tại dereference nếu analyzer hiểu guard.

Ngược lại:

~~~java
static int unsafeLength(String value) {
    int length = value.length();
    if (value == null) {
        return 0;
    }
    return length;
}
~~~

Guard đến sau dereference; rule phù hợp phải xem đường nguy hiểm trước guard. Hai mẫu này là positive/negative controls hữu ích.

### 9.3. Đừng nới điều kiện để ép scanner tạo warning

Nếu rule không báo trên fixture, đừng ngay lập tức thay ground truth hoặc tắt guard trong code thật. Xác minh input, scope, rule, model và oracle trước. Mục tiêu là hiểu nguyên nhân, không phải tạo warning bằng mọi giá.

## 10. Suppression, baseline và report filters

Finding có thể được tạo trong quá trình phân tích nhưng không xuất hiện trong report mà developer đang xem.

### 10.1. Suppression

Các hình thức thường gặp:

- Annotation suppression.
- Comment suppression.
- File/package/module suppression.
- Server-side issue status.
- Rule-specific exclusion.
- Organization policy.

Kiểm tra suppression ở vị trí finding, parent scope và config dùng trong CI. Suppression có thể được kế thừa từ package hoặc module, không chỉ ở dòng code.

### 10.2. Baseline

Baseline có thể ẩn findings đã tồn tại từ trước và chỉ hiển thị findings mới. Nếu toàn bộ findings hiện tại đều nằm trong baseline, report incremental có thể rỗng dù raw analysis có nhiều vấn đề.

Xác minh baseline file/version, revision dùng để tạo baseline, matching/fingerprint policy, findings bị đánh dấu existing/accepted và chế độ `new code only`.

Baseline không chứng minh findings cũ đã được sửa.

### 10.3. Severity/confidence filters

Một report chỉ hiển thị High/Critical có thể không chứa findings Medium/Low. Rule vẫn có thể chạy và tạo kết quả ở mức thấp hơn.

Kiểm tra minimum severity, confidence threshold, category filter, file/path filter, new-code filter, maximum findings/report limit và UI filter đang được chọn.

### 10.4. Report output và report view khác nhau

Có thể scanner ghi raw report ở một đường dẫn nhưng IDE/CI hiển thị một report khác hoặc một bản đã filter. Hãy xác minh report path, timestamp, revision và run ID. Không kết luận raw findings bằng 0 chỉ từ màn hình dashboard.

## 11. Kiểm tra parse, resolution và completeness

Scanner có thể xử lý một phần code nhưng bỏ qua file do parser hoặc resolver.

### 11.1. Những dấu hiệu cần tìm trong log

Tùy công cụ, tìm thông báo tương đương:

~~~text
No source files found
No classes to analyze
0 files included
Skipping analysis task
Rule disabled
Unknown rule ID
Unable to load ruleset
Parse error
Unsupported class file version
Missing classpath entry
Unresolved method/type
Analysis timed out
Partial analysis
Report generation skipped
~~~

Các chuỗi này chỉ là ví dụ tìm kiếm; thông điệp chính xác phụ thuộc tool/version.

### 11.2. Parse error có thể làm mất file

Một file không parse được có thể bị bỏ qua hoặc làm task fail. Nếu chỉ nhìn số findings mà không xem file parse errors, report rỗng có thể bị hiểu nhầm.

Đếm files discovered, files parsed successfully, parse failures, files skipped, classes loaded, unresolved symbols và rules executed.

### 11.3. Timeout và partial analysis

Một solver hoặc interprocedural analysis có thể hết timeout trước khi hoàn tất. Một số tool vẫn xuất report với phần đã xử lý.

Kiểm tra global timeout, per-file/per-method timeout, solver query timeout, loop/path/context limits, truncated path/state counts và completion flag.

**Partial report không phải bằng chứng rằng những phần chưa phân tích không có lỗi.**

## 12. Đọc số liệu scan để xác nhận đầu vào

Nếu tool xuất scan summary, hãy lưu các con số:

~~~text
Run ID:
Revision:
Expected source files/classes:
Discovered files/classes:
Successfully parsed/analyzed:
Skipped:
Parse errors:
Unresolved types/methods:
Enabled rules:
Executed rules:
Findings before filters:
Findings after filters:
Timeouts/truncations:
Completion status:
Report path:
~~~

Nếu scanner không cung cấp những metric này, dùng log/debug output hoặc build metadata để xác minh tương ứng. Ghi rõ trường nào không có sẵn, không tự điền 0.

### 12.1. Một ví dụ phân tích số liệu

~~~text
Expected Java files:       240
Discovered Java files:       0
Parsed files:                0
Rules enabled:              35
Findings:                    0
Task status:            SUCCESS
~~~

Kết luận: **zero input**, không phải scan sạch. Kiểm tra source root, include pattern, module selection hoặc task invocation.

Ví dụ khác:

~~~text
Expected Java files:       240
Discovered Java files:     240
Parsed files:              240
Rules enabled:               0
Findings:                    0
Task status:            SUCCESS
~~~

Kết luận: input có nhưng không có rule được bật. Kiểm tra profile/ruleset/config precedence.

## 13. Dùng positive control để kiểm chứng rule

Một **positive control** là fixture đã biết có vi phạm và phải tạo finding khi scanner, rule và scope được cấu hình đúng.

Ví dụ NPE trực tiếp:

~~~java
final class NullPositiveControl {
    static int run() {
        String value = null;
        return value.length(); // EXPECT: null-dereference finding
    }
}
~~~

Nếu scanner không báo, kiểm tra theo thứ tự:

1. Fixture có nằm trong source set/target không?
2. File có parse/compile được không?
3. Rule nullness có enabled/executed không?
4. Rule profile có lọc category/severity không?
5. Finding có bị suppression/baseline không?
6. Rule có hỗ trợ kiểu phân tích này không?
7. Log có resolution error/timeout không?
8. Oracle có khớp rule ID/location của phiên bản đang chạy không?

### 13.1. Positive control phải nằm trong phạm vi hỗ trợ

Nếu tool chỉ phân tích bytecode, hãy compile fixture và cung cấp class output. Nếu rule cần source model cho HTTP, fixture phải dùng entry point hoặc model được cấu hình đúng. Không dùng fixture ngoài capability đã công bố rồi kết luận tool bị lỗi.

### 13.2. Positive control không thay thế benchmark

Một fixture đơn giản xác minh đường chạy của rule, nhưng không chứng minh recall tốt trên toàn dự án. Cần cả regression corpus và benchmark có nhãn phù hợp.

## 14. Dùng negative control để phát hiện rule quá rộng

Negative control là fixture đã xác minh không có vi phạm thuộc tính đang kiểm tra.

Ví dụ null guard:

~~~java
final class NullNegativeControl {
    static int run(String value) {
        if (value == null) {
            return 0;
        }
        return value.length(); // EXPECT: no null-dereference finding
    }
}
~~~

Nếu rule báo, kiểm tra liệu finding là false positive do guard không được nhận diện, rule khác báo tại cùng dòng, contract/annotation bị hiểu sai, fixture thực sự có side effect/alias làm thay đổi giả định hoặc oracle ghép nhầm finding.

### 14.1. Cặp positive/negative giúp phân biệt

~~~java
static int unsafe(String value) {
    return value.length();
}

static int safe(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

Một rule không báo cả hai có thể đang disabled hoặc thiếu capability. Rule báo cả hai có thể quá thô hoặc không hiểu guard. Rule chỉ báo unsafe là hành vi kỳ vọng trong phạm vi ví dụ.

## 15. Tạo fixture taint để kiểm tra source/sink model

Positive SQL injection control:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPositiveControl {
    static void run(Statement statement, String requestName)
            throws SQLException {
        String query =
                "SELECT id FROM users WHERE name = '" + requestName + "'";
        statement.executeQuery(query);
    }
}
~~~

Giả định `requestName` là untrusted source được model.

Negative control dùng value binding:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class SqlNegativeControl {
    static void run(Connection connection, String requestName)
            throws SQLException {
        String query = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(query)) {
            statement.setString(1, requestName);
            statement.executeQuery();
        }
    }
}
~~~

Nếu cả hai đều không báo, kiểm tra source/sink models, rule activation và task scope. Nếu cả hai đều báo, kiểm tra sanitizer/parameter-binding model và rule semantics.

### 15.1. Model sai có thể tạo kết quả rỗng

Một model có thể vô tình đánh dấu API nguồn là trusted, sink là safe hoặc mọi giá trị đã được sanitize. Đọc model đang nạp và version; đừng chỉ xem file model trong repository mà bỏ qua profile/runtime override.

## 16. Kiểm tra rule config với một rule đơn lẻ

Khi nghi ngờ ruleset lớn bị sai, tạo một **minimal test configuration** chỉ bật một rule cần xác minh, trên một fixture nhỏ.

Quy trình:

1. Dùng một fixture dương đã xác minh.
2. Tạo config tối thiểu theo cú pháp chính thức của đúng tool.
3. Chỉ bật rule ID cần kiểm tra.
4. Chạy đúng scanner task trên fixture.
5. Xác nhận log cho biết rule được nạp và thực thi.
6. Kiểm tra raw report và primary location.
7. Thêm negative control.
8. Sau khi xác nhận, đưa cấu hình trở lại profile dự án và kiểm tra precedence.

Cấu hình tối thiểu giúp cô lập lỗi nhưng không chứng minh profile production đang nạp cùng config. Bước cuối cùng phải xác minh **cấu hình thực tế**.

## 17. Cache và incremental mode có thể làm kết quả cũ

Một số scanner tái sử dụng AST, bytecode index, method summaries hoặc finding cache. Nếu cache key/invalidation không đúng, kết quả có thể stale.

Khi nghi ngờ cache:

- So run incremental với full scan trên cùng revision.
- Kiểm tra cache metadata/version.
- Xác minh dependency/rule/model changes có invalidate đúng không.
- Xem log cache hit/miss và file invalidated.
- Thực hiện một lần chạy không dùng scanner cache theo cách tool hỗ trợ.

Không xóa toàn bộ build cache hoặc thư mục dự án một cách tùy tiện trước khi lưu log; có thể làm mất bằng chứng để tái hiện. Ưu tiên thao tác cache **có phạm vi và có thể hoàn tác**.

## 18. Khác biệt giữa IDE, local build và CI

Nếu IDE có finding nhưng CI không có, hoặc ngược lại, so sánh các biến:

| Biến | IDE | Local build | CI |
| --- | --- | --- | --- |
| JDK | Có thể dùng JDK IDE chọn | Shell JDK | Runner JDK |
| Source roots | Project model | Build config | Build/profile CI |
| Rule profile | Workspace/server | Local file | CI variable/server |
| Scanner version | IDE plugin | Build plugin | Pinned plugin/image |
| Classpath | IDE index | Resolved dependencies | CI-resolved dependencies |
| Suppression | Editor/project | Build config | Server policy |
| Scope | File/project mở | Module command | CI matrix/module selection |
| Cache | IDE index | Local cache | Remote/fresh runner |

### 18.1. Kiểm tra effective configuration ở cả ba nơi

Không chỉ so tên file config. So **giá trị sau khi merge/override** và phiên bản rule. Nếu tool có lệnh xuất effective config, dùng nó. Nếu không, lấy startup logs và task debug output.

### 18.2. Kiểm tra case-sensitive paths

CI chạy Linux có thể phân biệt chữ hoa/chữ thường trong path, trong khi môi trường Windows local không phân biệt. Một source root hoặc config path viết sai casing có thể hoạt động local nhưng không được tìm thấy trong CI.

### 18.3. Không sửa code để bù cấu hình scanner sai

Nếu CI không quét module vì source root sai, việc chuyển file hoặc thêm annotation suppression không giải quyết nguyên nhân. Trước tiên khôi phục đúng scope/config; sau đó mới xử lý finding thật.

## 19. Report rỗng: kiểm tra đầu ra và UI

Đôi khi scanner chạy và tạo raw report, nhưng người dùng không thấy vì report path, format hoặc upload step.

Kiểm tra:

- Report file có được tạo không?
- Timestamp có khớp run hiện tại?
- Revision/run ID có khớp không?
- File có size bằng 0 hay chỉ không có findings?
- CI artifact có được upload?
- Dashboard có đọc đúng project/branch?
- UI có filter category/severity/new-code?
- Có phân trang hoặc giới hạn số findings?
- Raw report và normalized report có khác nhau?

### 19.1. Phân biệt empty file và empty result

- **Không có report file:** có thể task không chạy hoặc output path sai.
- **Report file 0 byte:** có thể lỗi ghi, process dừng hoặc tool không tạo nội dung.
- **Report hợp lệ với 0 diagnostics:** có thể scan sạch hoặc zero input/rule.
- **Report có diagnostics nhưng UI rỗng:** có thể upload, mapping, branch hoặc filter.

Hãy mở artifact raw nếu có quyền và đối chiếu metadata, thay vì chỉ nhìn dashboard.

## 20. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Task success, 0 files | Source roots/include sai | File discovery và source sets |
| Có source nhưng 0 class | Chưa compile hoặc output path sai | Task dependency/compiled output |
| Có files, 0 enabled rules | Profile/ruleset rỗng | Effective config/rule count |
| Rule có trong config nhưng không chạy | ID sai/version mismatch/override | Startup log và rule execution |
| Local có warning, CI không | JDK/profile/scope khác | Effective config và task graph |
| Raw report có finding, UI không | Filter/upload/branch mapping | Raw vs displayed report |
| Finding cũ biến mất | Baseline/new-code/suppression | Baseline match và suppression |
| Security rule không báo | Source/sink model thiếu | Entry point, propagation, sink |
| Một số file bị skip | Parse/unsupported syntax | Parse errors/language level |
| Scan nhanh bất thường | Input rỗng, task skip, timeout | Files analyzed/completeness |
| Sau incremental không có finding | Cache/invalidation sai | So full scan cùng revision |
| Build xanh dù rule có warning | Gate threshold không chặn | Severity/quality gate |
| CI không tìm config | Path/casing/working directory | Resolved config path |
| Report thuộc revision cũ | Artifact stale | Commit/run ID/timestamp |

## 21. Quy trình tái hiện tối thiểu

Khi sự cố khó tái hiện, tạo một sample nhỏ trong test fixture hoặc workspace thử nghiệm **theo quy trình của dự án**:

1. Một file Java biên dịch được.
2. Một lỗi rõ ràng mà rule phải phát hiện.
3. Một trường hợp an toàn tương ứng.
4. Một config tối thiểu bật đúng rule.
5. Một source root/bytecode target rõ.
6. Một command scanner xác định.
7. Một report output path riêng.
8. Log và metadata ghi lại tool/JDK/version.

Không đưa fixture thử nghiệm vào production module chỉ để ép CI báo warning. Dùng source set riêng hoặc harness chính thức để tránh làm nhiễu baseline và chất lượng dự án.

### 21.1. Nếu fixture tối thiểu chạy được

Khi fixture dương báo đúng nhưng project thật không có finding, vấn đề có thể nằm ở scope/project configuration, source/sink/library model, build task ordering, baseline/filter hoặc path complexity/capability.

Khi fixture dương cũng không báo, tập trung vào rule enablement, config loading, tool/version support, scanner execution và rule implementation/capability.

### 21.2. Nếu fixture tối thiểu không compile

Giải quyết lỗi fixture/toolchain trước. Một parser error không cung cấp bằng chứng về khả năng nullness/taint. Nếu mục tiêu là kiểm tra parser compatibility, hãy dùng oracle riêng cho parse error.

## 22. Khi nào nên coi zero findings là kết quả hợp lệ?

Chỉ sau khi xác nhận:

- Scanner task/process đã thực thi.
- Revision và tool version đúng.
- Expected scope và analyzed scope khớp.
- Source/bytecode/classpath hợp lệ.
- Rule cần thiết được enable và thực thi.
- Không có suppression/filter/baseline ngoài dự kiến.
- Không có parse/resolution/timeout/truncation ảnh hưởng target.
- Report raw được tạo và gắn đúng run.
- Positive controls của rule/profile đạt.
- Kết luận chỉ giới hạn trong **thuộc tính và phạm vi đã kiểm tra**.

Ngay cả khi tất cả điều kiện đạt, kết luận phù hợp vẫn là:

> Không có finding được rule/profile đã chạy phát hiện trong phạm vi và revision đã phân tích.

Không suy rộng thành “project không có bug” hoặc “không có lỗ hổng bảo mật”.

## 23. Ghi lại bằng chứng trước khi sửa cấu hình

Một ticket troubleshooting hữu ích cần lưu:

~~~text
Symptom:
  No findings in current report

Repository revision:
Build command and task:
Scanner/plugin version:
JDK/source level:
Active profile/rule IDs:
Expected and analyzed source roots:
Expected and analyzed files/classes:
Classpath/dependency snapshot:
Raw report path and timestamp:
Filters/suppressions/baseline:
Parse/resolution/timeout logs:
Completion status:
Positive-control result:
Negative-control result:
Root cause:
Corrective change:
Verification after change:
~~~

Nếu chỉ ghi “scanner không hoạt động” hoặc “không có warning”, người xử lý sau khó tái hiện và có thể lặp lại các thao tác không cần thiết.

## 24. Bài tập thực hành có đáp án

### Bài A — Task success nhưng 0 files

Log cho biết:

~~~text
Task completed successfully
Discovered files: 0
Analyzed files: 0
Findings: 0
~~~

**Câu hỏi:** Có thể kết luận project sạch không?

**Đáp án:** Không. Đây là zero input. Kiểm tra source roots, include patterns, module selection và task invocation.

### Bài B — Có file nhưng rule count bằng 0

~~~text
Discovered files: 180
Parsed files: 180
Enabled rules: 0
Findings: 0
~~~

**Đáp án:** Rule chưa được bật hoặc profile không chứa rule. Kiểm tra effective config và active profile.

### Bài C — Build xanh nhưng warning không xuất hiện

Scanner chạy nhưng gate chỉ fail với Critical, trong khi rule tạo Medium findings.

**Đáp án:** Rule có thể đã chạy. Build xanh do failure threshold, không phải rule disabled. Mở raw report và kiểm tra severity policy.

### Bài D — Local báo, CI không báo

Local dùng JDK 17 và profile security; CI dùng profile fast và chỉ quét module api.

**Đáp án:** Đây là configuration/scope drift. So effective profile, JDK, task graph và analyzed modules trước khi so finding counts.

### Bài E — Rule config có tên nhưng không execute

Ruleset chứa rule ID, log báo `unknown rule`.

**Đáp án:** Có thể ID không hợp lệ hoặc đã đổi theo version. Dùng rule ID được hỗ trợ bởi đúng phiên bản và xác nhận startup log sau khi sửa.

### Bài F — Finding có trong raw report nhưng dashboard rỗng

**Đáp án:** Kiểm tra upload, branch/project mapping, UI filters, report parser và run ID. Không thay rule vì detection đã có trong raw report.

### Bài G — Security rule không báo SQL injection

Fixture nối HTTP input vào `Statement.executeQuery`, nhưng source chưa được khai báo trong model.

**Đáp án:** Rule có thể không nhận diện source. Cấu hình source model/entry point phù hợp, sau đó chạy positive và PreparedStatement negative controls.

### Bài H — Bytecode scanner chạy trước compile

Scanner log `No classes to analyze`, trong khi source Java có đầy đủ.

**Đáp án:** Scanner cần compiled classes. Bảo đảm task phụ thuộc compile đúng source set và dùng output từ revision hiện tại.

### Bài I — Sau upgrade scanner, số finding bằng 0

Cùng project trước upgrade có 50 findings; sau upgrade report rỗng, log cho biết ruleset không load được.

**Đáp án:** Đây là configuration failure, không phải chất lượng code cải thiện. Sửa ruleset/version compatibility và chạy lại positive controls.

### Bài J — Baseline ẩn toàn bộ findings

Raw report có 32 findings nhưng UI new issues bằng 0.

**Đáp án:** Có thể cả 32 finding đã match baseline. Chúng chưa được chứng minh resolved. Kiểm tra baseline và trạng thái existing/new.

### Bài K — Scan timeout

Scanner phân tích 90/100 files rồi timeout; report có 0 findings.

**Đáp án:** Incomplete scan. Kiểm tra 10 files chưa phân tích và timeout; không kết luận sạch.

### Bài L — Positive control không báo

Fixture `String value = null; return value.length();` không tạo finding, dù file đã parse.

**Đáp án:** Kiểm tra rule enablement/execution, profile, model, rule capability, suppression và raw report. Nếu rule được yêu cầu hỗ trợ local nullness mà vẫn không báo trong cấu hình tối thiểu, tạo reproduction và điều tra rule.

### Bài M — Negative control bị báo

Fixture có guard null trước `value.length()`, nhưng scanner vẫn báo.

**Đáp án:** Kiểm tra primary location, rule ID, side effects, path sensitivity và guard refinement. Nếu ground truth đúng, đây có thể là false positive.

### Bài N — Incremental scan rỗng, full scan có finding

**Đáp án:** Kiểm tra cache/invalidation và dependency graph. So kết quả cùng revision; incremental mode phải không làm mất finding thuộc phạm vi cần phân tích.

### Bài O — Xác định trạng thái đúng

Một run có source files hợp lệ, rule enabled, scanner completed, raw report hợp lệ và positive control pass. Report không có finding cho module đang xét.

**Đáp án:** Có thể kết luận zero findings **trong phạm vi module, rule/profile và revision đã phân tích**. Không khẳng định toàn bộ project không có lỗi.

## 25. Checklist chẩn đoán nhanh

1. Task/process scanner có thực sự chạy?
2. Đúng command, revision, tool version và JDK?
3. Đúng module/source set/generated sources?
4. Có file/class được phát hiện và parse thành công?
5. Bytecode có được build từ đúng revision nếu cần?
6. Classpath/dependency/model có đầy đủ?
7. Rule ID chính xác có nằm trong active profile?
8. Log xác nhận rule được load/executed?
9. Severity/confidence threshold có ẩn finding?
10. Suppression, baseline và report filters có đang áp dụng?
11. Parse/resolution/unsupported-version errors có xuất hiện?
12. Timeout, truncation, skipped targets có làm scan incomplete?
13. Raw report có đúng run/revision và có được upload?
14. Positive control có tạo finding?
15. Negative control có tránh finding?
16. Incremental result có khớp full scan tham chiếu?
17. Sau sửa cấu hình, có lưu evidence và tái hiện được không?

## 26. Ghi nhớ

- **Zero findings, zero input, rule disabled, filtered output và incomplete scan là những trạng thái khác nhau.**
- **Build thành công không chứng minh scanner/task đã chạy**, và exit code 0 không đồng nghĩa không có warning.
- Kiểm tra đầu vào từ source roots, module, source sets, generated files tới compiled classes và classpath.
- **Rule tồn tại trong tool/config không đồng nghĩa rule đã được enable và execute** trên target.
- Kiểm tra effective profile, config precedence, severity threshold, suppression, baseline và UI/report filters.
- Đọc log về parse, resolution, unsupported bytecode, timeout, skipped files và scan completeness.
- Dùng **positive control** để chứng minh đường phát hiện hoạt động, và **negative control** để kiểm tra rule không báo quá rộng.
- So sánh IDE, local build và CI bằng JDK, scope, rule profile, model và version thực tế.
- Chỉ kết luận zero findings khi scanner đã phân tích đầy đủ phạm vi cần thiết và kết quả được xác minh; kết luận luôn giới hạn theo rule và khả năng của công cụ.
