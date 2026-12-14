# Phân biệt độ bao phủ tệp, độ bao phủ luật và tỷ lệ phát hiện lỗi

## 1. Ba con số phần trăm không trả lời cùng một câu hỏi

Một nhóm Java đánh giá công cụ phân tích tĩnh và nhận báo cáo:

```text
File coverage:       92%
Rule coverage:       78%
Detection rate:      64%
```

Những con số này có vẻ dễ hiểu, nhưng cần hỏi:

- **92% tệp nào?** Toàn bộ repository, chỉ source sản phẩm, hay cả generated code, test source và bytecode?
- **78% luật nào?** Số rule được bật trong profile, số rule thực sự chạy, hay số cặp rule–tệp có thể áp dụng?
- **64% lỗi nào?** Tỷ lệ phát hiện trên benchmark đã gắn nhãn, trên lỗi được cấy vào fixture, hay trên các issue được reviewer xác nhận?

Một analyzer có thể xử lý 100% tệp nhưng chỉ bật vài rule. Nó có thể bật đủ rule nhưng thiếu classpath nên không phân tích được nhiều method. Nó cũng có thể chạy đủ rule nhưng bỏ sót phần lớn lỗi trong benchmark.

Bài **“Phân biệt độ bao phủ tệp, độ bao phủ luật và tỷ lệ phát hiện lỗi”** thuộc chương **Đánh giá và chọn công cụ** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo/false positive và tích hợp công cụ vào IDE, build, CI. Bài này trình bày cách định nghĩa mẫu số, thu thập bằng chứng và đọc đúng các chỉ số khi lựa chọn hoặc đánh giá analyzer.

Sau bài học, người học có thể:

1. Định nghĩa **file coverage**, **rule coverage** và **detection rate** với tử số, mẫu số và phạm vi cụ thể.
2. Phân biệt tệp được phát hiện, thuộc scope, được xử lý thành công và chỉ được thử quét.
3. Phân biệt rule được cấu hình, bật, áp dụng được và thực sự hoàn thành đánh giá.
4. Tính detection rate/recall dựa trên tập lỗi đã biết, đồng thời đọc precision và false-positive rate.
5. Thiết kế benchmark Java có ground truth, ca dương, ca âm, ca biên và mutation tests.
6. So sánh công cụ trên cùng commit, JDK, classpath, source sets, ruleset và điều kiện chạy.
7. Tránh suy diễn “không có cảnh báo” thành “không có lỗi” khi scan thiếu scope hoặc chưa hoàn thành.
8. Dùng các chỉ số cùng bằng chứng và chi phí vận hành để đưa ra quyết định chọn công cụ.

## 2. Ba đại lượng chính

| Đại lượng | Câu hỏi nó trả lời | Đơn vị đếm thường dùng |
| --- | --- | --- |
| **Độ bao phủ tệp (file coverage)** | Bao nhiêu phần của tập tệp thuộc phạm vi đã được phân tích hoàn tất? | Tệp source, class, module hoặc đơn vị phân tích được định nghĩa |
| **Độ bao phủ luật (rule coverage)** | Bao nhiêu quy tắc cần áp dụng đã được cấu hình và thực thi thành công trên phạm vi thích hợp? | Rule, rule–module hoặc rule–file pair |
| **Tỷ lệ phát hiện lỗi (detection rate)** | Trong số lỗi đã biết có trong tập đánh giá, công cụ phát hiện được bao nhiêu? | Lỗi/vulnerability có ground truth |

Không có một mẫu số phổ quát cho cả ba. Trước khi công bố tỷ lệ, hãy ghi:

```text
Metric name:
Numerator:
Denominator:
Scope:
Excluded items:
Tool/version/configuration:
Commit and runtime environment:
Completion status:
```

Nếu không nêu các trường này, con số phần trăm khó tái lập và dễ gây hiểu nhầm.

## 3. Độ bao phủ tệp: xác định đúng tập tệp cần quét

Một công thức đơn giản:

\[
\mathrm{FileCoverage} =
\frac{\text{Số tệp trong scope được phân tích hoàn tất}}
{\text{Tổng số tệp đủ điều kiện trong scope}}
\times 100\%
\]

Ví dụ:

```text
Repository có 1.000 file Java được xác định thuộc scope.
Analyzer hoàn thành phân tích 920 file.
File coverage = 920 / 1.000 = 92%.
```

Kết luận hợp lệ: **92% số file Java thuộc scope đã được xử lý hoàn tất theo định nghĩa của phép đo**.

Kết luận không hợp lệ: “92% mã nguồn an toàn”, “92% dòng lệnh đã được kiểm tra mọi lỗi” hoặc “công cụ phát hiện được 92% bug”.

### Tệp nào thuộc mẫu số?

Phải công bố chính sách đối với:

- `src/main/java`: mã sản phẩm.
- `src/test/java`: test code.
- Source generated bởi annotation processor hoặc code generator.
- Integration tests và test fixtures.
- `module-info.java`.
- Source thuộc nhiều module Maven/Gradle.
- Java source được đưa vào qua source set tùy chỉnh.
- Bytecode trong `target/classes`, `build/classes` hoặc JAR.
- Dependency bytecode bên thứ ba.

Không trộn số lượng source files với class files trong một mẫu số mà không giải thích. Một file Java có thể sinh nhiều class files do nested classes, anonymous classes và lambdas; ngược lại, một class file có thể được sinh ra mà không có source trực tiếp trong repository.

## 4. Độ bao phủ tệp cần phân biệt discovered, eligible và completed

Không phải mọi tệp công cụ nhìn thấy đều phải phân tích; cũng không phải tệp được liệt kê là đã phân tích.

| Trạng thái | Ý nghĩa | Xử lý trong metric |
| --- | --- | --- |
| **Discovered** | Công cụ nhận diện được tệp | Chưa đủ để tính vào tử số |
| **Eligible/in scope** | Tệp thuộc phạm vi đã thống nhất | Thường thuộc mẫu số |
| **Selected** | Tệp được đưa vào lần chạy này | Không đồng nghĩa hoàn tất |
| **Analyzed/completed** | Công cụ xử lý tệp thành công theo tiêu chí đã định | Có thể tính vào tử số |
| **Partial** | Chỉ một phần nội dung/analysis được xử lý | Báo riêng; không tự tính là hoàn tất |
| **Failed/unresolved** | Parse, resolve hoặc analysis thất bại | Không tính là completed |
| **Excluded by policy** | Bị loại trừ có chủ đích và được ghi rõ | Ngoài mẫu số của metric scope đã công bố |

Ví dụ, scanner phát hiện 1.000 file, loại 100 file generated theo policy, 50 file không parse được và phân tích thành công 850 trong số 900 file đủ điều kiện:

\[
\mathrm{FileCoverage} = \frac{850}{900}\times100\% \approx 94.44\%
\]

Không nên dùng `850 / 1.000` rồi gọi là file coverage trong-scope, vì 100 file đã được loại trừ. Có thể công bố thêm discovery/selection statistics để người đọc thấy phần loại trừ.

### Đừng giấu lỗi parse bằng exclusion

Một file không parse được do syntax mới hoặc bytecode version không hỗ trợ không tự động trở thành “out of scope”. Nếu nó vốn thuộc scope, trạng thái đúng là **failed/unresolved**, trừ khi policy có lý do rõ ràng để loại. Thêm pattern vào exclusions chỉ để tăng phần trăm là thao túng metric.

## 5. Đếm tệp hay cân theo kích thước?

File coverage theo số lượng coi một file 20 dòng và một file 5.000 dòng có trọng số như nhau. Điều này dễ hiểu, nhưng có thể che việc những file lớn chứa phần lớn logic chưa được quét.

Có thể báo thêm **line-weighted coverage**:

\[
\frac{\text{Số dòng thuộc các tệp được phân tích hoàn tất}}
{\text{Tổng số dòng thuộc các tệp trong scope}}
\times 100\%
\]

Hoặc theo module, mỗi module có trọng số bằng nhau khi báo mức bao phủ giữa các nhóm sản phẩm.

Những metric này cũng có giới hạn:

- Dòng trống/comment có thể làm lệch trọng số nếu không dùng LOC thống nhất.
- Generated code có thể rất dài nhưng ít logic do developer viết.
- LOC không đo độ phức tạp hoặc rủi ro.
- Một tệp partial có thể có một số dòng được parse; cách tính partial phải được mô tả.

**Khuyến nghị:** báo số tệp completed và line-weighted coverage riêng nếu chúng phục vụ hai mục đích khác nhau; không thay metric gốc âm thầm.

## 6. Source coverage và bytecode coverage là hai phép đo khác nhau

Phân tích source thường dựa trên AST, compiler symbols hoặc source model. Phân tích bytecode dựa trên class files và có thể nhìn được các pattern sau compile. Mẫu số của chúng khác nhau:

| Loại | Mẫu số có thể dùng | Rủi ro nếu diễn giải sai |
| --- | --- | --- |
| Java source file coverage | Tệp .java đủ điều kiện trong repository | Không chứng minh mọi class file sinh ra đã được quét |
| Compiled class coverage | Class files thuộc output/module scope | Có thể đếm synthetic/inner classes khác với số source |
| JAR coverage | Artifact/JAR đã resolve và quét | Không cho biết mọi class bên trong đã được phân tích thành công |
| Dependency coverage | Dependency artifacts được đưa vào analysis | Không chứng minh implementation của dependency được phân tích sâu |

Ví dụ, SpotBugs phân tích bytecode. Một report “đã quét 100% class files trong `target/classes`” không có nghĩa nó đã phân tích source của tất cả dependency trong Maven repository. Cần xem classpath, auxiliary classpath, plugin và log resolve.

### Line mapping không phải coverage

Một bytecode finding không có `LineNumberTable` vẫn có thể được phát hiện. Thiếu line mapping là hạn chế **định vị**, không nhất thiết là thiếu phân tích class. Ngược lại, có source line trong report không chứng minh toàn bộ method đã được xử lý.

## 7. Độ bao phủ luật: rule được cấu hình khác rule thực sự chạy

Một công cụ có thể cung cấp 500 rule, nhưng profile của dự án chỉ bật 180. Trong 180 rule đó, một số rule không áp dụng cho code hiện tại, một số bị bỏ qua do plugin không cài, một số lỗi do thiếu classpath hoặc timeout.

Vì vậy, ít nhất cần phân biệt:

1. **Available rules:** rule có trong phiên bản/tool package.
2. **Approved/required rules:** rule được tổ chức chọn cho policy và risk profile.
3. **Enabled rules:** rule được bật trong cấu hình thực tế.
4. **Applicable rules:** rule có đối tượng/điều kiện áp dụng trong scope.
5. **Executed/completed rules:** rule đã được thực thi thành công trên đơn vị cần xét.
6. **Validated rules:** rule đã được kiểm thử trên fixtures phù hợp và có bằng chứng chất lượng.

Các tầng này không thể hoán đổi. Một rule được bật trong YAML nhưng plugin không chạy không phải rule đã được áp dụng thành công.

## 8. Công thức rule coverage phải nói rõ mẫu số

Metric cấp cấu hình:

\[
\mathrm{RuleConfigCoverage} =
\frac{\text{Số rule bắt buộc đã bật}}
{\text{Tổng số rule bắt buộc}}
\times 100\%
\]

Metric cấp thực thi:

\[
\mathrm{RuleExecutionCoverage} =
\frac{\text{Số đơn vị rule--scope được đánh giá hoàn tất}}
{\text{Tổng số đơn vị rule--scope áp dụng được}}
\times 100\%
\]

Metric thứ nhất trả lời: **profile có bật đủ rule bắt buộc không?**

Metric thứ hai trả lời: **các rule áp dụng được có thực sự chạy hoàn tất trên những phần code cần xét?**

Ví dụ:

```text
Policy yêu cầu 100 rules.
Profile bật 90 rules.
Rule configuration coverage = 90 / 100 = 90%.

Trong 90 rules được bật, 80 rules có thể áp dụng vào scope.
75 rule-scope evaluations hoàn tất.
Rule execution coverage = 75 / 80 = 93.75%.
```

Không thể nhân hai tỷ lệ rồi gọi kết quả là “bug detection rate”. Hai metric này không đo số lỗi có trong chương trình.

## 9. Vì sao chỉ đếm số rule đã bật là chưa đủ?

Giả sử rule `SQL_INJECTION` bật trong profile. Tuy nhiên:

- Framework source model cho HTTP request chưa được cấu hình.
- JDBC sink model không được nhận diện.
- Dependency/classpath thiếu interface cần thiết.
- Module chứa repository bị loại khỏi scan.
- Scan kết thúc timeout trước khi phân tích xong.

Dashboard vẫn có thể hiển thị “rule enabled”. Nhưng **khả năng phát hiện SQL injection trong đường đi đó chưa được xác nhận**.

### Nên báo rule coverage theo rule–scope pair

Một đơn vị đo cụ thể hơn là cặp:

```text
Rule: SQL_INJECTION
Scope: module-order-service / main-source
Applicability: applicable
Execution: completed
Model: HTTP source + JDBC sink configured
```

Không phải mọi rule đều áp dụng cho mọi file. Rule về `close()` không có ý nghĩa giống nhau trên một file chỉ chứa enum. Do đó mẫu số `number_of_rules × number_of_files` thường **không phù hợp** nếu không xác định applicability.

Có thể tạo một ma trận:

| Module | Rule nullness | Rule taint SQL | Rule resource | Rule API misuse |
| --- | --- | --- | --- | --- |
| web | Applied | Applied | Applied | Applied |
| domain | Applied | Not applicable | Partial | Applied |
| batch | Partial | Applied | Applied | Not evaluated |

Trong báo cáo thật, mỗi ô cần metadata và lý do trạng thái; bảng trên chỉ là ví dụ.

## 10. “Not applicable” không được dùng để che rule không chạy

Các trạng thái nên tách:

