# Rà soát chính sách khi nâng công cụ, JDK hoặc framework

## 1. Vì sao nâng phiên bản có thể làm thay đổi chính sách phân tích?

Một dự án Java lâu năm đã dùng cùng bộ quy tắc phân tích tĩnh trong nhiều năm. CI chạy ổn định, baseline đã có và các nhóm quen với mức cảnh báo. Khi nâng analyzer, JDK hoặc framework, nhóm có thể thấy warning mới xuất hiện dù commit ứng dụng không đổi; warning cũ biến mất hoặc đổi vị trí; rule ID, severity hay fingerprint thay đổi; một API hoặc annotation được hiểu khác; bytecode mới không được analyzer cũ hỗ trợ; hoặc thời gian scan tăng khiến CI timeout.

Nếu coi đây chỉ là thao tác đổi số phiên bản, nhóm có thể vô tình tắt rule quan trọng, làm baseline mất ý nghĩa hoặc chặn developer bằng hàng loạt cảnh báo chưa được phân loại.

Bài **“Rà soát chính sách khi nâng công cụ, JDK hoặc framework”** thuộc chương **Áp dụng dự án cũ** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần giúp người học hiểu phân tích tĩnh source và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, rule phát hiện lỗi và nguy cơ bảo mật, cách đọc cảnh báo/false positive và tích hợp analyzer vào IDE, build, CI. Bài này tập trung vào việc **giữ chính sách chất lượng và bảo mật nhất quán trong codebase legacy khi nền tảng phân tích hoặc môi trường chạy thay đổi**.

Sau bài học, người học có thể:

1. Phân biệt **chính sách phân tích** với cấu hình cụ thể của một phiên bản tool.
2. Kiểm kê ruleset, severity, baseline, suppression, exclusions, quality gates và phạm vi build hiện tại.
3. Đánh giá tác động riêng của nâng analyzer, JDK/compiler và framework/dependency.
4. Nhận diện thay đổi rule ID, default profile, semantics, source/sink model, bytecode support và fingerprint.
5. Thiết kế phép so sánh có đối chứng để tách ảnh hưởng của code change và tool/platform change.
6. Di chuyển baseline và suppression có kiểm soát, giữ lịch sử và lý do ngoại lệ.
7. Triển khai staged rollout: thử nghiệm, chạy shadow, triage, gate theo code mới và mở rộng dần.
8. Xác minh kết quả qua fixture, regression tests, scan completion và báo cáo migration.

## 2. Chính sách và cấu hình là hai lớp khác nhau

**Chính sách** nói tổ chức muốn bảo vệ điều gì và chấp nhận rủi ro ở mức nào. **Cấu hình** diễn đạt chính sách đó bằng các rule, profile, mức severity, exclusions và cách build gọi công cụ.

Ví dụ một chính sách:

```text
Mục tiêu:
  - Không đưa SQL injection đã xác minh vào release.
  - Phát hiện null dereference có thể gây lỗi production.
  - Không tạo thêm resource leaks mới.
  - Giữ feedback đủ nhanh để developer xử lý trong pull request.

Phạm vi:
  - Mã Java do dự án sở hữu.
  - Các module production và entry points của ứng dụng.

Ngoại lệ:
  - Phải có owner, lý do, phạm vi và ngày xem xét lại.
```

Một phiên bản analyzer có thể biểu diễn chính sách bằng rule ID khác phiên bản trước. Vì thế, **không nên để tên profile hay danh sách rule IDs trở thành toàn bộ chính sách**. Hãy lưu ý định ở mức category, rủi ro, scope và hành vi mong muốn; sau đó ánh xạ sang cấu hình của từng phiên bản.

| Thành phần chính sách | Câu hỏi cần trả lời |
| --- | --- |
| Mục tiêu | Những loại defect/security risk nào cần kiểm soát? |
| Phạm vi | Module, source set, generated code và dependencies nào thuộc scope? |
| Rules | Rule/category nào bắt buộc, khuyến nghị hoặc chỉ để tham khảo? |
| Severity | Mức tác động nào phải block, cảnh báo hoặc triage? |
| Confidence | Finding cần bằng chứng tới mức nào để fail gate? |
| Baseline | Nợ cũ được theo dõi và giới hạn ra sao? |
| Suppression | Ai có quyền miễn trừ, ở phạm vi nào và trong bao lâu? |
| Gate | Điều kiện nào làm build fail, warn hoặc incomplete? |
| Review | Ai sở hữu rule, model, ngoại lệ và lịch rà soát? |
| Evidence | Cần lưu report, version, classpath và scan status nào? |

## 3. Bốn loại thay đổi cần phân biệt

Khi một lần nâng cấp kéo theo nhiều thành phần, hãy phân loại:

1. **Analyzer/tool change:** engine, plugin, ruleset, parser, default profile, report format.
2. **JDK/compiler change:** runtime của analyzer, source language level, compiler, target bytecode, API và annotations.
3. **Framework/dependency change:** API, annotations, proxy/DI, lifecycle, source/sink/sanitizer models.
4. **Application code change:** logic, contracts, call graph, heap effects và module structure.

Một pull request có thể thay cả bốn. Nếu không tách, nhóm khó biết warning mới đến từ bug trong code, rule mới, model mới hay môi trường mới.

### Không đồng nhất JDK chạy analyzer và JDK mục tiêu

Một công cụ có thể chạy trên một JDK nhưng phân tích source/bytecode được biên dịch theo target khác, tùy hỗ trợ của tool. Khi nâng JDK, ghi rõ:

- JDK chạy Maven/Gradle/analyzer.
- JDK compiler/toolchain.
- Java language level và tùy chọn **--release** hoặc source/target tương ứng.
- Bytecode/classfile version được tạo.
- JDK/API được dùng để resolve symbols.

“Đã nâng lên Java 21” chưa đủ để biết analyzer đang parse source Java 21, đọc classfile version nào và resolve API từ JDK nào.

## 4. Kiểm kê trạng thái hiện tại trước khi nâng cấp

Không bắt đầu bằng việc bật một profile mới rồi so số warning. Trước hết hãy ghi lại trạng thái cũ:

```text
Project / repository:
Baseline commit:
Analyzer engine and plugin versions:
JDK running the build:
Compiler toolchain / --release:
Framework and dependency versions:
Enabled rule IDs / profiles:
Required policy categories:
Severity and confidence mapping:
Suppressions and exclusions:
Baseline reference:
Modules / source sets / generated code:
Classpath and module path:
CI tasks and completion status:
Raw reports and timestamps:
```

Đây là **inventory mẫu**, không phải định dạng bắt buộc của tool. Nếu không biết một trường, ghi rõ **unknown** hoặc **not recorded**. Không suy đoán version hay scope từ tên file.

### Thu thập cấu hình đang thực sự chạy

Kiểm tra:

- Plugin/version trong POM hoặc Gradle build scripts.
- Effective Maven POM và active profiles.
- Gradle task graph và resolved dependencies.
- File cấu hình analyzer mà build thực sự đọc.
- Rule profile ở server/dashboard nếu có.
- Các command/flags do CI truyền vào.
- Environment variables và toolchains có ảnh hưởng.
- Raw report của lần scan hoàn tất gần nhất.

Một file cấu hình trong repository có thể không phải cấu hình đang chạy nếu CI override bằng profile, config store hoặc command-line options.

## 5. Chốt baseline có thể tái lập

Baseline là điểm tham chiếu để phân biệt nợ cũ và thay đổi mới. Trước khi nâng cấp, cần có:

1. Commit cụ thể.
2. Tool/plugin version cụ thể.
3. JDK, compiler target và dependency graph.
4. Ruleset/profile, severity và exclusions.
5. Scope các module/source sets.
6. Trạng thái scan hoàn tất.
7. Raw report và bản đã triage nếu có.
8. Danh sách suppression/accepted risk và owner.

**Không dùng một report từ scan lỗi hoặc thiếu module làm baseline hoàn chỉnh.** Nếu scan cũ không có đủ dữ liệu, ghi rõ baseline là partial và xác định phần nào cần quét lại.

### Baseline không phải suppression

- **Baseline:** snapshot các findings đã tồn tại tại một commit/tool configuration.
- **Suppression:** chỉ thị hoặc cấu hình loại trừ một finding/rule khỏi một kết quả theo phạm vi cụ thể.
- **Accepted risk:** quyết định có người chịu trách nhiệm rằng rủi ro được chấp nhận tạm thời hoặc có điều kiện.

Ba khái niệm này có thể liên quan nhưng không thay thế nhau. Xóa một finding khỏi baseline không sửa code; thêm suppression không chứng minh finding là false positive.

## 6. Đọc thay đổi khi nâng analyzer

Một bản nâng cấp có thể thay đổi:

- Bộ parser và hỗ trợ syntax/classfile mới.
- Rule được thêm, xóa, đổi tên hoặc chia thành nhiều rule.
- Rule cũ đổi logic, threshold hoặc severity mặc định.
- Type inference, nullness contracts và interprocedural summaries.
- Framework/library models.
- Cách tính fingerprint và source location.
- Report schema, SARIF output hoặc API tích hợp.
- Cache schema, task behavior và hiệu năng.

| Hạng mục | Câu hỏi |
| --- | --- |
| Added rules | Rule mới có phù hợp policy và có cần gate ngay không? |
| Removed/renamed rules | Có rule bắt buộc nào bị mất hoặc đổi ID? |
| Changed semantics | Rule có đổi cách nhận diện hoặc assumptions không? |
| Severity defaults | Mức độ có thay đổi mà không sửa cấu hình không? |
| Suppression syntax | Annotation/comment/config cũ còn được nhận không? |
| Baseline fingerprint | Có thể so finding cũ/mới ổn định không? |
| Input support | JDK, bytecode, annotation, framework nào mới được hỗ trợ? |
| Output format | Adapter/dashboard có đọc được report mới không? |
| Performance | Thời gian, bộ nhớ, timeout và cache có đổi không? |

Release notes là nguồn quan trọng nhưng không thay thế thử nghiệm trên codebase thật. Rule mới có thể tạo giá trị trong một module và noise trong module khác.

## 7. Thay đổi rule IDs và profile

Rule ID có thể được:

- Giữ nguyên nhưng semantics thay đổi.
- Đổi tên hoặc namespace.
- Chia một rule tổng quát thành nhiều rule chuyên biệt.
- Gộp nhiều rule cũ.
- Chuyển từ default profile sang profile tùy chọn.
- Thay đổi mức severity hoặc trạng thái deprecated.

Khi đó, baseline/suppression theo rule ID cũ có thể không match với rule mới.

### Tạo bảng ánh xạ migration

| Rule/category cũ | Rule/category mới | Quan hệ | Hành động |
| --- | --- | --- | --- |
| Legacy null check | Null dereference rule A | Tương đương một phần | Kiểm tra findings và suppressions |
| Generic SQL rule | SQL construction + taint rule | Một thành nhiều | Triage lại source/sink và baseline |
| Old resource rule | Resource ownership rule | Semantics thay đổi | Chạy fixtures và review false positives |
| Deprecated API rule | Rule mới cùng category | Thay thế | Cập nhật policy mapping |
| Rule không còn | Không có replacement | Mất coverage tiềm năng | Đánh giá gap và biện pháp bù |

Các tên trong bảng là **nhãn giả định**. Khi làm thật, lấy ID từ release/tool inventory. Không ánh xạ chỉ vì hai rule có tên gần giống.

### Đừng tự động chuyển suppression một-một

Một suppression cho rule cũ có thể che nhiều rule mới nếu phạm vi annotation quá rộng. Ngược lại, suppression cũ có thể không tác động rule mới và tạo hàng loạt warning. Mỗi ánh xạ cần kiểm tra:

- Cùng thuộc tính/rủi ro hay không.
- Cùng source/sink và scope hay không.
- Rule mới có thêm cases mà suppression cũ không nên che không.
- Suppression có phạm vi method/class/package hay toàn module?
- Có thể thay suppression bằng fix code hoặc model chính xác hơn không?

## 8. Nâng JDK: rà soát source, compiler và bytecode

Nâng JDK có thể tác động nhiều tầng:

### Ngôn ngữ Java

- Syntax mới làm parser cũ thất bại hoặc bỏ qua construct.
- Pattern matching, records, sealed types, switch expressions hoặc syntax mới có thể thay CFG/AST.
- Generic inference và overload resolution phụ thuộc compiler/language level.
- Annotation processing có thể sinh source khác.