- **Applicable:** có code/construct/source/sink thuộc điều kiện rule.
- **Not applicable:** đã xác định scope không có đối tượng mà rule kiểm tra.
- **Not evaluated:** chưa có kết quả vì rule không chạy hoặc bị bỏ qua.
- **Failed:** rule execution lỗi.
- **Completed with findings:** rule chạy xong và phát hiện vấn đề.
- **Completed without findings:** rule chạy xong nhưng không phát hiện finding trong scope.

Đặc biệt:

```text
Completed without findings != Proven defect-free
Not evaluated              != No findings
Failed                     != No findings
Not applicable             != Disabled
```

Một report chỉ có số findings bằng 0 mà không có scan status sẽ không đủ để đánh giá công cụ.

## 11. Rule coverage cũng có thể đo theo nhóm rủi ro

Không phải rule nào cũng quan trọng ngang nhau. Có thể nhóm:

| Nhóm | Ví dụ | Câu hỏi coverage |
| --- | --- | --- |
| Correctness | Null dereference, invalid bounds, bad equality | Các rule correctness bắt buộc đã bật và chạy chưa? |
| Type safety | Raw types, unchecked cast | Compiler/checker có đánh giá đúng source scope? |
| Resource lifecycle | Stream/connection không đóng | Rule có thấy allocation, ownership và exit paths? |
| Security taint | HTTP → SQL/OS/file/network sink | Source/sink/framework models có đủ? |
| Concurrency | Shared mutable state, unsafe publication | Rule có mô hình thread/lock cần thiết? |
| API misuse | Gọi API sai contract | Version/model của thư viện có khớp? |
| Maintainability | Complexity, dead code, duplication | Các policy maintainability đã được áp dụng? |

Một profile có 95% rule style nhưng 30% rule security không nên được mô tả đơn giản là “rule coverage 80%” nếu cách tính che mức độ quan trọng. Báo theo **category** và đánh dấu **required/high-risk rules** riêng.

## 12. Tỷ lệ phát hiện lỗi: đo trên ground truth

Trong đánh giá công cụ, detection rate thường được dùng theo nghĩa **recall/sensitivity** trên một tập lỗi đã biết:

\[
\mathrm{DetectionRate} = \mathrm{Recall} =
\frac{TP}{TP+FN}\times100\%
\]

Trong đó:

- **TP (true positive):** lỗi có trong ground truth và công cụ phát hiện đúng theo tiêu chí matching.
- **FN (false negative):** lỗi có trong ground truth nhưng công cụ không phát hiện.

Ví dụ:

```text
Benchmark có 50 lỗi đã xác minh.
Tool phát hiện đúng 35 lỗi.
Tool bỏ sót 15 lỗi.

Detection rate = 35 / (35 + 15) = 70%.
```

Kết luận: công cụ phát hiện 70% lỗi thuộc **benchmark và cấu hình được đánh giá**. Không thể suy ra nó sẽ phát hiện 70% mọi lỗi trong mọi hệ thống production.

### Ground truth là gì?

Ground truth là tập lỗi/trường hợp đã được gắn nhãn bằng bằng chứng độc lập, chẳng hạn:

- Bug đã được xác minh qua issue và patch.
- Vulnerability đã được chuyên gia xác nhận.
- Fixture cố ý chứa lỗi có điều kiện tái hiện rõ.
- Ca âm đã được xác minh an toàn theo contract và mô hình.
- Dataset benchmark có nhãn, kèm phiên bản và tiêu chí đánh giá.

Một danh sách warning do chính analyzer tạo ra **không phải ground truth độc lập** để đo detection rate của analyzer đó.

## 13. Ma trận confusion: cần cả TP, FP, FN và TN

|  | Có lỗi theo ground truth | Không có lỗi theo ground truth |
| --- | ---: | ---: |
| **Tool báo finding** | TP | FP |
| **Tool không báo finding** | FN | TN |

Các đại lượng:

\[
\mathrm{Precision} = \frac{TP}{TP+FP}
\]

\[
\mathrm{Recall} = \frac{TP}{TP+FN}
\]

\[
\mathrm{F1} = 2 \times
\frac{\mathrm{Precision}\times\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}
\]

Precision trả lời: **trong các finding đã báo, bao nhiêu finding đúng?**

Recall trả lời: **trong các lỗi đã biết, bao nhiêu lỗi được phát hiện?**

F1 là trung bình điều hòa của precision và recall; nó hữu ích để so sánh trong một số tình huống nhưng có thể che khác biệt giữa hai loại sai lầm. Với security analyzer, team có thể cần ưu tiên recall cho một nhóm rủi ro, đồng thời kiểm soát chi phí triage do FP.

### False-positive rate

Trên một tập âm có ground truth:

\[
\mathrm{FPR} = \frac{FP}{FP+TN}
\]

FPR phụ thuộc vào số lượng và cách chọn ca âm. Nếu benchmark chỉ có một số ít negative fixtures, FPR ước tính có độ bất định cao.

## 14. Một ví dụ tính đủ các metric

Giả sử benchmark có 100 trường hợp được gắn nhãn:

```text
40 cases có lỗi
60 cases không có lỗi

Tool báo:
  30 TP
  12 FP

Tool không báo:
  10 FN
  48 TN
```

Kết quả:

| Metric | Tính toán | Kết quả |
| --- | --- | ---: |
| Detection rate / Recall | 30 / (30 + 10) | 75% |
| Precision | 30 / (30 + 12) | 71,43% |
| False-positive rate | 12 / (12 + 48) | 20% |
| Accuracy | (30 + 48) / 100 | 78% |
| F1 | 2 × (0,7143 × 0,75) / (0,7143 + 0,75) | khoảng 73,17% |

**Accuracy** có thể gây hiểu lầm nếu tập benchmark mất cân bằng. Ví dụ 99% ca không có lỗi, một công cụ luôn im lặng có accuracy 99% nhưng recall bằng 0. Vì thế không dùng accuracy đơn độc để chọn analyzer.

## 15. Detection rate không phải số finding chia số file

Những phép chia sau **không phải detection rate**:

```text
Findings / files scanned
Rules enabled / files discovered
Warnings closed / total warnings
Known vulnerabilities / total lines of code
```

Chúng có thể là metric khác:

- Findings trên mỗi 100 file hoặc mỗi KLOC: **finding density**.
- Rules enabled / required rules: **rule configuration coverage**.
- Warnings đã xử lý / warnings được triage: **remediation progress**.
- Vulnerabilities được phát hiện / known vulnerabilities trong benchmark: **recall**.

Muốn tính detection rate, cần biết **mỗi lỗi thực** trong ground truth có được phát hiện hay không. Một bug có thể sinh 5 findings từ 5 rule; một finding có thể gộp nhiều biểu hiện của cùng root cause. Cần quy tắc matching để không đếm lặp.

## 16. Đơn vị lỗi: finding, defect, vulnerability hay root cause?

Một báo cáo có thể đếm theo:

1. **Raw findings:** từng kết quả tool xuất ra.
2. **Unique findings:** đã loại bản ghi trùng kỹ thuật.
3. **Root causes:** nguyên nhân gốc đã được nhóm.
4. **Defects:** lỗi có thể tái hiện hoặc vi phạm contract.
5. **Vulnerabilities:** rủi ro bảo mật đã được xác minh theo tiêu chí đánh giá.

Các đơn vị này khác nhau. Một method trả null trái hợp đồng có thể làm 12 caller phát warning. Một root cause có thể gây 12 finding. Nếu benchmark có **một lỗi gốc**, recall nên chấm theo root cause hoặc theo fixture đã định nghĩa, không đếm 12 findings thành 12 TP.

### Quy tắc matching phải được viết trước

- Một finding được coi là match lỗi ground truth khi nào?
- Có cần cùng rule/category không, hay chỉ cần cùng root cause?
- Một finding có thể match nhiều lỗi không?
- Một lỗi có thể được phát hiện bởi nhiều rule?
- Khi hai finding gộp chung một root cause, chấm TP một lần hay theo từng benchmark instance?
- Có tính finding ở file generated là phát hiện lỗi của source tương ứng không?

Không đổi quy tắc matching sau khi nhìn kết quả từng tool để tạo lợi thế cho một công cụ.

## 17. Xây dựng benchmark: mẫu lỗi phải đại diện cho dự án

Một benchmark hữu ích nên bao gồm:

- **Ngôn ngữ và version:** Java version, source/target hoặc `--release`.
- **Build context:** Maven/Gradle, module, classpath và annotation processors.
- **Framework:** Spring, Jakarta, JDBC, serialization, reflection nếu dự án dùng.
- **Code patterns:** nullness, taint, resource, concurrency, type safety và API misuse.
- **Độ phức tạp:** local, liên thủ tục, nhiều module, heap/alias và dynamic dispatch.
- **Trạng thái:** code thật đã vá, fixture tổng hợp, ca âm, ca chưa chắc chắn.
- **Ground truth evidence:** test, patch, contract, review hoặc tài liệu xác minh.

Benchmark chỉ có những ví dụ một method ngắn có thể đo khả năng bắt lỗi local, nhưng không đại diện cho analyzer cần hiểu framework, call graph hay dependency.

### Stratified benchmark

Có thể chia benchmark theo category và độ phức tạp:

| Nhóm | Ví dụ | Mục đích |
| --- | --- | --- |
| Local deterministic | Null literal rồi dereference | Kiểm tra rule cơ bản |
| Branch-sensitive | Guard và path condition | Kiểm tra CFG/path sensitivity |
| Interprocedural | Source qua nhiều method tới sink | Kiểm tra call summaries |
| Heap/alias | Shared object bị sửa rồi đọc | Kiểm tra heap effects |
| Framework | HTTP/JDBC/DI entry points | Kiểm tra models |
| Bytecode/API | Lỗi chỉ thấy sau compilation hoặc qua library | Kiểm tra bytecode analysis |
| Negative fixtures | Guard đúng, query parameterized | Đo false positives |

Đừng chỉ báo một tỷ lệ tổng; cung cấp breakdown theo các nhóm quan trọng.

## 18. Lỗi đã biết trong production: hữu ích nhưng không hoàn hảo

Dùng bug history làm ground truth có lợi thế vì lỗi xuất phát từ code thực tế. Tuy nhiên:

- Issue có thể mô tả triệu chứng nhưng chưa xác định root cause.
- Patch có thể sửa nhiều thứ, khó biết rule nào phát hiện chính xác lỗi.
- Một lỗi không còn trong branch hiện tại.
- Finding có thể xuất hiện trước hoặc sau khi bug được sửa.
- Code đã vá có thể thay đổi cấu trúc nên detector không còn nhìn thấy pattern ban đầu.
- Chỉ lưu bug đã được báo cáo làm thiên lệch benchmark về lỗi dễ phát hiện.

Khi dùng lịch sử production, giữ:

```text
Repository + commit buggy:
Commit fixed:
Root-cause description:
Reproduction test / evidence:
Affected module and method:
Expected analyzer finding:
Ground-truth reviewer:
Tool evaluation commit/config:
```

Chạy analyzer trên **commit buggy** để đo khả năng phát hiện, và dùng **commit fixed** làm một ca đối chứng nếu phù hợp. Đừng chỉ quét phiên bản đã vá rồi đếm finding còn lại.

## 19. Ca dương và ca âm cho một rule Java

Ví dụ rule null dereference:

```java
static int unsafe(String value) {
    return value.length();
}
```

Ca dương (theo contract cho phép null):

```java
String input = null;
int size = unsafe(input);
```

Ca âm:

```java
static int safe(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Một test suite cần xác nhận:

- Rule phát hiện đúng sink ở ca dương.
- Rule không báo ở đường an toàn có guard hợp lệ.
- Rule không báo sai nhánh không tới sink.
- Rule xử lý đúng method calls và nullable contracts trong scope.

Lưu ý: ví dụ ca dương chứng minh **một input cụ thể gây lỗi**; fixture static-analysis cần còn cấu trúc phù hợp để kiểm tra detector. Một file Java chỉ chứa `value = null` nhưng không có đường tới dereference không đủ để kiểm tra rule NPE.

## 20. Mutation testing giúp kiểm tra độ nhạy của benchmark

Mutation testing tạo các thay đổi nhỏ có chủ đích:

| Mutation | Kỳ vọng đối với rule |
| --- | --- |
| Xóa null guard | Có thể xuất hiện finding nullness |
| Thêm guard chi phối sink | Finding tương ứng được loại |
| Đổi PreparedStatement thành nối SQL | Taint rule có thể phát hiện |
| Thay try-with-resources bằng open không close | Resource rule có thể phát hiện |
| Bỏ kiểm tra quyền trước thao tác nhạy cảm | Rule authorization nếu có model cần phát hiện |
| Đổi return non-null thành nullable | Caller summary và findings cần thay đổi |

Một mutant bị “sống sót” có thể do rule không bao phủ thuộc tính đó, fixture không tới đường lỗi hoặc mutation tương đương về ngữ nghĩa. Ghi lý do thay vì tính mọi mutant sống là một FN.

Mutation testing đánh giá **khả năng phát hiện thay đổi có chủ đích trong fixture**, không tự cung cấp ground truth cho toàn bộ hệ thống.

## 21. Tỷ lệ phát hiện theo severity và category

Một tỷ lệ tổng có thể che một nhóm rủi ro có recall thấp. Ví dụ:

| Category | Known positives | TP | FN | Recall |
| --- | ---: | ---: | ---: | ---: |
| Nullness | 30 | 27 | 3 | 90% |
| SQL injection | 20 | 10 | 10 | 50% |
| Resource leak | 15 | 12 | 3 | 80% |
| Concurrency | 10 | 4 | 6 | 40% |

Tổng recall là `53 / 75 = 70,67%`, nếu mỗi benchmark instance được cân bằng trọng số như nhau. Nhưng nếu SQL injection và concurrency là nhóm rủi ro ưu tiên, **70,67% tổng** không đủ để chấp nhận tool.

Có thể báo:

- Recall theo category.
- Recall theo severity hoặc exploitability class đã định nghĩa.
- Recall local so với interprocedural.
- Recall source so với bytecode.
- Recall theo framework/module.

Không tự gộp các nhóm có số lượng/độ quan trọng khác nhau thành một phần trăm duy nhất mà không công bố trọng số.

## 22. Precision và tỷ lệ cảnh báo hữu ích

Một công cụ có recall cao nhưng phát rất nhiều false positives có thể khiến team bỏ qua cảnh báo. Precision:

\[
\mathrm{Precision} = \frac{TP}{TP+FP}
\]

Ví dụ:

```text
Tool A: 40 TP, 10 FP -> precision 80%
Tool B: 45 TP, 45 FP -> precision 50%
```

Tool B phát hiện thêm 5 lỗi trong benchmark nhưng tạo nhiều cảnh báo sai hơn. Tool A có thể tiết kiệm chi phí triage; Tool B có thể hữu ích nếu 5 lỗi thêm là rủi ro nghiêm trọng và có thể giảm FP bằng model tốt hơn.

**Không có một precision tối thiểu chung cho mọi dự án.** Chọn ngưỡng theo severity, khả năng triage, mức độ tự động hóa remediation và chi phí bỏ sót.

### Review effort cũng là một metric

Có thể đo:

- Thời gian trung vị để xác minh một finding.
- Tỷ lệ finding bị đóng là false positive sau review.
- Tỷ lệ finding chuyển thành bug/patch.
- Số root causes được xử lý trên mỗi giờ triage.
- Số finding bị reopen sau khi đóng.

Những metric này giúp hiểu **chi phí vận hành** của tool, không thay thế recall/precision trên benchmark.

## 23. Một ví dụ tính độ bao phủ theo từng chiều

Giả sử một dự án có:

```text
Eligible source files:            800
Successfully analyzed:            720
Failed/partial:                    80

Required rules in policy:          40
Enabled in actual profile:         36
Applicable rule-scope pairs:      120
Completed rule-scope pairs:       108

Ground-truth bug instances:        50
Correctly detected:                35
```

Ta có:

| Metric | Tử số / mẫu số | Kết quả |
| --- | --- | ---: |
| File coverage | 720 / 800 | 90% |
| Rule configuration coverage | 36 / 40 | 90% |
| Rule execution coverage | 108 / 120 | 90% |
| Detection rate | 35 / 50 | 70% |

Ba tỷ lệ đầu cùng bằng 90% chỉ là trùng hợp trong ví dụ. Detection rate thấp hơn không có nghĩa công cụ “quét thiếu 20% file”; nó phản ánh khả năng phát hiện trên benchmark.

Nếu 80 file chưa xử lý chứa nhiều lỗi đã biết, detection rate trên benchmark production có thể khác. Vì vậy **file coverage và detection rate phải được phân tích cùng nhau**, không cộng/trừ để suy ra nhau.

## 24. Tại sao file coverage cao vẫn có thể bỏ sót lỗi?

Các tình huống:

1. File được parse nhưng một rule cụ thể không được bật.
2. File được phân tích local nhưng rule cần interprocedural call graph.
3. File được scan nhưng thiếu dependency hoặc annotation contracts.
4. Source được quét nhưng bytecode output được analyzer khác dùng lại từ commit cũ.
5. Rule chạy nhưng không có model cho framework source/sink.
6. Path sensitivity không đủ để phát hiện một lỗi phụ thuộc điều kiện nhánh.
7. Reflection/dynamic dispatch làm call graph thiếu target.
8. Rule không bao phủ loại lỗi hoặc API mà benchmark chứa.

“File analyzed” là một tuyên bố về **đơn vị đầu vào đã xử lý**, không phải bảo đảm mọi thuộc tính của chương trình đã được phân tích sâu.

## 25. Rule coverage cao vẫn có thể không phát hiện đúng

Các tình huống:

- Profile bật đúng rule ID nhưng cấu hình severity chỉ log và không fail gate.
- Rule được chạy nhưng detector có bug.
- Rule áp dụng được ở module A nhưng module B bị excluded.
- Source/sink model không đúng phiên bản thư viện.
- Rule chỉ nhận pattern cú pháp hẹp, bỏ qua biến thể tương đương.
- Analyzer chỉ chạy intraprocedural trong khi lỗi đi qua nhiều method.
- Rule có false positives quá nhiều khiến reviewer suppress cả nhóm.

Rule coverage là chỉ số **cấu hình/thực thi**, không phải bằng chứng về độ nhạy của detector. Muốn đo chất lượng rule, cần benchmark đã gắn nhãn.

## 26. Detection rate cao vẫn không chứng minh production an toàn

Một benchmark có thể không bao gồm:

- Các framework đặc thù của dự án.
- Dependency versions hiện tại.
- Các đường gọi qua reflection hoặc plugin.
- Logic nghiệp vụ chỉ có trong production.
- Dữ liệu/role/permission đặc thù.
- Các loại lỗi mới chưa có trong bộ mẫu.

Recall 95% trên một benchmark 20 case **không đồng nghĩa 95% mọi lỗ hổng trong production được phát hiện**. Nó là kết quả trên **20 case đã chọn**, với tiêu chí matching cụ thể. Cần xem số lượng, độ đại diện, khoảng tin cậy và cách chọn benchmark.

### Khoảng bất định khi mẫu nhỏ

Nếu tool phát hiện 9/10 bug, recall quan sát là 90%, nhưng mẫu chỉ có 10 case. Thêm hoặc bỏ một case làm tỷ lệ thay đổi 10 điểm phần trăm. Không nên báo 90% với độ chính xác giả tạo mà không nói sample size.

Với benchmark lớn hơn, có thể báo confidence interval theo phương pháp thống kê phù hợp; nhưng cần nhớ các case có thể **không độc lập** nếu cùng root cause, cùng module hoặc cùng template.

## 27. So sánh hai công cụ phải giữ điều kiện công bằng

Khi đánh giá Tool A và Tool B:

| Điều kiện | Cần thống nhất |
| --- | --- |
| Source commit | Cùng commit và generated sources tương ứng |
| JDK/compiler | Cùng JDK hoặc ghi rõ khác biệt có chủ đích |
| Dependency | Cùng resolved classpath/module path |
| Scope | Cùng module, source sets và exclusions |
| Rule profile | Cùng mục tiêu category; ghi khác biệt rules |
| Time/budget | Cùng ngân sách hoặc công bố rõ |
| Environment | CPU, memory, OS và cache state khi đo hiệu năng |
| Benchmark | Cùng ground truth và matching policy |
| Review | Người gắn nhãn không thiên vị một tool |

Không cần ép hai công cụ có rule sets giống nhau nếu chúng được thiết kế cho mục tiêu khác nhau. Nhưng phải công bố **sự khác biệt đó** và tránh gọi so sánh là đối đầu trực tiếp trên cùng một phạm vi khi thực chất không cùng bài toán.

### Warm cache và cold cache

Đo thời gian nên có ít nhất:

- **Cold run:** cache sạch hoặc cache không có dữ liệu phù hợp.
- **Warm run:** cache đã được làm nóng theo cách xác định.
- **Incremental run:** sau một diff đã mô tả.

Không so Tool A ở warm cache với Tool B ở cold cache rồi kết luận Tool A nhanh hơn. Với quality metrics, giữ cùng code/benchmark/config; với performance, ghi riêng trạng thái cache.

## 28. Chuẩn hóa finding trước khi tính precision/recall

Một tool có thể phát 3 findings cho một bug, tool khác phát 1 finding. Nếu đếm raw findings, precision/recall sẽ lệch do cách trình bày.

Nên xác định:

1. **Matching unit:** fixture, root cause, vulnerability instance hay finding?
2. **Matching key:** rule/category, method/sink, path, issue ID hay reviewer decision?
3. **Duplicate policy:** nhiều findings cùng root cause được tính một lần hay nhiều lần?
4. **Partial match:** finding đúng category nhưng vị trí lệch có được coi TP không?
5. **Severity mapping:** có so severity gốc hay ánh xạ về một taxonomy chung?
6. **Uncertain label:** case không đủ bằng chứng được loại khỏi mẫu số hay báo riêng?

### Đừng ép mọi unknown thành FP hoặc FN

Một finding chưa thể xác minh vì thiếu dependency không tự động là FP. Một benchmark case không tái hiện được trên môi trường hiện tại chưa chắc không còn lỗi. Có thể cần trạng thái:

```text
TP / FP / FN / TN / UNKNOWN / OUT_OF_SCOPE
```

Chỉ tính các trường hợp đủ bằng chứng vào công thức đã công bố; báo số UNKNOWN và OUT_OF_SCOPE riêng để không tạo cảm giác chắc chắn giả.

## 29. Tính detection rate theo severity và chi phí bỏ sót

Hai lỗi có thể cùng là FN nhưng tác động khác nhau:

- Một style issue không được phát hiện.
- Một SQL injection trên endpoint public không được phát hiện.

Recall tổng có thể che rủi ro. Một nhóm có thể đặt **ngưỡng mục tiêu theo category/severity**:

```text
Security-critical fixtures:
  required recall target: policy-defined
Correctness fixtures:
  required recall target: policy-defined
Style fixtures:
  quality target: policy-defined