### Compiler và bytecode

- Classfile version thay đổi.
- Compiler sinh bytecode khác dù source gần như giữ nguyên.
- Synthetic/bridge methods, lambdas và line tables có thể thay đổi.
- Một bytecode analyzer cũ có thể không hiểu classfile mới.

### API và runtime

- JDK APIs mới có thể làm thay đổi overload, contract và resource behavior.
- Deprecated/removed APIs ảnh hưởng rule về API misuse.
- Annotation nullness hoặc contract từ thư viện/JDK có thể được nhận diện khác.

### Các câu hỏi cần trả lời

1. Analyzer chạy được trên JDK mới không?
2. Analyzer có hiểu source level và bytecode target của dự án không?
3. Compiler và analyzer có dùng cùng dependency resolution không?
4. Test fixtures có đại diện syntax mới không?
5. Có warning mới chỉ do compiler lint hoặc annotation processor không?
6. Có rule nào dựa vào JDK API model cần cập nhật?

## 9. Nâng framework: model và contract có thể thay đổi

Framework không chỉ cung cấp method. Nó còn định nghĩa **điểm vào, lifecycle, dependency injection, proxy, callback, annotations và luồng dữ liệu** mà analyzer cần mô hình hóa.

Ví dụ khi nâng Spring/Jakarta hoặc framework khác:

- Annotation đánh dấu controller/route thay đổi package hoặc semantics.
- DI/proxy tạo call path mới.
- Lifecycle callback và exception handling thay đổi.
- Validation/binding chuyển dữ liệu từ request vào domain object khác.
- ORM/JDBC abstraction đổi nơi thực thi query.
- Security filter/interceptor thay đổi vị trí authorization.
- API mới được thêm vào source/sink/sanitizer model.

### Rà soát theo luồng dữ liệu

```text
HTTP source
   |
   v
Request binding / validation
   |
   v
Controller / handler
   |
   v
Service / domain transformation
   |
   v
Repository / SQL sink
```

Khi framework đổi, hãy kiểm tra:

- Analyzer còn nhận diện entry point không?
- Source model có nhận đúng dữ liệu request/header/path/body không?
- Validation/encoding có được mô hình đúng theo sink cụ thể không?
- Sink model có bao gồm API thực tế mà phiên bản mới dùng không?
- Authorization check có còn nằm trên mọi path cần bảo vệ không?
- Proxy/reflection có làm thay đổi call graph?

Không tự coi một method tên **sanitize** là sanitizer. Semantics phải được xác minh theo loại sink và framework version.

## 10. Dependency upgrade có thể đổi kết quả dù API không đổi

Một thư viện giữ nguyên chữ ký method nhưng thay body:

```java
// Phiên bản cũ: trả giá trị mặc định khác null.
static String displayName(String input) {
    return input == null ? "guest" : input;
}
```

```java
// Phiên bản mới: chuyển tiếp null.
static String displayName(String input) {
    return input;
}
```

Caller source không đổi nhưng nullness summary của callee đã khác. Một analyzer dùng model hoặc bytecode dependency có thể phát hiện warning mới. Vì vậy, **API signature ổn định không đảm bảo behavioral summary ổn định**.

Dependency update cần rà:

- Version và checksum/artifact identity.
- Public API và annotations.
- Body/bytecode của method quan trọng.
- Transitive dependency và classpath order.
- Framework models và analyzer library models.
- Source/sink/sanitizer behavior.
- Compatibility notes theo quy trình của tổ chức.

## 11. Phép so sánh bốn lần chạy để tách nguyên nhân

Một kỹ thuật hữu ích là chạy ma trận 2 × 2:

| Lần chạy | Code | Stack phân tích |
| --- | --- | --- |
| A | Commit cũ | Analyzer/JDK/framework cũ |
| B | Commit cũ | Analyzer/JDK/framework mới |
| C | Commit mới | Analyzer/JDK/framework cũ |
| D | Commit mới | Analyzer/JDK/framework mới |

Ý nghĩa:

- **A → B:** thay đổi do tool/platform trên cùng code.
- **A → C:** thay đổi do code trên cùng stack phân tích.
- **B → D:** tác động của code mới dưới stack mới.
- **C → D:** tác động của stack mới trên code mới.

Nếu chỉ chạy A và D, finding mới có thể đến từ bất kỳ chiều nào. Ma trận giúp phân biệt:

1. Lỗi được code mới đưa vào.
2. Rule mới phát hiện lỗi vốn đã tồn tại.
3. JDK/framework mới làm thay đổi semantics hoặc call graph.
4. Tương tác giữa code mới và model mới.

Đây là phương pháp chẩn đoán; không phải lúc nào cũng cần bốn full scans. Có thể dùng một bộ benchmark/fixture đại diện khi chi phí cao, nhưng phải ghi rõ giới hạn.

## 12. Phân loại findings sau nâng cấp

Mỗi finding mới, biến mất hoặc thay đổi cần được phân loại:

| Nhãn | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Newly detected legacy issue** | Code cũ, rule/model mới phát hiện | Triage như nợ cũ được phát hiện thêm |
| **Newly introduced defect** | Thay đổi code tạo lỗi mới | Sửa trước khi merge/release theo policy |
| **Tool behavior change** | Semantics/default của rule thay đổi | Đánh giá rule và migration |
| **Framework/JDK behavior change** | Platform/model làm thay đổi phân tích | Kiểm chứng contract và runtime |
| **Resolved** | Finding cũ không còn sau fix hoặc thay đổi hợp lệ | Xác minh bằng test và re-scan |
| **Moved/relocated** | Cùng issue nhưng vị trí/fingerprint thay đổi | Link finding cũ và mới |
| **Duplicate** | Nhiều report cùng root cause | Nhóm issue, giữ provenance |
| **False positive** | Finding không có vi phạm theo evidence | Ghi lý do, cân nhắc rule/model |
| **Unknown/incomplete** | Thiếu dữ kiện hoặc scan không hoàn tất | Không tự đóng; bổ sung evidence |

**Newly detected legacy issue không phải newly introduced defect.** Phân biệt này rất quan trọng để rollout không phạt nhầm team vì công cụ tốt hơn.

## 13. Baseline migration: giữ lịch sử nhưng không hợp thức hóa nợ

Khi nâng tool, baseline cũ có thể không còn khớp vì fingerprint thay đổi, rule ID được đổi, location được remap, finding được chia/gộp hoặc analyzer thay thuật toán grouping.

### Quy trình migration baseline

1. Lưu nguyên baseline cũ và raw report.
2. Chạy phiên bản mới trên cùng commit cũ.
3. Dùng rule mapping/fingerprint để tạo candidate links.
4. Review các finding mới, biến mất và chuyển vị trí.
5. Xác nhận root cause trước khi đánh dấu resolved/duplicate.
6. Tạo baseline mới có commit, tool version và scope rõ.
7. Giữ liên kết tới baseline cũ để audit.
8. Kiểm tra baseline mới không che findings vừa phát hiện do rule mới.

Không overwrite baseline cũ rồi mất khả năng giải thích vì sao số lượng thay đổi. Không tự động chấp nhận tất cả finding mới vào baseline chỉ để làm CI xanh.

### Baseline theo version

Một baseline đáng tin cần gắn với:

```text
Repository + commit
Analyzer engine + plugin version
Rule inventory/profile
JDK + compiler target
Framework/dependency graph
Module/source-set scope
Suppression/exclusion configuration
Scan completion status
```

Nếu một trong các yếu tố ảnh hưởng kết quả thay đổi, baseline cần được **revalidate** hoặc tái tạo có kiểm soát.

## 14. Suppression cần được rà soát theo rule semantics mới

Các kiểu suppression phổ biến tùy công cụ:

- Annotation trên method/class/field.
- Comment directive trong source.
- Rule exclusion theo file/package/module.
- Ignore list hoặc baseline ở report/dashboard.
- Quality profile disable một rule.

Không phải mọi công cụ hiểu cùng cú pháp. **@SuppressWarnings** của compiler không tự động suppress mọi rule của PMD, SpotBugs, Error Prone hoặc platform khác.

### Kiểm kê từng suppression

| Trường | Nội dung cần lưu |
| --- | --- |
| Tool/rule ID | Suppression tác động tới rule nào? |
| Location/scope | Một expression, method, class, package hay module? |
| Reason | Vì sao finding là false positive hoặc ngoại lệ được chấp nhận? |
| Evidence | Contract, test, invariant hoặc model nào hỗ trợ? |
| Owner | Ai chịu trách nhiệm? |
| Created/expiry | Khi nào tạo và khi nào phải xem lại? |
| Version | Được xác minh trên analyzer/framework version nào? |

### Sau nâng cấp, xác minh suppression còn đúng

1. Rule ID cũ có còn tồn tại không?
2. Semantics mới có rộng hơn hoặc hẹp hơn không?
3. Suppression có đang che thêm loại finding mới không?
4. Có thể thu hẹp phạm vi không?
5. Có thể sửa code hoặc cập nhật model thay vì suppress không?
6. Ngoại lệ có còn lý do và owner không?

**Không nhân bản suppression hàng loạt** chỉ để làm report mới giống report cũ. Hãy giữ nguyên những ngoại lệ có bằng chứng, xem lại các ngoại lệ đã hết hạn và xử lý finding mới theo policy.

## 15. Severity và confidence: đừng để default mới thay chính sách

Analyzer có thể đổi severity mặc định giữa phiên bản. Một rule từng là INFO có thể chuyển thành MAJOR, hoặc một platform đổi tên mức CRITICAL/BLOCKER.

Hãy tách:

- **Impact/severity:** nếu finding đúng thì hậu quả ra sao.
- **Confidence:** bằng chứng phân tích chắc đến đâu.
- **Priority:** nhóm nên xử lý khi nào.
- **Gate action:** warning, fail build, block release hay yêu cầu review.

Một finding security có severity cao nhưng confidence thấp có thể cần security triage; không nên tự động hạ severity vì khó chứng minh, cũng không nên mặc định block mọi module nếu policy chưa xác định.

| Category/risk | Severity nguồn | Confidence | Gate action theo policy |
| --- | --- | --- | --- |
| SQL injection đã xác minh | High/Critical | High | Block theo release policy |
| Possible null dereference | Medium | Medium | Gate code mới hoặc yêu cầu triage |
| Style convention | Low | High | Advisory hoặc non-blocking |
| Analyzer timeout | Không phải severity finding | Unknown | Scan incomplete/fail theo policy |

Các mức trong bảng là ví dụ, không phải quy chuẩn bắt buộc. Hãy dùng taxonomy và ngưỡng do tổ chức định nghĩa.

## 16. Quality gate khi codebase legacy đã có nhiều nợ

Nếu bật ngay toàn bộ rule mới và fail trên mọi finding lịch sử, dự án có thể bị khóa. Nếu suppress toàn bộ findings mới, nhóm bỏ lỡ giá trị của upgrade.

Một chiến lược cân bằng:

1. **Baseline legacy:** ghi nhận findings cũ đã triage và có owner.
2. **New-code gate:** chặn finding mới được tạo bởi thay đổi hiện tại theo policy.
3. **Critical-risk gate:** xử lý riêng các rủi ro không được phép tồn tại, kể cả trong code cũ.
4. **Remediation plan:** chia nợ cũ theo category, owner và mốc thời gian.
5. **Scheduled full review:** định kỳ xử lý findings đã tồn tại trong baseline.

### Không dùng baseline để che lỗ hổng nghiêm trọng

Baseline chỉ giúp phân biệt lịch sử. Nó không phải lý do tự động chấp nhận mọi finding. Một lỗ hổng đã biết có thể vẫn cần block release theo risk policy.

## 17. Rollout theo giai đoạn

```text
Giai đoạn 1: Inventory
  Thu thập config, baseline, scope, versions và policy.
       |
       v
Giai đoạn 2: Pilot
  Chọn vài module đại diện, chạy stack mới và so sánh.
       |
       v
Giai đoạn 3: Shadow mode
  Thu findings mới nhưng chưa block toàn bộ team.
       |
       v
Giai đoạn 4: Triage + migration
  Phân loại, cập nhật model, baseline và suppressions.
       |
       v
Giai đoạn 5: New-code gate
  Áp dụng quality gate trên thay đổi mới.
       |
       v
Giai đoạn 6: Broader rollout
  Mở rộng module, theo dõi hiệu năng và nợ cũ.
```