```

Không đưa ra một ngưỡng số chung như 90% cho mọi tool và mọi loại lỗi. Ngưỡng cần dựa vào risk appetite, benchmark đủ lớn và khả năng xử lý false positives.

### Cost-sensitive evaluation

Có thể xem:

\[
\mathrm{ExpectedCost} =
C_{FN}\times FN + C_{FP}\times FP + C_{\mathrm{run}}\times T
\]

Trong đó:

- `C_{FN}`: chi phí kỳ vọng của bỏ sót.
- `C_{FP}`: chi phí triage cảnh báo sai.
- `C_{run}`: chi phí vận hành theo đơn vị thời gian.
- `T`: thời gian chạy hoặc một đơn vị chi phí được định nghĩa.

Đây là mô hình quyết định đơn giản; hệ thống thực tế có thể cần severity, exposure, probability và impact riêng. Mục tiêu là nhắc rằng **tool tốt nhất không chỉ là tool có recall cao nhất hoặc chạy nhanh nhất**, mà phải phù hợp rủi ro và nguồn lực của dự án.

## 30. Thu thập bằng chứng file coverage từ build

Trong Maven/Gradle, cần biết plugin/task thực tế đã chạy và module nào được đưa vào. Các lệnh kiểm tra tổng quan:

```bash
mvn -pl service-a -am verify
```

```bash
./gradlew :service-a:check
```

Trên Windows, có thể dùng `gradlew.bat`. Những lệnh trên **chỉ chạy goals/tasks đã được khai báo**. `verify` hoặc `check` không mặc định kích hoạt mọi analyzer Java.

Để tính file coverage, cần report/log thể hiện:

- Danh sách tệp đủ điều kiện theo scope.
- Tệp đã được chọn.
- Tệp parse/resolve/analysis thành công.
- Tệp thất bại hoặc partial và lý do.
- Exclusions có chủ đích.
- Commit và output artifact được quét.

Nếu tool không xuất danh sách file hoàn tất, có thể cần adapter/log bổ sung hoặc chọn một metric khác có bằng chứng sẵn. **Không suy ra file coverage từ số lượng finding**.

## 31. Thu thập bằng chứng rule coverage

Hồ sơ rule coverage nên chứa:

```text
Tool and plugin version:
Approved rule inventory:
Enabled rule IDs:
Disabled required rules + reasons:
Applicable rule-scope pairs:
Completed rule-scope pairs:
Failed/skipped rules:
Rule-specific model/configuration:
Analysis completion status:
```

Ví dụ, nếu policy yêu cầu rule `NULL_DEREFERENCE` trên 12 module, nhưng module `legacy-adapter` thiếu dependency khiến checker không resolve được kiểu, đừng tính rule này là hoàn tất trên toàn 12 module. Báo:

- Rule enabled: yes.
- Applicable modules: 12.
- Completed modules: 11.
- Failed/unresolved: 1.

**Tỷ lệ execution coverage** là `11 / 12` nếu các module được xác định đều applicable và mỗi module là một đơn vị trọng số như nhau. Nếu module có trọng số/rule applicability khác, phải dùng định nghĩa khác và nêu rõ.

## 32. Đánh giá detection rate bằng một bộ fixture Java

Một fixture nên có:

```text
case-id: NPE-001
category: nullness
source: src/testFixtures/java/cases/UnsafeName.java
ground-truth: TRUE_POSITIVE
evidence: test missing-key produces NullPointerException
expected-rule-family: null-dereference
expected-sink: String.trim
```

Một ca âm:

```text
case-id: NPE-002
category: nullness
source: src/testFixtures/java/cases/GuardedName.java
ground-truth: NEGATIVE
evidence: null guard dominates dereference on all normal paths
expected-rule-family: null-dereference
```

Đây là metadata minh họa, không phải format bắt buộc của tool. Khi chạy analyzer:

1. Ghi kết quả raw.
2. Ánh xạ finding tới case/rule/sink theo matching policy.
3. Review TP/FP/FN/TN.
4. Giữ trace và lý do label.
5. Chạy lại sau khi đổi analyzer/config để biết regression.

## 33. Vì sao một bộ benchmark chỉ có code cố ý lỗi là không đủ?

Nếu mọi fixture đều có lỗi, công cụ có thể phát warning rất rộng mà vẫn đạt recall 100%. Nó có thể tạo nhiều false positives trên code an toàn.

Một benchmark cần:

- Positive cases có root cause và expected finding.
- Negative cases gần giống nhưng có guard/contract đúng.
- Boundary cases.
- Contexts khác nhau cho cùng helper.
- Trường hợp thiếu classpath/model để xác định cách tool phản ứng.
- Các ca không áp dụng cho rule.

Một detector báo mọi `String.length()` là nguy hiểm có thể “bắt” tất cả ca dương NPE nhưng cũng báo mọi ca an toàn. Recall cao một mình không chứng minh chất lượng tốt.

## 34. Khi nào dùng file coverage, rule coverage hay detection rate để chọn công cụ?

| Mục tiêu quyết định | Metric quan trọng | Bằng chứng bổ sung |
| --- | --- | --- |
| Tool có quét hết module cần thiết không? | File/source/class coverage | Parse failures, exclusions, build scope |
| Profile có bật đúng policy không? | Rule configuration coverage | Required rule inventory, rule IDs |
| Rules có thực sự chạy không? | Rule execution coverage | Rule-scope pairs, skipped/failed logs |
| Tool có bắt được loại bug mục tiêu không? | Detection rate/recall | Ground-truth benchmark theo category |
| Tool có quá nhiều cảnh báo sai không? | Precision/FPR | Labeled negative fixtures, triage history |
| Tool có phù hợp vận hành không? | Runtime, memory, triage cost | Cold/warm/incremental runs |
| Tool có giữ kết quả qua upgrade không? | Regression stability | Fixed fixtures, versioned reports |

Không nên xếp hạng analyzer bằng một tổng điểm duy nhất nếu không công bố trọng số và cách xử lý metric thiếu dữ liệu. Một tool có file coverage thấp vì không hỗ trợ generated code có thể vẫn rất tốt cho một nhóm rule chuyên sâu; ngược lại, tool quét hết repository nhưng không có rule cho rủi ro mục tiêu thì không phù hợp mục tiêu ấy.

## 35. Các lỗi diễn giải metric thường gặp

1. **Lấy số file có warning chia số file được quét làm file coverage.** File an toàn vẫn có thể được phân tích hoàn tất mà không có warning.
2. **Lấy số rule bật chia số rule có trong sản phẩm làm rule coverage.** Có thể không phản ánh policy required và applicability.
3. **Lấy số findings chia số bug đã biết làm recall.** Một bug có thể có nhiều findings, và finding có thể sai.
4. **Gọi 0 findings là detection rate 100%.** Có thể scan không chạy hoặc không có ground truth.
5. **Dùng số dòng source làm mẫu số file coverage.** Đây là một metric khác.
6. **Tính generated code trong mẫu số nhưng không nói rõ.** Làm so sánh giữa công cụ thiếu công bằng.
7. **Bỏ tệp parse lỗi khỏi mẫu số sau khi thấy kết quả.** Có thể làm coverage tăng giả tạo.
8. **Coi rule không áp dụng là rule chạy thành công.** Hai trạng thái khác nhau.
9. **Coi enabled là executed.** Cấu hình bật không chứng minh plugin đã chạy.
10. **Coi completed without findings là proven safe.** Đây chỉ là kết quả của scope/rules/model cụ thể.
11. **Dùng benchmark không có negative fixtures.** Không đo được FP/precision một cách có ý nghĩa.
12. **Dùng production bug history làm ground truth hoàn hảo.** Issue/patch có thể thiếu nhãn root cause.
13. **Không cố định JDK và dependencies khi so tool.** Kết quả khác nhau có thể do input khác.
14. **Đếm mỗi warning là một lỗi.** Duplicates và triệu chứng cùng root cause làm lệch recall.
15. **Gộp mọi category thành một recall.** Có thể che nhóm bảo mật yếu.
16. **Báo tỷ lệ không kèm sample size.** 9/10 khác độ tin cậy với 900/1.000.
17. **Đổi matching policy giữa các tool.** Tạo so sánh thiên lệch.
18. **Bỏ UNKNOWN khỏi report mà không nói.** Làm người đọc tưởng mọi case đã được phân loại.
19. **So cold run của tool này với warm run của tool kia.** Kết luận performance thiếu công bằng.
20. **Tăng coverage bằng exclusions.** Số đẹp hơn nhưng phần code chưa được phân tích lớn hơn.

## 36. Quy trình đánh giá một công cụ Java

### Bước 1 — Chốt câu hỏi đánh giá

Bạn cần quét thêm source files, thêm rule security, tăng recall nullness, giảm false positives hay giảm thời gian CI? Một lần đánh giá nên có mục tiêu chính và tiêu chí đạt rõ.

### Bước 2 — Xác định scope và ground truth

Chốt repository/commit, modules, source sets, JDK, classpath, framework và tập lỗi đã xác minh. Định nghĩa tệp đủ điều kiện, rule áp dụng và matching policy.

### Bước 3 — Chạy và ghi trạng thái

Lưu file inventory, rule inventory, execution log, analyzer version/config và scan completion. Phân biệt failed, skipped, partial, excluded.

### Bước 4 — Triage findings

Xác minh true/false/unknown, gom duplicate theo root cause nhưng giữ raw findings. Ghi lý do từng nhãn.

### Bước 5 — Tính metric theo từng mẫu số

Báo file coverage, rule configuration/execution coverage, recall, precision, FPR và runtime riêng.

### Bước 6 — Phân tích theo category

Không để recall tổng che nullness, SQL, resource, concurrency hoặc API misuse.

### Bước 7 — Chạy đối chứng

So với tool hiện tại, full scan, positive/negative fixtures và các phiên bản tool khác nếu cần. Giữ cùng điều kiện.

### Bước 8 — Quyết định và ghi giới hạn

Nêu tool phù hợp nhóm rule nào, module nào, chi phí nào, điểm yếu nào và những vùng chưa đo được.

## 37. Bảng báo cáo tối thiểu nên có

Một báo cáo đánh giá có thể dùng cấu trúc:

```text
Project:
Commit:
JDK / build tool:
Analyzer / version:
Ruleset / configuration:

FILE COVERAGE
  Eligible files:
  Completed files:
  Partial / failed:
  Excluded by policy:
  Coverage:

RULE COVERAGE
  Required rules:
  Enabled required rules:
  Applicable rule-scope pairs:
  Completed rule-scope pairs:
  Failed / skipped:
  Config coverage:
  Execution coverage:

DETECTION
  Ground-truth positives:
  TP:
  FN:
  Recall:
  FP:
  Precision:
  Negative fixtures:
  UNKNOWN / out of scope:

OPERATIONS
  Cold runtime:
  Warm runtime:
  Incremental runtime:
  Peak memory:
  Median triage time:

LIMITATIONS / DECISION
  Known blind spots:
  Model/classpath gaps:
  Categories accepted:
  Follow-up actions:
```

Đây là template báo cáo do bài học đề xuất. Hãy bỏ trường không đo được và ghi `not measured` hoặc `unknown`; **không tự điền giá trị ước lượng như số đo thực**.

## 38. Bài tập thực hành

### Bài A — Tính file coverage đúng mẫu số

Một module có 500 tệp Java thuộc scope. Scanner:

- Phân tích hoàn tất 430 tệp.
- Parse lỗi 20 tệp.
- Partial 10 tệp.
- 40 tệp bị loại theo policy.

1. Xác định mẫu số eligible.
2. Tính file coverage nếu chỉ completed được tính tử số.
3. Báo riêng partial, failed và excluded.
4. Nếu ai đó tính `430 / 500`, kết quả đó diễn đạt điều gì và vì sao không phải coverage theo scope đã định nghĩa?

### Bài B — Rule configuration và execution coverage

Policy yêu cầu 50 rules. Profile bật 45. Trong 45 rule:

- 40 applicable.
- 36 rule-scope pairs completed.
- 2 failed.
- 2 chưa được đánh giá do timeout.

1. Tính configuration coverage.
2. Tính execution coverage trên applicable pairs.
3. Ghi trạng thái cho 4 cặp còn lại.
4. Vì sao không thể nói tool có “90% detection rate”?

### Bài C — Tính confusion matrix

Benchmark có 80 positive cases và 120 negative cases. Tool:

- Phát hiện đúng 60 positive.
- Bỏ sót 20 positive.
- Báo nhầm 30 negative.
- Không báo 90 negative.

Hãy tính recall, precision, FPR, accuracy và F1. Giải thích metric nào hữu ích hơn nếu mục tiêu là giảm bỏ sót SQL injection.

### Bài D — Đơn vị đếm bug

Một root cause làm 8 caller phát cảnh báo; một analyzer xuất 8 findings, analyzer khác xuất 2 findings. Ground truth ghi một lỗi gốc. Hãy thiết kế matching policy để so recall công bằng và vẫn giữ được vị trí/caller để remediation.

### Bài E — Benchmark dương/âm

Thiết kế ít nhất:

- 3 fixture nullness có lỗi.
- 3 fixture nullness an toàn.
- 2 fixture taint SQL có nguy cơ.
- 2 fixture parameterized query an toàn.

Mỗi fixture phải có ID, category, expected outcome, evidence, tool/version và scope. Nêu cách kiểm tra path trace và rule ID.

### Bài F — Đọc metric mâu thuẫn

Tool A có file coverage 99%, rule execution coverage 65%, recall 90% trên 10 bug. Tool B có file coverage 90%, rule execution coverage 95%, recall 80% trên cùng 10 bug. Bạn cần hỏi thêm gì trước khi chọn? Vì sao chưa thể nói A “tốt hơn toàn diện”?

### Bài G — Tính line-weighted coverage

Một tập scope có 10.000 LOC. Tệp được phân tích hoàn tất chứa 8.000 LOC, nhưng 2.000 LOC còn lại nằm trong hai tệp lớn có logic quan trọng. Tính line-weighted coverage, so với file coverage nếu 90/100 file hoàn tất và nêu hạn chế của cả hai metric.

### Bài H — Đánh giá quality gate

CI báo `0 findings`, nhưng log cho thấy module `payment` bị skip do thiếu classpath và scanner timeout. Hãy phân loại:

- File coverage.
- Rule execution coverage.
- Detection rate.
- Scan status.

Viết lại một báo cáo trung thực thay cho “build an toàn”.

### Bài I — Xây quyết định chọn tool

Một nhóm muốn thêm analyzer để phát hiện lỗi liên thủ tục trong Spring/JDBC. Hãy xác định:

1. Scope file/module/dependency.
2. Required rules và source/sink models.
3. Benchmark positives/negatives.
4. Metric coverage và detection.
5. Chi phí runtime/triage.
6. Điều kiện chấp nhận và blind spots phải ghi.

### Tiêu chí hoàn thành

| Năng lực | Hoàn thành khi |
| --- | --- |
| Định nghĩa mẫu số | Mỗi metric có tử số, mẫu số, scope, exclusions |
| Phân loại file | Tách discovered, eligible, completed, failed, excluded |
| Phân loại rule | Tách available, required, enabled, applicable, executed |
| Đo detection | Có ground truth, TP/FN và matching policy |
| Đo false positives | Có negative cases, FP/precision/FPR |
| So sánh công bằng | Cùng commit, JDK, classpath, scope và benchmark |
| Báo bất định | Có sample size, unknown và giới hạn |
| Quyết định | Dùng nhiều metric theo mục tiêu và risk profile |

## 39. Câu hỏi tự kiểm tra cuối bài

1. File coverage đo điều gì và vì sao không đo tỷ lệ bug đã phát hiện?
2. Những loại tệp Java nào cần quyết định đưa vào hoặc loại khỏi scope?
3. Discovered, eligible, selected, completed, partial và failed khác nhau thế nào?
4. Vì sao source file coverage không tương đương compiled class coverage?
5. Line-weighted coverage bổ sung điều gì và có giới hạn gì?
6. Available, required, enabled, applicable và executed rules khác nhau thế nào?
7. Tại sao rule enabled không chứng minh rule đã chạy trên module?
8. Rule execution coverage nên dùng rule–scope pairs khi nào?
9. Detection rate/recall có mẫu số là gì?
10. Ground truth có thể lấy từ đâu và vì sao report của chính analyzer không phải ground truth độc lập?
11. TP, FP, FN, TN được định nghĩa ra sao?
12. Precision khác recall thế nào?
13. Tại sao accuracy có thể gây hiểu lầm khi benchmark mất cân bằng?
14. Một bug gốc có 10 findings thì cần matching policy gì?
15. Vì sao benchmark cần cả positive và negative fixtures?
16. Mutation testing giúp đánh giá điều gì và không chứng minh điều gì?
17. Tại sao recall tổng có thể che nhóm SQL injection có recall thấp?
18. Vì sao sample size 10 không cho cùng độ tin cậy như sample size 1.000?
19. Khi so hai tool, điều kiện build và môi trường nào cần thống nhất?
20. Làm sao phân biệt scanner không có findings với scanner chưa hoàn thành?
21. Khi nào file coverage cao nhưng detection rate thấp?
22. Khi nào rule coverage cao nhưng tool vẫn bỏ sót lỗi?
23. Vì sao không nên loại parse failures khỏi mẫu số sau khi đã xem kết quả?
24. Những metric vận hành nào giúp đánh giá chi phí false positives?
25. Một báo cáo chọn tool cần nêu những blind spots nào?

**Ghi nhớ:** **Độ bao phủ tệp**, **độ bao phủ luật** và **tỷ lệ phát hiện lỗi** là ba trục đo khác nhau. File coverage nói về **phần đầu vào thuộc scope đã được xử lý hoàn tất**; rule coverage nói về **quy tắc bắt buộc đã được bật, áp dụng và thực thi đến đâu**; detection rate/recall nói về **tỷ lệ lỗi đã biết trong ground truth mà công cụ phát hiện đúng**. Mỗi tỷ lệ phải có tử số, mẫu số, scope, exclusions, version và trạng thái scan rõ ràng. Hãy thêm precision/false-positive metrics, positive/negative fixtures, benchmark theo category và chi phí triage để đánh giá toàn diện. **Không có finding không có nghĩa không có lỗi; một con số coverage cao cũng không thay thế bằng chứng rằng analyzer đã chạy đúng rule trên đúng mã và có khả năng phát hiện loại lỗi cần quan tâm.**
# Phân biệt độ bao phủ tệp, độ bao phủ luật và tỷ lệ phát hiện lỗi

## 1. Ba con số phần trăm không trả lời cùng một câu hỏi

Một nhóm Java đánh giá công cụ phân tích tĩnh và nhận báo cáo:

```text
File coverage:       92%
Rule coverage:       78%
Detection rate:      64%
```

Những con số này có vẻ dễ hiểu, nhưng cần hỏi:

- **92% tệp nào?** Toàn bộ repository, chỉ source sản phẩm, hay cả generated code, test source và bytecode?
- **78% luật nào?** Số rule được bật trong profile, số rule thực sự chạy, hay số cặp rule–tệp có thể áp dụng?
- **64% lỗi nào?** Tỷ lệ phát hiện trên benchmark đã gắn nhãn, trên lỗi được cấy vào fixture, hay trên các issue được reviewer xác nhận?

Một analyzer có thể xử lý 100% tệp nhưng chỉ bật vài rule. Nó có thể bật đủ rule nhưng thiếu classpath nên không phân tích được nhiều method. Nó cũng có thể chạy đủ rule nhưng bỏ sót phần lớn lỗi trong benchmark.

Bài **“Phân biệt độ bao phủ tệp, độ bao phủ luật và tỷ lệ phát hiện lỗi”** thuộc chương **Đánh giá và chọn công cụ** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo/false positive và tích hợp công cụ vào IDE, build, CI. Bài này trình bày cách định nghĩa mẫu số, thu thập bằng chứng và đọc đúng các chỉ số khi lựa chọn hoặc đánh giá analyzer.

Sau bài học, người học có thể:

1. Định nghĩa **file coverage**, **rule coverage** và **detection rate** với tử số, mẫu số và phạm vi cụ thể.
2. Phân biệt tệp được phát hiện, thuộc scope, được xử lý thành công và chỉ được thử quét.
3. Phân biệt rule được cấu hình, bật, áp dụng được và thực sự hoàn thành đánh giá.
4. Tính detection rate/recall dựa trên tập lỗi đã biết, đồng thời đọc precision và false-positive rate.
5. Thiết kế benchmark Java có ground truth, ca dương, ca âm, ca biên và mutation tests.
6. So sánh công cụ trên cùng commit, JDK, classpath, source sets, ruleset và điều kiện chạy.
7. Tránh suy diễn “không có cảnh báo” thành “không có lỗi” khi scan thiếu scope hoặc chưa hoàn thành.
8. Dùng các chỉ số cùng bằng chứng và chi phí vận hành để đưa ra quyết định chọn công cụ.

## 2. Ba đại lượng chính

| Đại lượng | Câu hỏi nó trả lời | Đơn vị đếm thường dùng |
| --- | --- | --- |
| **Độ bao phủ tệp (file coverage)** | Bao nhiêu phần của tập tệp thuộc phạm vi đã được phân tích hoàn tất? | Tệp source, class, module hoặc đơn vị phân tích được định nghĩa |
| **Độ bao phủ luật (rule coverage)** | Bao nhiêu quy tắc cần áp dụng đã được cấu hình và thực thi thành công trên phạm vi thích hợp? | Rule, rule–module hoặc rule–file pair |
| **Tỷ lệ phát hiện lỗi (detection rate)** | Trong số lỗi đã biết có trong tập đánh giá, công cụ phát hiện được bao nhiêu? | Lỗi/vulnerability có ground truth |

Không có một mẫu số phổ quát cho cả ba. Trước khi công bố tỷ lệ, hãy ghi:

```text
Metric name:
Numerator:
Denominator:
Scope:
Excluded items:
Tool/version/configuration:
Commit and runtime environment:
Completion status:
```

Nếu không nêu các trường này, con số phần trăm khó tái lập và dễ gây hiểu nhầm.

## 3. Độ bao phủ tệp: xác định đúng tập tệp cần quét

Một công thức đơn giản:

\[
\mathrm{FileCoverage} =
\frac{\text{Số tệp trong scope được phân tích hoàn tất}}
{\text{Tổng số tệp đủ điều kiện trong scope}}
\times 100\%
\]

Ví dụ:

```text
Repository có 1.000 file Java được xác định thuộc scope.
Analyzer hoàn thành phân tích 920 file.
File coverage = 920 / 1.000 = 92%.
```

Kết luận hợp lệ: **92% số file Java thuộc scope đã được xử lý hoàn tất theo định nghĩa của phép đo**.

Kết luận không hợp lệ: “92% mã nguồn an toàn”, “92% dòng lệnh đã được kiểm tra mọi lỗi” hoặc “công cụ phát hiện được 92% bug”.

### Tệp nào thuộc mẫu số?

Phải công bố chính sách đối với:

- `src/main/java`: mã sản phẩm.
- `src/test/java`: test code.
- Source generated bởi annotation processor hoặc code generator.
- Integration tests và test fixtures.
- `module-info.java`.
- Source thuộc nhiều module Maven/Gradle.
- Java source được đưa vào qua source set tùy chỉnh.
- Bytecode trong `target/classes`, `build/classes` hoặc JAR.
- Dependency bytecode bên thứ ba.

Không trộn số lượng source files với class files trong một mẫu số mà không giải thích. Một file Java có thể sinh nhiều class files do nested classes, anonymous classes và lambdas; ngược lại, một class file có thể được sinh ra mà không có source trực tiếp trong repository.

## 4. Độ bao phủ tệp cần phân biệt discovered, eligible và completed

Không phải mọi tệp công cụ nhìn thấy đều phải phân tích; cũng không phải tệp được liệt kê là đã phân tích.

| Trạng thái | Ý nghĩa | Xử lý trong metric |
| --- | --- | --- |
| **Discovered** | Công cụ nhận diện được tệp | Chưa đủ để tính vào tử số |
| **Eligible/in scope** | Tệp thuộc phạm vi đã thống nhất | Thường thuộc mẫu số |
| **Selected** | Tệp được đưa vào lần chạy này | Không đồng nghĩa hoàn tất |
| **Analyzed/completed** | Công cụ xử lý tệp thành công theo tiêu chí đã định | Có thể tính vào tử số |
| **Partial** | Chỉ một phần nội dung/analysis được xử lý | Báo riêng; không tự tính là hoàn tất |
| **Failed/unresolved** | Parse, resolve hoặc analysis thất bại | Không tính là completed |
| **Excluded by policy** | Bị loại trừ có chủ đích và được ghi rõ | Ngoài mẫu số của metric scope đã công bố |

Ví dụ, scanner phát hiện 1.000 file, loại 100 file generated theo policy, 50 file không parse được và phân tích thành công 850 trong số 900 file đủ điều kiện:

\[
\mathrm{FileCoverage} = \frac{850}{900}\times100\% \approx 94.44\%
\]

Không nên dùng `850 / 1.000` rồi gọi là file coverage trong-scope, vì 100 file đã được loại trừ. Có thể công bố thêm discovery/selection statistics để người đọc thấy phần loại trừ.

### Đừng giấu lỗi parse bằng exclusion

Một file không parse được do syntax mới hoặc bytecode version không hỗ trợ không tự động trở thành “out of scope”. Nếu nó vốn thuộc scope, trạng thái đúng là **failed/unresolved**, trừ khi policy có lý do rõ ràng để loại. Thêm pattern vào exclusions chỉ để tăng phần trăm là thao túng metric.

## 5. Đếm tệp hay cân theo kích thước?

File coverage theo số lượng coi một file 20 dòng và một file 5.000 dòng có trọng số như nhau. Điều này dễ hiểu, nhưng có thể che việc những file lớn chứa phần lớn logic chưa được quét.

Có thể báo thêm **line-weighted coverage**:

\[
\frac{\text{Số dòng thuộc các tệp được phân tích hoàn tất}}
{\text{Tổng số dòng thuộc các tệp trong scope}}
\times 100\%
\]

Hoặc theo module, mỗi module có trọng số bằng nhau khi báo mức bao phủ giữa các nhóm sản phẩm.

Những metric này cũng có giới hạn:

- Dòng trống/comment có thể làm lệch trọng số nếu không dùng LOC thống nhất.
- Generated code có thể rất dài nhưng ít logic do developer viết.
- LOC không đo độ phức tạp hoặc rủi ro.
- Một tệp partial có thể có một số dòng được parse; cách tính partial phải được mô tả.

**Khuyến nghị:** báo số tệp completed và line-weighted coverage riêng nếu chúng phục vụ hai mục đích khác nhau; không thay metric gốc âm thầm.

## 6. Source coverage và bytecode coverage là hai phép đo khác nhau

Phân tích source thường dựa trên AST, compiler symbols hoặc source model. Phân tích bytecode dựa trên class files và có thể nhìn được các pattern sau compile. Mẫu số của chúng khác nhau:

| Loại | Mẫu số có thể dùng | Rủi ro nếu diễn giải sai |
| --- | --- | --- |
| Java source file coverage | Tệp .java đủ điều kiện trong repository | Không chứng minh mọi class file sinh ra đã được quét |
| Compiled class coverage | Class files thuộc output/module scope | Có thể đếm synthetic/inner classes khác với số source |
| JAR coverage | Artifact/JAR đã resolve và quét | Không cho biết mọi class bên trong đã được phân tích thành công |
| Dependency coverage | Dependency artifacts được đưa vào analysis | Không chứng minh implementation của dependency được phân tích sâu |

Ví dụ, SpotBugs phân tích bytecode. Một report “đã quét 100% class files trong `target/classes`” không có nghĩa nó đã phân tích source của tất cả dependency trong Maven repository. Cần xem classpath, auxiliary classpath, plugin và log resolve.

### Line mapping không phải coverage

Một bytecode finding không có `LineNumberTable` vẫn có thể được phát hiện. Thiếu line mapping là hạn chế **định vị**, không nhất thiết là thiếu phân tích class. Ngược lại, có source line trong report không chứng minh toàn bộ method đã được xử lý.

## 7. Độ bao phủ luật: rule được cấu hình khác rule thực sự chạy

Một công cụ có thể cung cấp 500 rule, nhưng profile của dự án chỉ bật 180. Trong 180 rule đó, một số rule không áp dụng cho code hiện tại, một số bị bỏ qua do plugin không cài, một số lỗi do thiếu classpath hoặc timeout.

Vì vậy, ít nhất cần phân biệt:

1. **Available rules:** rule có trong phiên bản/tool package.
2. **Approved/required rules:** rule được tổ chức chọn cho policy và risk profile.
3. **Enabled rules:** rule được bật trong cấu hình thực tế.
4. **Applicable rules:** rule có đối tượng/điều kiện áp dụng trong scope.
5. **Executed/completed rules:** rule đã được thực thi thành công trên đơn vị cần xét.
6. **Validated rules:** rule đã được kiểm thử trên fixtures phù hợp và có bằng chứng chất lượng.

Các tầng này không thể hoán đổi. Một rule được bật trong YAML nhưng plugin không chạy không phải rule đã được áp dụng thành công.

## 8. Công thức rule coverage phải nói rõ mẫu số

Metric cấp cấu hình:

\[
\mathrm{RuleConfigCoverage} =
\frac{\text{Số rule bắt buộc đã bật}}
{\text{Tổng số rule bắt buộc}}
\times 100\%
\]

Metric cấp thực thi:

\[
\mathrm{RuleExecutionCoverage} =
\frac{\text{Số đơn vị rule--scope được đánh giá hoàn tất}}
{\text{Tổng số đơn vị rule--scope áp dụng được}}
\times 100\%
\]

Metric thứ nhất trả lời: **profile có bật đủ rule bắt buộc không?**

Metric thứ hai trả lời: **các rule áp dụng được có thực sự chạy hoàn tất trên những phần code cần xét?**

Ví dụ:

```text
Policy yêu cầu 100 rules.
Profile bật 90 rules.
Rule configuration coverage = 90 / 100 = 90%.