### Chọn pilot đại diện

Đừng chỉ chọn module đơn giản nhất. Pilot nên có:

- Một module có framework entry points.
- Một module có persistence/SQL.
- Một module domain ít phụ thuộc framework.
- Một module dùng generated code hoặc annotation processors nếu có.
- Một module legacy có nhiều suppression/baseline.

Mục tiêu là phát hiện sớm các loại thay đổi khác nhau, không phải tạo một kết quả đẹp.

## 18. Shadow mode phải có thời hạn và tiêu chí thoát

Trong shadow mode, tool mới chạy và ghi report nhưng chưa chặn merge. Giai đoạn này hữu ích để đo findings mới do rule/model, xác định false positives và duplicate, kiểm tra report adapter, đo runtime/memory/cache và tìm missing classpath/framework model.

Tuy nhiên, shadow mode không nên kéo dài vô hạn. Xác định trước:

```text
Exit criteria:
  - Required high-risk rules execute successfully.
  - No unexplained scan failures in pilot scope.
  - New findings triaged or assigned.
  - Baseline migration reviewed.
  - CI time budget accepted.
  - Owners and exception policy agreed.
```

Nếu tiêu chí chưa đạt, giữ trạng thái shadow và ghi blocker; không chuyển sang gate chỉ vì đã tới ngày dự kiến.

## 19. Rà soát build integration sau nâng cấp

### Maven

Kiểm tra:

- Plugin version và execution goals.
- Lifecycle phase được bind.
- Active profiles và effective POM.
- Compiler plugin/toolchain và tùy chọn **--release**.
- Dependency/plugin resolution.
- Report output và fail-on-error/fail-on-violation settings.
- Module aggregation và inheritance.

Lệnh kiểm tra tổng quan:

```bash
mvn help:effective-pom
mvn -pl service-a -am verify
```

Các lệnh này chỉ hữu ích khi plugin tương ứng đã cấu hình; **verify** không mặc định chạy mọi analyzer.

### Gradle

Kiểm tra:

- Plugin version và convention plugins.
- Task registration/dependencies.
- Java toolchain và compiler options.
- Source sets và generated sources.
- Configuration cache/build cache compatibility.
- Report output và quality gate behavior.

Lệnh kiểm tra:

```bash
./gradlew tasks
./gradlew :service-a:check
./gradlew :service-a:dependencies --configuration compileClasspath
```

Trên Windows có thể dùng **gradlew.bat**. Tên configuration/task có thể khác khi dùng plugin hoặc custom build logic; xác minh task graph thực tế trước khi kết luận analyzer đã chạy.

## 20. Rà soát IDE và local workflow

Developer có thể thấy kết quả khác CI vì:

- IDE plugin chưa được nâng.
- Project SDK khác toolchain của build.
- IDE dùng classpath/index chưa đồng bộ.
- Inspection profile khác ruleset trong repository.
- IDE chạy incremental scan trong khi CI full scan.
- Suppression directive được IDE hiểu nhưng CLI analyzer không hiểu.

### Thống nhất trải nghiệm

1. Ghi phiên bản plugin/inspection cần dùng.
2. Import project từ build model chuẩn.
3. Lưu config dùng chung trong repository khi tool hỗ trợ.
4. Cung cấp command local tương ứng với CI.
5. Ghi rõ khác biệt có chủ đích giữa quick checks và full analysis.
6. Khi IDE và CI lệch kết quả, so JDK, classpath, source sets, rule versions và commit trước khi kết luận.

## 21. Framework model: kiểm tra source, sink và sanitizer bằng fixtures

Khi nâng framework hoặc analyzer, model có thể lỗi thời. Một bộ kiểm thử nhỏ nên mô tả:

| Vai trò | Ví dụ fixture | Điều cần xác minh |
| --- | --- | --- |
| Entry point/source | HTTP request parameter | Analyzer nhận đúng điểm vào |
| Propagation | Controller gọi service rồi repository | Giá trị được theo dõi qua các method |
| Sink | SQL execution hoặc process launch | Rule nhận diện đúng API thực thi |
| Sanitizer/guard | Allowlist theo operation hoặc parameter binding | Model không đánh dấu an toàn sai |
| Authorization | Route/handler và access check | Quan hệ check→operation đúng |
| Callback/lifecycle | Framework callback | Call graph có target cần thiết |

Đừng chỉ chạy một ứng dụng demo. Dùng fixtures có ca dương và âm, đồng thời ghi framework version để phát hiện model drift.

### Ví dụ SQL model regression

Ca có nguy cơ:

```java
String sql = "SELECT id FROM users WHERE name = '" + requestName + "'";
statement.executeQuery(sql);
```

Ca dùng parameter binding:

```java
PreparedStatement ps =
    connection.prepareStatement("SELECT id FROM users WHERE name = ?");
ps.setString(1, requestName);
ps.executeQuery();
```

Một analyzer phù hợp cần phân biệt việc nối dữ liệu vào SQL syntax với việc bind giá trị như parameter. Kết quả cụ thể vẫn phụ thuộc rule/model/version và phải được kiểm thử.

## 22. Migration của rule nullness và annotation

Nâng JDK, framework hoặc thư viện nullness có thể đổi:

- Annotation package.
- Ý nghĩa **@Nullable**/**@NonNull**.
- Default nullness theo package/class.
- Inheritance và override contracts.
- Hợp đồng của API trả về Optional, collection hoặc callback.
- Cách analyzer đọc type-use annotations và bytecode metadata.

Một annotation không được analyzer nhận diện có thể khiến một method chuyển từ “non-null” sang “unknown”, hoặc ngược lại. Vì thế, hãy có fixtures:

1. Method non-null return theo contract.
2. Method nullable return.
3. Override contract.
4. Parameter nullness qua caller/callee.
5. Generic/container element nullness nếu rule hỗ trợ.
6. Annotation được giữ trong source nhưng không có ở bytecode hoặc retention khác.

Không sửa hàng loạt annotation để làm warning giảm trước khi xác minh contract thật.

## 23. Baseline và fingerprint khi vị trí thay đổi

Sau nâng compiler hoặc formatter, cùng finding có thể đổi line/column. Fingerprint cũng có thể thay vì AST/bytecode node khác, rule ID hoặc category đổi, method signature thay đổi do compiler/generic, generated source mapping đổi hoặc analyzer thay thuật toán grouping.

### Cách xử lý

- Giữ raw report cũ và mới.
- So sánh module, class, method, rule family, expression và trace.
- Link candidate findings thay vì auto-close.
- Xác minh root cause trước khi chuyển baseline.
- Lưu lý do finding biến mất: fix, rule removal, scope change hay tool behavior change.

Một fingerprint chỉ là phương tiện matching. **Không dùng một hash thay cho bằng chứng rằng hai findings cùng một lỗi.**

## 24. Suppression expiry và nợ kỹ thuật

Mỗi ngoại lệ nên có:

```text
Rule/category:
Location/scope:
Reason:
Evidence:
Owner:
Created at:
Review/expiry date:
Compensating control (if any):
Verified tool/framework version:
```

Khi nâng cấp:

1. Liệt kê ngoại lệ hết hạn.
2. Kiểm tra finding có còn xuất hiện không.
3. Xác minh rule semantics và scope.
4. Xóa suppression nếu đã sửa hoặc không còn hợp lệ.
5. Thu hẹp suppression nếu rule mới rộng hơn.
6. Ghi lại accepted risk nếu vẫn cần ngoại lệ.

Không biến suppression vô thời hạn thành cách quản lý baseline. Một ngoại lệ không có owner hoặc review date thường trở thành nợ không ai chịu trách nhiệm.

## 25. Scan completion và timeout là một phần của chính sách

Sau nâng cấp, analyzer có thể chạy chậm hơn do thêm rule interprocedural, framework model mở rộng, call graph/points-to analysis lớn hơn, cache schema bị invalidation, parser mới có chi phí khác hoặc CI worker thiếu memory/CPU.

Một report ít findings có thể do scan timeout. Vì vậy, gate cần phân biệt:

```text
PASS:
  Required scope completed and policy thresholds satisfied.

FAIL:
  Required policy violated or mandatory scan failed.

INCOMPLETE:
  Scope/rules not fully evaluated; no safety conclusion.
```

Tên trạng thái là ví dụ. Điều quan trọng là **timeout, missing module và parse failure không được coi như scan sạch**.

### Không chữa timeout bằng cách tắt rule âm thầm

Trước khi giảm scope hoặc bỏ rule:

- Đo phần nào tốn thời gian.
- Kiểm tra cache và parallelism.
- Xem memory pressure và dependency resolution.
- Xem rule/model mới có cần cấu hình đúng hơn không.
- Thử incremental scan nhưng giữ full scan định kỳ.
- Nếu phải đổi policy, ghi rõ risk trade-off và phê duyệt.

## 26. Một ca migration mẫu

Giả sử dự án legacy có ba module:

```text
web       : Spring controllers, request binding
service   : business logic, validation
repository: JDBC access and SQL
```

Nhóm nâng analyzer và framework cùng lúc. Sau lần chạy mới, có:

- 18 warning nullness mới trong service.
- 9 SQL taint findings mới từ web tới repository.
- 6 warning cũ biến mất vì rule ID đã thay đổi.
- CI runtime tăng gấp đôi.

### Không vội kết luận

Phân loại theo bốn chiều:

1. **Code:** commit có đổi logic không? Nếu không, finding mới có thể là newly detected legacy issue.
2. **Tool:** release có thêm rule hoặc đổi semantics/fingerprint không?
3. **Framework:** source model có nhận diện thêm request mapping không?
4. **Execution:** scan có hoàn tất toàn bộ module và dùng đúng classpath không?

### Kế hoạch xử lý

1. Chạy analyzer mới trên commit cũ để xác định phần do tool/framework.
2. So rule ID cũ/mới và tạo mapping có review.
3. Kiểm tra 9 taint paths bằng source→sink fixtures.
4. Kiểm tra 18 nullness findings bằng contracts và call paths.
5. Link 6 finding cũ đã biến mất với finding mới nếu cùng root cause.
6. Đo thời gian theo module/rule và xác định bottleneck.
7. Cập nhật baseline mới sau khi triage, giữ baseline cũ để audit.
8. Chạy shadow mode, rồi bật gate cho high-risk findings và new code.

Con số trong tình huống là dữ liệu giả định để minh họa, không phải kết quả đo từ một dự án thật.

## 27. Quản trị ngoại lệ khi một rule mới tạo noise lớn

Một rule mới có thể tạo nhiều findings do framework model quá bảo thủ. Có ba lựa chọn khác nhau:

| Lựa chọn | Khi phù hợp | Bằng chứng cần có |
| --- | --- | --- |
| Fix code | Có vi phạm thật hoặc contract không rõ | Reproduction/test và sửa đúng behavior |
| Improve model/config | Tool hiểu sai API/framework hoặc thiếu contract | MRE, model test và phạm vi tác động |
| Suppress/accept risk | Finding đã xác minh là false positive hoặc ngoại lệ được phê duyệt | Lý do, owner, scope, expiry |

Không tắt toàn bộ category chỉ vì một rule có noise. Cũng không tăng severity threshold để ẩn warning nếu policy yêu cầu triage chúng.

### Quy trình ngoại lệ

1. Người đề nghị cung cấp finding và bằng chứng.
2. Rule owner/security owner đánh giá.
3. Xác định suppression hẹp nhất hoặc sửa model.
4. Ghi thời hạn và owner.
5. Kiểm tra lại sau upgrade tiếp theo.

## 28. Kiểm thử migration bằng bộ regression cố định

Một bộ regression nên bao gồm:

- Positive fixtures cho các category bắt buộc.
- Negative fixtures cho guard/sanitizer hợp lệ.
- Multi-module/call-flow cases.
- Framework source/sink cases.
- Annotation/nullness contract cases.
- Resource/exception paths.
- Bytecode classfile versions được hỗ trợ.
- Generated source và lambda/bridge methods nếu có.
- Suppression behavior.
- Report location/fingerprint migration.

### So sánh expected behavior, không chỉ snapshot warning count

| Fixture | Tool cũ | Tool mới | Kỳ vọng migration |
| --- | --- | --- | --- |
| Nullable return → dereference | Finding | Finding | Giữ phát hiện |
| Guard dominates sink | No finding | No finding | Không tạo FP |
| HTTP → SQL concatenation | No finding | Finding | Ghi nhận coverage mới, triage |
| Parameterized SQL | No finding | No finding | Không regression |
| Unsupported classfile | Failed | Completed | Cải thiện support nếu release cam kết |
| Expired suppression | Suppressed | Visible | Review và xử lý |

Kết quả cụ thể phụ thuộc công cụ và ruleset. Bảng này là khung kiểm thử, không phải bảo đảm behavior của mọi analyzer.

## 29. Rollback và compatibility window

Nâng analyzer có thể phát hiện lỗi nghiêm trọng mới nhưng cũng có thể làm build không ổn định. Cần chuẩn bị:

- Version cũ được pin để rollback tạm thời.
- Baseline/report cũ được lưu riêng.
- Cấu hình mới có thể revert rõ ràng.
- Một cửa sổ chạy song song/shadow khi cần.
- Quyết định ai có quyền rollback và điều kiện nào kích hoạt.
- Kế hoạch không để rollback trở thành lý do bỏ qua finding high-risk đã xác minh.

Rollback chỉ khôi phục trạng thái vận hành trước đó; nó **không giải quyết** lỗi mà phiên bản mới vừa phát hiện. Hãy tạo issue/owner cho các finding quan trọng ngay cả khi tạm quay lại version cũ.

## 30. Báo cáo migration để reviewer hiểu được thay đổi

Một báo cáo nâng cấp nên có:

```text
Upgrade:
  analyzer / plugin:
  JDK / compiler:
  framework / dependencies:

Scope:
  repository / commit:
  modules / source sets:
  exclusions:

Policy changes:
  added / removed / changed rules:
  severity / confidence mapping:
  suppression changes:
  gate changes:

Results:
  file/module completion:
  rule execution status:
  findings added / removed / moved:
  true / false / unknown triage:
  runtime / memory:

Baseline:
  old reference:
  new reference:
  mapping decisions:

Limitations:
  missing models:
  failed or partial scans:
  deferred categories:

Approval:
  owners:
  review date:
```

Đây là template gợi ý. Nếu một trường chưa được đo, ghi **not measured**; không điền số liệu ước lượng như kết quả thực.

## 31. Checklist trước khi bật quality gate mới

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Policy inventory | Mục tiêu/category/scope đã được xác nhận |
| Tool versions | Engine, plugin và profile được pin/ghi lại |
| JDK/compiler | Runtime, toolchain, release và bytecode level rõ ràng |
| Framework models | Entry points, source/sink/sanitizer cần thiết được kiểm thử |
| Rule mapping | Added/removed/renamed/changed rules đã review |
| Baseline | Có commit, report, scope và scan status |
| Suppressions | Owner/reason/scope/expiry được kiểm tra |
| Differential runs | Đã tách tool/platform delta và code delta |
| Regression fixtures | Positive/negative/path cases chạy đúng |
| Build integration | Maven/Gradle tasks thật sự chạy analyzer |
| CI completion | Timeout/failed/partial không bị coi là pass |
| Developer workflow | IDE/local command và CI được đồng bộ |
| Rollout | Có shadow/pilot, exit criteria và rollback |
| Ownership | Có người quản lý rule, model, baseline và ngoại lệ |

## 32. Bài tập thực hành

### Bài A — Lập inventory trước nâng cấp

Một dự án có 12 module Maven, chạy analyzer phiên bản cũ trên JDK 17. Profile có 120 rule, nhưng nhóm không biết có bao nhiêu rule thực sự được thực thi. Có 300 suppression và baseline từ sáu tháng trước.

1. Liệt kê dữ liệu phải thu trước khi nâng analyzer.
2. Xác định các trường cần gắn với baseline.
3. Nêu cách kiểm tra scan có hoàn tất đủ 12 module.
4. Vì sao số rule trong profile chưa chứng minh rule coverage?

### Bài B — Tách ảnh hưởng bằng ma trận 2 × 2

Một thay đổi đồng thời nâng framework và analyzer, đồng thời sửa code. Hãy mô tả bốn lần chạy A/B/C/D và giải thích mỗi phép so sánh giúp xác định nguyên nhân nào.

### Bài C — Rule ID bị đổi

Một rule security cũ được chia thành hai rule mới. Có 40 suppression dùng rule ID cũ.

1. Vì sao không nên đổi ID hàng loạt bằng search/replace?
2. Cần loại evidence nào để ánh xạ?
3. Làm sao kiểm tra suppression cũ có che rule mới ngoài ý định?
4. Khi nào nên xóa suppression và sửa code?

### Bài D — JDK upgrade

Dự án chuyển compiler target từ Java 17 lên Java 21 nhưng analyzer runtime vẫn chạy trên JDK khác theo toolchain.

1. Ghi những version/level phải phân biệt.
2. Nêu các fixture về syntax, bytecode và API cần chạy.
3. Làm sao phát hiện analyzer không parse classfile mới?
4. Vì sao không thể chỉ xem JDK cài trên CI runner?

### Bài E — Framework source/sink model

Sau khi nâng framework, một HTTP endpoint mới dùng annotation mapping khác. Rule SQL taint không còn trace từ request tới repository.

1. Xác định source, propagation, sink và model có thể đã đổi.
2. Tạo một positive fixture và một negative fixture.
3. Xác định bằng chứng cần có trước khi kết luận tool bị regression.
4. Nếu model chưa hỗ trợ, cách ghi limitation và gate ra sao?

### Bài F — Baseline migration

Sau nâng cấp có 50 findings mới, 20 findings cũ biến mất và 15 findings đổi location.

Thiết kế bảng phân loại newly detected legacy, newly introduced, resolved, moved, duplicate, false positive và unknown. Nêu lý do không thể tự động coi 50 finding mới là lỗi mới do commit.

### Bài G — Shadow mode và rollout

Một module có nhiều nợ cũ, một module xử lý payment và một module ít phụ thuộc framework. Hãy chọn pilot, định nghĩa exit criteria, xác định high-risk gate và kế hoạch mở rộng.

### Bài H — Suppression review

Một package-level suppression được tạo ba năm trước để xử lý false positives. Analyzer mới có rule semantics rộng hơn.

1. Thu thập owner/reason/evidence nào?
2. Kiểm tra scope hiện tại ra sao?
3. Đề xuất cách thu hẹp hoặc thay bằng model/fix.
4. Xác định thời điểm expiry/review.

### Bài I — CI timeout

Sau nâng cấp, runtime tăng gấp đôi và một module bị timeout. Dashboard hiển thị ít findings hơn.

Hãy viết báo cáo đúng trạng thái scan, liệt kê dữ liệu cần thu và các phương án tối ưu trước khi tắt rule hoặc loại module.

### Tiêu chí hoàn thành

| Năng lực | Hoàn thành khi |
| --- | --- |
| Phân biệt policy/config | Nêu được mục tiêu và cách ánh xạ theo version |
| Inventory | Ghi được tool/JDK/framework/scope/rules/baseline |
| Differential analysis | Tách được code delta và platform/tool delta |
| Rule migration | Có mapping, evidence và review rule IDs |
| Baseline/suppression | Giữ lịch sử, owner, reason và expiry |
| Framework/JDK tests | Có fixtures cho parser, bytecode, source/sink, contracts |
| Quality gate | Phân biệt pass/fail/incomplete và rollout theo giai đoạn |
| Báo cáo | Nêu findings, scan completion, giới hạn và quyết định |

## 33. Những ngộ nhận cần tránh

1. **“Nâng analyzer chỉ là đổi version.”** Rule semantics, models, report và cache có thể thay đổi.
2. **“JDK runner là Java target.”** Runtime, compiler toolchain và bytecode level có thể khác nhau.
3. **“Rule ID giữ nguyên thì semantics giữ nguyên.”** Implementation hoặc assumptions có thể đã đổi.
4. **“Rule ID đổi thì finding cũ đã biến mất.”** Có thể cùng root cause được báo dưới ID mới.
5. **“Baseline cũ luôn dùng được với tool mới.”** Fingerprint, scope và rule mapping có thể khác.
6. **“Suppression cũ phải được chuyển nguyên trạng.”** Rule mới có thể có phạm vi/ý nghĩa khác.
7. **“Mọi warning mới là bug do commit mới.”** Tool/framework có thể phát hiện nợ cũ.
8. **“Không có warning nghĩa scan thành công.”** Timeout hoặc module skip có thể tạo report rỗng.
9. **“API signature không đổi thì summary không đổi.”** Method body/library behavior vẫn có thể khác.
10. **“Framework upgrade không ảnh hưởng static analysis.”** Entry points, proxies, annotations và models có thể thay.
11. **“Tắt category có noise là cách migration nhanh.”** Có thể tạo coverage gap.
12. **“Thêm mọi finding mới vào baseline là an toàn.”** Việc này có thể hợp thức hóa rủi ro chưa triage.
13. **“Severity cao nghĩa là confidence cao.”** Impact và bằng chứng là hai thuộc tính khác nhau.
14. **“Shadow mode có thể kéo dài vô hạn.”** Cần exit criteria và owner.
15. **“Quality gate phải fail toàn bộ legacy ngay lập tức.”** Có thể dùng new-code gate và kế hoạch remediation có kiểm soát.
16. **“Rollback là giải quyết xong.”** Findings mới phát hiện vẫn cần được theo dõi.
17. **“Một lần scan trên module pilot chứng minh mọi module tương thích.”** Framework, classpath và source sets có thể khác.
18. **“Không cần giữ report cũ sau migration.”** Mất khả năng audit và giải thích delta.
19. **“Rule được bật đồng nghĩa đã chạy.”** Cần evidence execution và completion.
20. **“Tăng timeout là đủ xử lý performance.”** Cần tìm bottleneck và giữ scope/rules bắt buộc.

## 34. Câu hỏi tự kiểm tra cuối bài

1. Phân biệt chính sách phân tích với cấu hình analyzer.
2. Những trường nào cần thu trước khi nâng tool/JDK/framework?
3. Vì sao phải pin commit, classpath và scan completion khi tạo baseline?
4. Baseline khác suppression và accepted risk như thế nào?
5. Rule ID có thể đổi theo những cách nào?
6. Vì sao không tự động migrate suppression bằng tên rule?
7. JDK runtime, compiler toolchain, source level và bytecode target khác nhau thế nào?
8. Những thay đổi framework nào ảnh hưởng call graph và taint models?
9. Tại sao dependency body đổi có thể làm caller warning dù API signature giữ nguyên?
10. Ma trận A/B/C/D giúp tách nguyên nhân thay đổi ra sao?
11. Phân biệt newly detected legacy issue và newly introduced defect.
12. Khi nào một finding biến mất do fix, khi nào do rule bị gỡ hoặc scope thay đổi?
13. Cần review những gì trong release notes của analyzer?
14. Severity và confidence ảnh hưởng quality gate ra sao?
15. Vì sao baseline không nên che critical security findings?
16. Một suppression tốt cần owner, reason, evidence và expiry thế nào?
17. Shadow mode cần exit criteria gì?
18. Pilot nên chọn module như thế nào để có tính đại diện?
19. Maven verify và Gradle check có mặc định chạy mọi analyzer không?
20. IDE và CI có thể lệch kết quả vì những nguyên nhân nào?
21. Cần fixture nào để kiểm thử source/sink/sanitizer model sau framework upgrade?
22. Khi scanner timeout, report phải thể hiện trạng thái gì?
23. Làm sao giữ baseline history trong khi chuyển sang fingerprint mới?
24. Khi nào cần rollback và việc rollback không giải quyết điều gì?
25. Một báo cáo migration đầy đủ phải có những giới hạn nào?

**Ghi nhớ:** Nâng công cụ phân tích, JDK hoặc framework là một **thay đổi có thể tác động tới chính sách chất lượng và bảo mật**. Hãy bắt đầu bằng inventory và baseline có thể tái lập; xác định rule, compiler, bytecode, dependency và framework models nào thay đổi; dùng các lần chạy có đối chứng để tách tác động của code khỏi tác động của tool/platform; review rule IDs, suppressions, severity và fingerprint; rồi rollout qua pilot, shadow mode và new-code gate. **Giữ report cũ, bằng chứng và owner của ngoại lệ; không coi finding mới là lỗi mới của code, không coi scan rỗng là scan sạch, và không chấp nhận baseline mới trước khi triage.** Một migration tốt duy trì được coverage cần thiết, giảm rủi ro của code legacy và giúp developer tiếp tục nhận phản hồi có thể hành động trong IDE, build và CI.