Trong 90 rules được bật, 80 rules có thể áp dụng vào scope.
75 rule-scope evaluations hoàn tất.
Rule execution coverage = 75 / 80 = 93.75%.
```

Không thể nhân hai tỷ lệ rồi gọi kết quả là “bug detection rate”. Hai metric này không đo số lỗi có trong chương trình.

## 9. Vì sao chỉ đếm số rule đã bật là chưa đủ?

Giả sử rule `SQL_INJECTION` bật trong profile. Tuy nhiên:

- Framework source model cho HTTP request chưa được cấu hình.
- JDBC sink model không được nhận diện.
- Dependency/classpath thiếu interface cần thiết.
- Module chứa repository bị loại khỏi scan.
- Scan kết thúc timeout trước khi phân tích xong.

Dashboard vẫn có thể hiển thị “rule enabled”. Nhưng **khả năng phát hiện SQL injection trong đường đi đó chưa được xác nhận**.

### Nên báo rule coverage theo rule–scope pair

Một đơn vị đo cụ thể hơn là cặp:

```text
Rule: SQL_INJECTION
Scope: module-order-service / main-source
Applicability: applicable
Execution: completed
Model: HTTP source + JDBC sink configured
```

Không phải mọi rule đều áp dụng cho mọi file. Rule về `close()` không có ý nghĩa giống nhau trên một file chỉ chứa enum. Do đó mẫu số `number_of_rules × number_of_files` thường **không phù hợp** nếu không xác định applicability.

Có thể tạo một ma trận:

| Module | Rule nullness | Rule taint SQL | Rule resource | Rule API misuse |
| --- | --- | --- | --- | --- |
| web | Applied | Applied | Applied | Applied |
| domain | Applied | Not applicable | Partial | Applied |
| batch | Partial | Applied | Applied | Not evaluated |

Trong báo cáo thật, mỗi ô cần metadata và lý do trạng thái; bảng trên chỉ là ví dụ.

## 10. “Not applicable” không được dùng để che rule không chạy

Các trạng thái nên tách:

- **Applicable:** có code/construct/source/sink thuộc điều kiện rule.
- **Not applicable:** đã xác định scope không có đối tượng mà rule kiểm tra.
- **Not evaluated:** chưa có kết quả vì rule không chạy hoặc bị bỏ qua.
- **Failed:** rule execution lỗi.
- **Completed with findings:** rule chạy xong và phát hiện vấn đề.
- **Completed without findings:** rule chạy xong nhưng không phát hiện finding trong scope.

Đặc biệt:

```text
Completed without findings != Proven defect-free
Not evaluated              != No findings
Failed                     != No findings
Not applicable             != Disabled
```

Một report chỉ có số findings bằng 0 mà không có scan status sẽ không đủ để đánh giá công cụ.

## 11. Rule coverage cũng có thể đo theo nhóm rủi ro

Không phải rule nào cũng quan trọng ngang nhau. Có thể nhóm:

| Nhóm | Ví dụ | Câu hỏi coverage |
| --- | --- | --- |
| Correctness | Null dereference, invalid bounds, bad equality | Các rule correctness bắt buộc đã bật và chạy chưa? |
| Type safety | Raw types, unchecked cast | Compiler/checker có đánh giá đúng source scope? |
| Resource lifecycle | Stream/connection không đóng | Rule có thấy allocation, ownership và exit paths? |
| Security taint | HTTP → SQL/OS/file/network sink | Source/sink/framework models có đủ? |
| Concurrency | Shared mutable state, unsafe publication | Rule có mô hình thread/lock cần thiết? |
| API misuse | Gọi API sai contract | Version/model của thư viện có khớp? |
| Maintainability | Complexity, dead code, duplication | Các policy maintainability đã được áp dụng? |

Một profile có 95% rule style nhưng 30% rule security không nên được mô tả đơn giản là “rule coverage 80%” nếu cách tính che mức độ quan trọng. Báo theo **category** và đánh dấu **required/high-risk rules** riêng.

## 12. Tỷ lệ phát hiện lỗi: đo trên ground truth

Trong đánh giá công cụ, detection rate thường được dùng theo nghĩa **recall/sensitivity** trên một tập lỗi đã biết:

\[
\mathrm{DetectionRate} = \mathrm{Recall} =
\frac{TP}{TP+FN}\times100\%
\]

Trong đó:

- **TP (true positive):** lỗi có trong ground truth và công cụ phát hiện đúng theo tiêu chí matching.
- **FN (false negative):** lỗi có trong ground truth nhưng công cụ không phát hiện.

Ví dụ:

```text
Benchmark có 50 lỗi đã xác minh.
Tool phát hiện đúng 35 lỗi.
Tool bỏ sót 15 lỗi.

Detection rate = 35 / (35 + 15) = 70%.
```

Kết luận: công cụ phát hiện 70% lỗi thuộc **benchmark và cấu hình được đánh giá**. Không thể suy ra nó sẽ phát hiện 70% mọi lỗi trong mọi hệ thống production.

### Ground truth là gì?

Ground truth là tập lỗi/trường hợp đã được gắn nhãn bằng bằng chứng độc lập, chẳng hạn:

- Bug đã được xác minh qua issue và patch.
- Vulnerability đã được chuyên gia xác nhận.
- Fixture cố ý chứa lỗi có điều kiện tái hiện rõ.
- Ca âm đã được xác minh an toàn theo contract và mô hình.
- Dataset benchmark có nhãn, kèm phiên bản và tiêu chí đánh giá.

Một danh sách warning do chính analyzer tạo ra **không phải ground truth độc lập** để đo detection rate của analyzer đó.

## 13. Ma trận confusion: cần cả TP, FP, FN và TN

|  | Có lỗi theo ground truth | Không có lỗi theo ground truth |
| --- | ---: | ---: |
| **Tool báo finding** | TP | FP |
| **Tool không báo finding** | FN | TN |

Các đại lượng:

\[
\mathrm{Precision} = \frac{TP}{TP+FP}
\]

\[
\mathrm{Recall} = \frac{TP}{TP+FN}
\]

\[
\mathrm{F1} = 2 \times
\frac{\mathrm{Precision}\times\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}
\]

Precision trả lời: **trong các finding đã báo, bao nhiêu finding đúng?**

Recall trả lời: **trong các lỗi đã biết, bao nhiêu lỗi được phát hiện?**

F1 là trung bình điều hòa của precision và recall; nó hữu ích để so sánh trong một số tình huống nhưng có thể che khác biệt giữa hai loại sai lầm. Với security analyzer, team có thể cần ưu tiên recall cho một nhóm rủi ro, đồng thời kiểm soát chi phí triage do FP.

### False-positive rate

Trên một tập âm có ground truth:

\[
\mathrm{FPR} = \frac{FP}{FP+TN}
\]

FPR phụ thuộc vào số lượng và cách chọn ca âm. Nếu benchmark chỉ có một số ít negative fixtures, FPR ước tính có độ bất định cao.

## 14. Một ví dụ tính đủ các metric

Giả sử benchmark có 100 trường hợp được gắn nhãn:

```text
40 cases có lỗi
60 cases không có lỗi

Tool báo:
  30 TP
  12 FP

Tool không báo:
  10 FN
  48 TN
```

Kết quả:

| Metric | Tính toán | Kết quả |
| --- | --- | ---: |
| Detection rate / Recall | 30 / (30 + 10) | 75% |
| Precision | 30 / (30 + 12) | 71,43% |
| False-positive rate | 12 / (12 + 48) | 20% |
| Accuracy | (30 + 48) / 100 | 78% |
| F1 | 2 × (0,7143 × 0,75) / (0,7143 + 0,75) | khoảng 73,17% |

**Accuracy** có thể gây hiểu lầm nếu tập benchmark mất cân bằng. Ví dụ 99% ca không có lỗi, một công cụ luôn im lặng có accuracy 99% nhưng recall bằng 0. Vì thế không dùng accuracy đơn độc để chọn analyzer.

## 15. Detection rate không phải số finding chia số file

Những phép chia sau **không phải detection rate**:

```text
Findings / files scanned
Rules enabled / files discovered
Warnings closed / total warnings
Known vulnerabilities / total lines of code
```

Chúng có thể là metric khác:

- Findings trên mỗi 100 file hoặc mỗi KLOC: **finding density**.
- Rules enabled / required rules: **rule configuration coverage**.
- Warnings đã xử lý / warnings được triage: **remediation progress**.
- Vulnerabilities được phát hiện / known vulnerabilities trong benchmark: **recall**.

Muốn tính detection rate, cần biết **mỗi lỗi thực** trong ground truth có được phát hiện hay không. Một bug có thể sinh 5 findings từ 5 rule; một finding có thể gộp nhiều biểu hiện của cùng root cause. Cần quy tắc matching để không đếm lặp.

## 16. Đơn vị lỗi: finding, defect, vulnerability hay root cause?

Một báo cáo có thể đếm theo:

1. **Raw findings:** từng kết quả tool xuất ra.
2. **Unique findings:** đã loại bản ghi trùng kỹ thuật.
3. **Root causes:** nguyên nhân gốc đã được nhóm.
4. **Defects:** lỗi có thể tái hiện hoặc vi phạm contract.
5. **Vulnerabilities:** rủi ro bảo mật đã được xác minh theo tiêu chí đánh giá.

Các đơn vị này khác nhau. Một method trả null trái hợp đồng có thể làm 12 caller phát warning. Một root cause có thể gây 12 finding. Nếu benchmark có **một lỗi gốc**, recall nên chấm theo root cause hoặc theo fixture đã định nghĩa, không đếm 12 findings thành 12 TP.

### Quy tắc matching phải được viết trước

- Một finding được coi là match lỗi ground truth khi nào?
- Có cần cùng rule/category không, hay chỉ cần cùng root cause?
- Một finding có thể match nhiều lỗi không?
- Một lỗi có thể được phát hiện bởi nhiều rule?
- Khi hai finding gộp chung một root cause, chấm TP một lần hay theo từng benchmark instance?
- Có tính finding ở file generated là phát hiện lỗi của source tương ứng không?

Không đổi quy tắc matching sau khi nhìn kết quả từng tool để tạo lợi thế cho một công cụ.

## 17. Xây dựng benchmark: mẫu lỗi phải đại diện cho dự án

Một benchmark hữu ích nên bao gồm:

- **Ngôn ngữ và version:** Java version, source/target hoặc `--release`.
- **Build context:** Maven/Gradle, module, classpath và annotation processors.
- **Framework:** Spring, Jakarta, JDBC, serialization, reflection nếu dự án dùng.
- **Code patterns:** nullness, taint, resource, concurrency, type safety và API misuse.
- **Độ phức tạp:** local, liên thủ tục, nhiều module, heap/alias và dynamic dispatch.
- **Trạng thái:** code thật đã vá, fixture tổng hợp, ca âm, ca chưa chắc chắn.
- **Ground truth evidence:** test, patch, contract, review hoặc tài liệu xác minh.

Benchmark chỉ có những ví dụ một method ngắn có thể đo khả năng bắt lỗi local, nhưng không đại diện cho analyzer cần hiểu framework, call graph hay dependency.

### Stratified benchmark

Có thể chia benchmark theo category và độ phức tạp:

| Nhóm | Ví dụ | Mục đích |
| --- | --- | --- |
| Local deterministic | Null literal rồi dereference | Kiểm tra rule cơ bản |
| Branch-sensitive | Guard và path condition | Kiểm tra CFG/path sensitivity |
| Interprocedural | Source qua nhiều method tới sink | Kiểm tra call summaries |
| Heap/alias | Shared object bị sửa rồi đọc | Kiểm tra heap effects |
| Framework | HTTP/JDBC/DI entry points | Kiểm tra models |
| Bytecode/API | Lỗi chỉ thấy sau compilation hoặc qua library | Kiểm tra bytecode analysis |
| Negative fixtures | Guard đúng, query parameterized | Đo false positives |

Đừng chỉ báo một tỷ lệ tổng; cung cấp breakdown theo các nhóm quan trọng.

## 18. Lỗi đã biết trong production: hữu ích nhưng không hoàn hảo

Dùng bug history làm ground truth có lợi thế vì lỗi xuất phát từ code thực tế. Tuy nhiên:

- Issue có thể mô tả triệu chứng nhưng chưa xác định root cause.
- Patch có thể sửa nhiều thứ, khó biết rule nào phát hiện chính xác lỗi.
- Một lỗi không còn trong branch hiện tại.
- Finding có thể xuất hiện trước hoặc sau khi bug được sửa.
- Code đã vá có thể thay đổi cấu trúc nên detector không còn nhìn thấy pattern ban đầu.
- Chỉ lưu bug đã được báo cáo làm thiên lệch benchmark về lỗi dễ phát hiện.

Khi dùng lịch sử production, giữ:

```text
Repository + commit buggy:
Commit fixed:
Root-cause description:
Reproduction test / evidence:
Affected module and method:
Expected analyzer finding:
Ground-truth reviewer:
Tool evaluation commit/config:
```

Chạy analyzer trên **commit buggy** để đo khả năng phát hiện, và dùng **commit fixed** làm một ca đối chứng nếu phù hợp. Đừng chỉ quét phiên bản đã vá rồi đếm finding còn lại.

## 19. Ca dương và ca âm cho một rule Java

Ví dụ rule null dereference:

```java
static int unsafe(String value) {
    return value.length();
}
```

Ca dương (theo contract cho phép null):

```java
String input = null;
int size = unsafe(input);
```

Ca âm:

```java
static int safe(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Một test suite cần xác nhận:

- Rule phát hiện đúng sink ở ca dương.
- Rule không báo ở đường an toàn có guard hợp lệ.
- Rule không báo sai nhánh không tới sink.
- Rule xử lý đúng method calls và nullable contracts trong scope.

Lưu ý: ví dụ ca dương chứng minh **một input cụ thể gây lỗi**; fixture static-analysis cần còn cấu trúc phù hợp để kiểm tra detector. Một file Java chỉ chứa `value = null` nhưng không có đường tới dereference không đủ để kiểm tra rule NPE.

## 20. Mutation testing giúp kiểm tra độ nhạy của benchmark

Mutation testing tạo các thay đổi nhỏ có chủ đích:

| Mutation | Kỳ vọng đối với rule |
| --- | --- |
| Xóa null guard | Có thể xuất hiện finding nullness |
| Thêm guard chi phối sink | Finding tương ứng được loại |
| Đổi PreparedStatement thành nối SQL | Taint rule có thể phát hiện |
| Thay try-with-resources bằng open không close | Resource rule có thể phát hiện |
| Bỏ kiểm tra quyền trước thao tác nhạy cảm | Rule authorization nếu có model cần phát hiện |
| Đổi return non-null thành nullable | Caller summary và findings cần thay đổi |

Một mutant bị “sống sót” có thể do rule không bao phủ thuộc tính đó, fixture không tới đường lỗi hoặc mutation tương đương về ngữ nghĩa. Ghi lý do thay vì tính mọi mutant sống là một FN.

Mutation testing đánh giá **khả năng phát hiện thay đổi có chủ đích trong fixture**, không tự cung cấp ground truth cho toàn bộ hệ thống.

## 21. Tỷ lệ phát hiện theo severity và category

Một tỷ lệ tổng có thể che một nhóm rủi ro có recall thấp. Ví dụ:

| Category | Known positives | TP | FN | Recall |
| --- | ---: | ---: | ---: | ---: |
| Nullness | 30 | 27 | 3 | 90% |
| SQL injection | 20 | 10 | 10 | 50% |
| Resource leak | 15 | 12 | 3 | 80% |
| Concurrency | 10 | 4 | 6 | 40% |

Tổng recall là `53 / 75 = 70,67%`, nếu mỗi benchmark instance được cân bằng trọng số như nhau. Nhưng nếu SQL injection và concurrency là nhóm rủi ro ưu tiên, **70,67% tổng** không đủ để chấp nhận tool.

Có thể báo:

- Recall theo category.
- Recall theo severity hoặc exploitability class đã định nghĩa.
- Recall local so với interprocedural.
- Recall source so với bytecode.
- Recall theo framework/module.

Không tự gộp các nhóm có số lượng/độ quan trọng khác nhau thành một phần trăm duy nhất mà không công bố trọng số.

## 22. Precision và tỷ lệ cảnh báo hữu ích

Một công cụ có recall cao nhưng phát rất nhiều false positives có thể khiến team bỏ qua cảnh báo. Precision:

\[
\mathrm{Precision} = \frac{TP}{TP+FP}
\]

Ví dụ:

```text
Tool A: 40 TP, 10 FP -> precision 80%
Tool B: 45 TP, 45 FP -> precision 50%
```

Tool B phát hiện thêm 5 lỗi trong benchmark nhưng tạo nhiều cảnh báo sai hơn. Tool A có thể tiết kiệm chi phí triage; Tool B có thể hữu ích nếu 5 lỗi thêm là rủi ro nghiêm trọng và có thể giảm FP bằng model tốt hơn.

**Không có một precision tối thiểu chung cho mọi dự án.** Chọn ngưỡng theo severity, khả năng triage, mức độ tự động hóa remediation và chi phí bỏ sót.

### Review effort cũng là một metric

Có thể đo:

- Thời gian trung vị để xác minh một finding.
- Tỷ lệ finding bị đóng là false positive sau review.
- Tỷ lệ finding chuyển thành bug/patch.
- Số root causes được xử lý trên mỗi giờ triage.
- Số finding bị reopen sau khi đóng.

Những metric này giúp hiểu **chi phí vận hành** của tool, không thay thế recall/precision trên benchmark.

## 23. Một ví dụ tính độ bao phủ theo từng chiều

Giả sử một dự án có:

```text
Eligible source files:            800
Successfully analyzed:            720
Failed/partial:                    80

Required rules in policy:          40
Enabled in actual profile:         36
Applicable rule-scope pairs:      120
Completed rule-scope pairs:       108

Ground-truth bug instances:        50
Correctly detected:                35
```

Ta có:

| Metric | Tử số / mẫu số | Kết quả |
| --- | --- | ---: |
| File coverage | 720 / 800 | 90% |
| Rule configuration coverage | 36 / 40 | 90% |
| Rule execution coverage | 108 / 120 | 90% |
| Detection rate | 35 / 50 | 70% |

Ba tỷ lệ đầu cùng bằng 90% chỉ là trùng hợp trong ví dụ. Detection rate thấp hơn không có nghĩa công cụ “quét thiếu 20% file”; nó phản ánh khả năng phát hiện trên benchmark.

Nếu 80 file chưa xử lý chứa nhiều lỗi đã biết, detection rate trên benchmark production có thể khác. Vì vậy **file coverage và detection rate phải được phân tích cùng nhau**, không cộng/trừ để suy ra nhau.

## 24. Tại sao file coverage cao vẫn có thể bỏ sót lỗi?

Các tình huống:

1. File được parse nhưng một rule cụ thể không được bật.
2. File được phân tích local nhưng rule cần interprocedural call graph.
3. File được scan nhưng thiếu dependency hoặc annotation contracts.
4. Source được quét nhưng bytecode output được analyzer khác dùng lại từ commit cũ.
5. Rule chạy nhưng không có model cho framework source/sink.
6. Path sensitivity không đủ để phát hiện một lỗi phụ thuộc điều kiện nhánh.
7. Reflection/dynamic dispatch làm call graph thiếu target.
8. Rule không bao phủ loại lỗi hoặc API mà benchmark chứa.

“File analyzed” là một tuyên bố về **đơn vị đầu vào đã xử lý**, không phải bảo đảm mọi thuộc tính của chương trình đã được phân tích sâu.

## 25. Rule coverage cao vẫn có thể không phát hiện đúng

Các tình huống:

- Profile bật đúng rule ID nhưng cấu hình severity chỉ log và không fail gate.
- Rule được chạy nhưng detector có bug.
- Rule áp dụng được ở module A nhưng module B bị excluded.
- Source/sink model không đúng phiên bản thư viện.
- Rule chỉ nhận pattern cú pháp hẹp, bỏ qua biến thể tương đương.
- Analyzer chỉ chạy intraprocedural trong khi lỗi đi qua nhiều method.
- Rule có false positives quá nhiều khiến reviewer suppress cả nhóm.

Rule coverage là chỉ số **cấu hình/thực thi**, không phải bằng chứng về độ nhạy của detector. Muốn đo chất lượng rule, cần benchmark đã gắn nhãn.

## 26. Detection rate cao vẫn không chứng minh production an toàn

Một benchmark có thể không bao gồm:

- Các framework đặc thù của dự án.
- Dependency versions hiện tại.
- Các đường gọi qua reflection hoặc plugin.
- Logic nghiệp vụ chỉ có trong production.
- Dữ liệu/role/permission đặc thù.
- Các loại lỗi mới chưa có trong bộ mẫu.

Recall 95% trên một benchmark 20 case **không đồng nghĩa 95% mọi lỗ hổng trong production được phát hiện**. Nó là kết quả trên **20 case đã chọn**, với tiêu chí matching cụ thể. Cần xem số lượng, độ đại diện, khoảng tin cậy và cách chọn benchmark.

### Khoảng bất định khi mẫu nhỏ

Nếu tool phát hiện 9/10 bug, recall quan sát là 90%, nhưng mẫu chỉ có 10 case. Thêm hoặc bỏ một case làm tỷ lệ thay đổi 10 điểm phần trăm. Không nên báo 90% với độ chính xác giả tạo mà không nói sample size.

Với benchmark lớn hơn, có thể báo confidence interval theo phương pháp thống kê phù hợp; nhưng cần nhớ các case có thể **không độc lập** nếu cùng root cause, cùng module hoặc cùng template.

## 27. So sánh hai công cụ phải giữ điều kiện công bằng

Khi đánh giá Tool A và Tool B:

| Điều kiện | Cần thống nhất |
| --- | --- |
| Source commit | Cùng commit và generated sources tương ứng |
| JDK/compiler | Cùng JDK hoặc ghi rõ khác biệt có chủ đích |
| Dependency | Cùng resolved classpath/module path |
| Scope | Cùng module, source sets và exclusions |
| Rule profile | Cùng mục tiêu category; ghi khác biệt rules |
| Time/budget | Cùng ngân sách hoặc công bố rõ |
| Environment | CPU, memory, OS và cache state khi đo hiệu năng |
| Benchmark | Cùng ground truth và matching policy |
| Review | Người gắn nhãn không thiên vị một tool |

Không cần ép hai công cụ có rule sets giống nhau nếu chúng được thiết kế cho mục tiêu khác nhau. Nhưng phải công bố **sự khác biệt đó** và tránh gọi so sánh là đối đầu trực tiếp trên cùng một phạm vi khi thực chất không cùng bài toán.

### Warm cache và cold cache

Đo thời gian nên có ít nhất:

- **Cold run:** cache sạch hoặc cache không có dữ liệu phù hợp.
- **Warm run:** cache đã được làm nóng theo cách xác định.
- **Incremental run:** sau một diff đã mô tả.

Không so Tool A ở warm cache với Tool B ở cold cache rồi kết luận Tool A nhanh hơn. Với quality metrics, giữ cùng code/benchmark/config; với performance, ghi riêng trạng thái cache.

## 28. Chuẩn hóa finding trước khi tính precision/recall

Một tool có thể phát 3 findings cho một bug, tool khác phát 1 finding. Nếu đếm raw findings, precision/recall sẽ lệch do cách trình bày.

Nên xác định:

1. **Matching unit:** fixture, root cause, vulnerability instance hay finding?
2. **Matching key:** rule/category, method/sink, path, issue ID hay reviewer decision?
3. **Duplicate policy:** nhiều findings cùng root cause được tính một lần hay nhiều lần?
4. **Partial match:** finding đúng category nhưng vị trí lệch có được coi TP không?
5. **Severity mapping:** có so severity gốc hay ánh xạ về một taxonomy chung?
6. **Uncertain label:** case không đủ bằng chứng được loại khỏi mẫu số hay báo riêng?

### Đừng ép mọi unknown thành FP hoặc FN

Một finding chưa thể xác minh vì thiếu dependency không tự động là FP. Một benchmark case không tái hiện được trên môi trường hiện tại chưa chắc không còn lỗi. Có thể cần trạng thái:

```text
TP / FP / FN / TN / UNKNOWN / OUT_OF_SCOPE
```

Chỉ tính các trường hợp đủ bằng chứng vào công thức đã công bố; báo số UNKNOWN và OUT_OF_SCOPE riêng để không tạo cảm giác chắc chắn giả.

## 29. Tính detection rate theo severity và chi phí bỏ sót

Hai lỗi có thể cùng là FN nhưng tác động khác nhau:

- Một style issue không được phát hiện.
- Một SQL injection trên endpoint public không được phát hiện.

Recall tổng có thể che rủi ro. Một nhóm có thể đặt **ngưỡng mục tiêu theo category/severity**:

```text
Security-critical fixtures:
  required recall target: policy-defined
Correctness fixtures:
  required recall target: policy-defined
Style fixtures:
  quality target: policy-defined
```

Không đưa ra một ngưỡng số chung như 90% cho mọi tool và mọi loại lỗi. Ngưỡng cần dựa vào risk appetite, benchmark đủ lớn và khả năng xử lý false positives.

### Cost-sensitive evaluation

Có thể xem:

\[
\mathrm{ExpectedCost} =
C_{FN}\times FN + C_{FP}\times FP + C_{\mathrm{run}}\times T
\]

Trong đó:

- `C_{FN}`: chi phí kỳ vọng của bỏ sót.
- `C_{FP}`: chi phí triage cảnh báo sai.
- `C_{run}`: chi phí vận hành theo đơn vị thời gian.
- `T`: thời gian chạy hoặc một đơn vị chi phí được định nghĩa.

Đây là mô hình quyết định đơn giản; hệ thống thực tế có thể cần severity, exposure, probability và impact riêng. Mục tiêu là nhắc rằng **tool tốt nhất không chỉ là tool có recall cao nhất hoặc chạy nhanh nhất**, mà phải phù hợp rủi ro và nguồn lực của dự án.

## 30. Thu thập bằng chứng file coverage từ build

Trong Maven/Gradle, cần biết plugin/task thực tế đã chạy và module nào được đưa vào. Các lệnh kiểm tra tổng quan:

```bash
mvn -pl service-a -am verify
```

```bash
./gradlew :service-a:check
```

Trên Windows, có thể dùng `gradlew.bat`. Những lệnh trên **chỉ chạy goals/tasks đã được khai báo**. `verify` hoặc `check` không mặc định kích hoạt mọi analyzer Java.

Để tính file coverage, cần report/log thể hiện:

- Danh sách tệp đủ điều kiện theo scope.
- Tệp đã được chọn.
- Tệp parse/resolve/analysis thành công.
- Tệp thất bại hoặc partial và lý do.
- Exclusions có chủ đích.
- Commit và output artifact được quét.

Nếu tool không xuất danh sách file hoàn tất, có thể cần adapter/log bổ sung hoặc chọn một metric khác có bằng chứng sẵn. **Không suy ra file coverage từ số lượng finding**.

## 31. Thu thập bằng chứng rule coverage

Hồ sơ rule coverage nên chứa:

```text
Tool and plugin version:
Approved rule inventory:
Enabled rule IDs:
Disabled required rules + reasons:
Applicable rule-scope pairs:
Completed rule-scope pairs:
Failed/skipped rules:
Rule-specific model/configuration:
Analysis completion status:
```

Ví dụ, nếu policy yêu cầu rule `NULL_DEREFERENCE` trên 12 module, nhưng module `legacy-adapter` thiếu dependency khiến checker không resolve được kiểu, đừng tính rule này là hoàn tất trên toàn 12 module. Báo:

- Rule enabled: yes.
- Applicable modules: 12.
- Completed modules: 11.
- Failed/unresolved: 1.

**Tỷ lệ execution coverage** là `11 / 12` nếu các module được xác định đều applicable và mỗi module là một đơn vị trọng số như nhau. Nếu module có trọng số/rule applicability khác, phải dùng định nghĩa khác và nêu rõ.

## 32. Đánh giá detection rate bằng một bộ fixture Java

Một fixture nên có:

```text
case-id: NPE-001
category: nullness
source: src/testFixtures/java/cases/UnsafeName.java
ground-truth: TRUE_POSITIVE
evidence: test missing-key produces NullPointerException
expected-rule-family: null-dereference
expected-sink: String.trim
```

Một ca âm:

```text
case-id: NPE-002
category: nullness
source: src/testFixtures/java/cases/GuardedName.java
ground-truth: NEGATIVE
evidence: null guard dominates dereference on all normal paths
expected-rule-family: null-dereference
```

Đây là metadata minh họa, không phải format bắt buộc của tool. Khi chạy analyzer:

1. Ghi kết quả raw.
2. Ánh xạ finding tới case/rule/sink theo matching policy.
3. Review TP/FP/FN/TN.
4. Giữ trace và lý do label.
5. Chạy lại sau khi đổi analyzer/config để biết regression.

## 33. Vì sao một bộ benchmark chỉ có code cố ý lỗi là không đủ?

Nếu mọi fixture đều có lỗi, công cụ có thể phát warning rất rộng mà vẫn đạt recall 100%. Nó có thể tạo nhiều false positives trên code an toàn.

Một benchmark cần:

- Positive cases có root cause và expected finding.
- Negative cases gần giống nhưng có guard/contract đúng.
- Boundary cases.
- Contexts khác nhau cho cùng helper.
- Trường hợp thiếu classpath/model để xác định cách tool phản ứng.
- Các ca không áp dụng cho rule.

Một detector báo mọi `String.length()` là nguy hiểm có thể “bắt” tất cả ca dương NPE nhưng cũng báo mọi ca an toàn. Recall cao một mình không chứng minh chất lượng tốt.

## 34. Khi nào dùng file coverage, rule coverage hay detection rate để chọn công cụ?

| Mục tiêu quyết định | Metric quan trọng | Bằng chứng bổ sung |
| --- | --- | --- |
| Tool có quét hết module cần thiết không? | File/source/class coverage | Parse failures, exclusions, build scope |
| Profile có bật đúng policy không? | Rule configuration coverage | Required rule inventory, rule IDs |
| Rules có thực sự chạy không? | Rule execution coverage | Rule-scope pairs, skipped/failed logs |
| Tool có bắt được loại bug mục tiêu không? | Detection rate/recall | Ground-truth benchmark theo category |
| Tool có quá nhiều cảnh báo sai không? | Precision/FPR | Labeled negative fixtures, triage history |
| Tool có phù hợp vận hành không? | Runtime, memory, triage cost | Cold/warm/incremental runs |
| Tool có giữ kết quả qua upgrade không? | Regression stability | Fixed fixtures, versioned reports |

Không nên xếp hạng analyzer bằng một tổng điểm duy nhất nếu không công bố trọng số và cách xử lý metric thiếu dữ liệu. Một tool có file coverage thấp vì không hỗ trợ generated code có thể vẫn rất tốt cho một nhóm rule chuyên sâu; ngược lại, tool quét hết repository nhưng không có rule cho rủi ro mục tiêu thì không phù hợp mục tiêu ấy.

## 35. Các lỗi diễn giải metric thường gặp

1. **Lấy số file có warning chia số file được quét làm file coverage.** File an toàn vẫn có thể được phân tích hoàn tất mà không có warning.
2. **Lấy số rule bật chia số rule có trong sản phẩm làm rule coverage.** Có thể không phản ánh policy required và applicability.
3. **Lấy số findings chia số bug đã biết làm recall.** Một bug có thể có nhiều findings, và finding có thể sai.
4. **Gọi 0 findings là detection rate 100%.** Có thể scan không chạy hoặc không có ground truth.
5. **Dùng số dòng source làm mẫu số file coverage.** Đây là một metric khác.
6. **Tính generated code trong mẫu số nhưng không nói rõ.** Làm so sánh giữa công cụ thiếu công bằng.
7. **Bỏ tệp parse lỗi khỏi mẫu số sau khi thấy kết quả.** Có thể làm coverage tăng giả tạo.
8. **Coi rule không áp dụng là rule chạy thành công.** Hai trạng thái khác nhau.
9. **Coi enabled là executed.** Cấu hình bật không chứng minh plugin đã chạy.
10. **Coi completed without findings là proven safe.** Đây chỉ là kết quả của scope/rules/model cụ thể.
11. **Dùng benchmark không có negative fixtures.** Không đo được FP/precision một cách có ý nghĩa.
12. **Dùng production bug history làm ground truth hoàn hảo.** Issue/patch có thể thiếu nhãn root cause.
13. **Không cố định JDK và dependencies khi so tool.** Kết quả khác nhau có thể do input khác.
14. **Đếm mỗi warning là một lỗi.** Duplicates và triệu chứng cùng root cause làm lệch recall.
15. **Gộp mọi category thành một recall.** Có thể che nhóm bảo mật yếu.
16. **Báo tỷ lệ không kèm sample size.** 9/10 khác độ tin cậy với 900/1.000.
17. **Đổi matching policy giữa các tool.** Tạo so sánh thiên lệch.
18. **Bỏ UNKNOWN khỏi report mà không nói.** Làm người đọc tưởng mọi case đã được phân loại.
19. **So cold run của tool này với warm run của tool kia.** Kết luận performance thiếu công bằng.
20. **Tăng coverage bằng exclusions.** Số đẹp hơn nhưng phần code chưa được phân tích lớn hơn.

## 36. Quy trình đánh giá một công cụ Java

### Bước 1 — Chốt câu hỏi đánh giá

Bạn cần quét thêm source files, thêm rule security, tăng recall nullness, giảm false positives hay giảm thời gian CI? Một lần đánh giá nên có mục tiêu chính và tiêu chí đạt rõ.

### Bước 2 — Xác định scope và ground truth

Chốt repository/commit, modules, source sets, JDK, classpath, framework và tập lỗi đã xác minh. Định nghĩa tệp đủ điều kiện, rule áp dụng và matching policy.

### Bước 3 — Chạy và ghi trạng thái

Lưu file inventory, rule inventory, execution log, analyzer version/config và scan completion. Phân biệt failed, skipped, partial, excluded.

### Bước 4 — Triage findings

Xác minh true/false/unknown, gom duplicate theo root cause nhưng giữ raw findings. Ghi lý do từng nhãn.

### Bước 5 — Tính metric theo từng mẫu số

Báo file coverage, rule configuration/execution coverage, recall, precision, FPR và runtime riêng.

### Bước 6 — Phân tích theo category

Không để recall tổng che nullness, SQL, resource, concurrency hoặc API misuse.

### Bước 7 — Chạy đối chứng

So với tool hiện tại, full scan, positive/negative fixtures và các phiên bản tool khác nếu cần. Giữ cùng điều kiện.

### Bước 8 — Quyết định và ghi giới hạn

Nêu tool phù hợp nhóm rule nào, module nào, chi phí nào, điểm yếu nào và những vùng chưa đo được.

## 37. Bảng báo cáo tối thiểu nên có

Một báo cáo đánh giá có thể dùng cấu trúc:

```text
Project:
Commit:
JDK / build tool:
Analyzer / version:
Ruleset / configuration:

FILE COVERAGE
  Eligible files:
  Completed files:
  Partial / failed:
  Excluded by policy:
  Coverage:

RULE COVERAGE
  Required rules:
  Enabled required rules:
  Applicable rule-scope pairs:
  Completed rule-scope pairs:
  Failed / skipped:
  Config coverage:
  Execution coverage:

DETECTION
  Ground-truth positives:
  TP:
  FN:
  Recall:
  FP:
  Precision:
  Negative fixtures:
  UNKNOWN / out of scope:

OPERATIONS
  Cold runtime:
  Warm runtime:
  Incremental runtime:
  Peak memory:
  Median triage time:

LIMITATIONS / DECISION
  Known blind spots:
  Model/classpath gaps:
  Categories accepted:
  Follow-up actions:
```

Đây là template báo cáo do bài học đề xuất. Hãy bỏ trường không đo được và ghi `not measured` hoặc `unknown`; **không tự điền giá trị ước lượng như số đo thực**.

## 38. Bài tập thực hành

### Bài A — Tính file coverage đúng mẫu số

Một module có 500 tệp Java thuộc scope. Scanner:

- Phân tích hoàn tất 430 tệp.
- Parse lỗi 20 tệp.
- Partial 10 tệp.
- 40 tệp bị loại theo policy.

1. Xác định mẫu số eligible.
2. Tính file coverage nếu chỉ completed được tính tử số.
3. Báo riêng partial, failed và excluded.
4. Nếu ai đó tính `430 / 500`, kết quả đó diễn đạt điều gì và vì sao không phải coverage theo scope đã định nghĩa?

### Bài B — Rule configuration và execution coverage

Policy yêu cầu 50 rules. Profile bật 45. Trong 45 rule:

- 40 applicable.
- 36 rule-scope pairs completed.
- 2 failed.
- 2 chưa được đánh giá do timeout.

1. Tính configuration coverage.
2. Tính execution coverage trên applicable pairs.
3. Ghi trạng thái cho 4 cặp còn lại.
4. Vì sao không thể nói tool có “90% detection rate”?

### Bài C — Tính confusion matrix

Benchmark có 80 positive cases và 120 negative cases. Tool:

- Phát hiện đúng 60 positive.
- Bỏ sót 20 positive.
- Báo nhầm 30 negative.
- Không báo 90 negative.

Hãy tính recall, precision, FPR, accuracy và F1. Giải thích metric nào hữu ích hơn nếu mục tiêu là giảm bỏ sót SQL injection.

### Bài D — Đơn vị đếm bug

Một root cause làm 8 caller phát cảnh báo; một analyzer xuất 8 findings, analyzer khác xuất 2 findings. Ground truth ghi một lỗi gốc. Hãy thiết kế matching policy để so recall công bằng và vẫn giữ được vị trí/caller để remediation.

### Bài E — Benchmark dương/âm

Thiết kế ít nhất:

- 3 fixture nullness có lỗi.
- 3 fixture nullness an toàn.
- 2 fixture taint SQL có nguy cơ.
- 2 fixture parameterized query an toàn.

Mỗi fixture phải có ID, category, expected outcome, evidence, tool/version và scope. Nêu cách kiểm tra path trace và rule ID.

### Bài F — Đọc metric mâu thuẫn

Tool A có file coverage 99%, rule execution coverage 65%, recall 90% trên 10 bug. Tool B có file coverage 90%, rule execution coverage 95%, recall 80% trên cùng 10 bug. Bạn cần hỏi thêm gì trước khi chọn? Vì sao chưa thể nói A “tốt hơn toàn diện”?

### Bài G — Tính line-weighted coverage

Một tập scope có 10.000 LOC. Tệp được phân tích hoàn tất chứa 8.000 LOC, nhưng 2.000 LOC còn lại nằm trong hai tệp lớn có logic quan trọng. Tính line-weighted coverage, so với file coverage nếu 90/100 file hoàn tất và nêu hạn chế của cả hai metric.

### Bài H — Đánh giá quality gate

CI báo `0 findings`, nhưng log cho thấy module `payment` bị skip do thiếu classpath và scanner timeout. Hãy phân loại:

- File coverage.
- Rule execution coverage.
- Detection rate.
- Scan status.

Viết lại một báo cáo trung thực thay cho “build an toàn”.

### Bài I — Xây quyết định chọn tool

Một nhóm muốn thêm analyzer để phát hiện lỗi liên thủ tục trong Spring/JDBC. Hãy xác định:

1. Scope file/module/dependency.
2. Required rules và source/sink models.
3. Benchmark positives/negatives.
4. Metric coverage và detection.
5. Chi phí runtime/triage.
6. Điều kiện chấp nhận và blind spots phải ghi.

### Tiêu chí hoàn thành

| Năng lực | Hoàn thành khi |
| --- | --- |
| Định nghĩa mẫu số | Mỗi metric có tử số, mẫu số, scope, exclusions |
| Phân loại file | Tách discovered, eligible, completed, failed, excluded |
| Phân loại rule | Tách available, required, enabled, applicable, executed |
| Đo detection | Có ground truth, TP/FN và matching policy |
| Đo false positives | Có negative cases, FP/precision/FPR |
| So sánh công bằng | Cùng commit, JDK, classpath, scope và benchmark |
| Báo bất định | Có sample size, unknown và giới hạn |
| Quyết định | Dùng nhiều metric theo mục tiêu và risk profile |

## 39. Câu hỏi tự kiểm tra cuối bài

1. File coverage đo điều gì và vì sao không đo tỷ lệ bug đã phát hiện?
2. Những loại tệp Java nào cần quyết định đưa vào hoặc loại khỏi scope?
3. Discovered, eligible, selected, completed, partial và failed khác nhau thế nào?
4. Vì sao source file coverage không tương đương compiled class coverage?
5. Line-weighted coverage bổ sung điều gì và có giới hạn gì?
6. Available, required, enabled, applicable và executed rules khác nhau thế nào?
7. Tại sao rule enabled không chứng minh rule đã chạy trên module?
8. Rule execution coverage nên dùng rule–scope pairs khi nào?
9. Detection rate/recall có mẫu số là gì?
10. Ground truth có thể lấy từ đâu và vì sao report của chính analyzer không phải ground truth độc lập?
11. TP, FP, FN, TN được định nghĩa ra sao?
12. Precision khác recall thế nào?
13. Tại sao accuracy có thể gây hiểu lầm khi benchmark mất cân bằng?
14. Một bug gốc có 10 findings thì cần matching policy gì?
15. Vì sao benchmark cần cả positive và negative fixtures?
16. Mutation testing giúp đánh giá điều gì và không chứng minh điều gì?
17. Tại sao recall tổng có thể che nhóm SQL injection có recall thấp?
18. Vì sao sample size 10 không cho cùng độ tin cậy như sample size 1.000?
19. Khi so hai tool, điều kiện build và môi trường nào cần thống nhất?
20. Làm sao phân biệt scanner không có findings với scanner chưa hoàn thành?
21. Khi nào file coverage cao nhưng detection rate thấp?
22. Khi nào rule coverage cao nhưng tool vẫn bỏ sót lỗi?
23. Vì sao không nên loại parse failures khỏi mẫu số sau khi đã xem kết quả?
24. Những metric vận hành nào giúp đánh giá chi phí false positives?
25. Một báo cáo chọn tool cần nêu những blind spots nào?

**Ghi nhớ:** **Độ bao phủ tệp**, **độ bao phủ luật** và **tỷ lệ phát hiện lỗi** là ba trục đo khác nhau. File coverage nói về **phần đầu vào thuộc scope đã được xử lý hoàn tất**; rule coverage nói về **quy tắc bắt buộc đã được bật, áp dụng và thực thi đến đâu**; detection rate/recall nói về **tỷ lệ lỗi đã biết trong ground truth mà công cụ phát hiện đúng**. Mỗi tỷ lệ phải có tử số, mẫu số, scope, exclusions, version và trạng thái scan rõ ràng. Hãy thêm precision/false-positive metrics, positive/negative fixtures, benchmark theo category và chi phí triage để đánh giá toàn diện. **Không có finding không có nghĩa không có lỗi; một con số coverage cao cũng không thay thế bằng chứng rằng analyzer đã chạy đúng rule trên đúng mã và có khả năng phát hiện loại lỗi cần quan tâm.**
