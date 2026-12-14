# So sánh công cụ trên cùng nguồn, cấu hình và loại vấn đề

Trong chương **Đánh giá và chọn công cụ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một phép so sánh công cụ phân tích tĩnh chỉ có giá trị khi ta biết **các công cụ đã được thử trên cùng chương trình, cùng bối cảnh build, cùng loại vấn đề và cùng tiêu chí đánh giá**.

Nếu chạy SpotBugs trên bytecode đã biên dịch, chạy Checkstyle trên một phần source, rồi so tổng số cảnh báo với PMD được cấu hình ruleset khác, ta chưa có cơ sở kết luận công cụ nào tốt hơn. Sự khác biệt có thể đến từ **đầu vào, phạm vi quét, rule được bật, cách phân loại severity, version, classpath, generated code, hoặc định dạng report** chứ không phải chất lượng phát hiện.

Mục tiêu của bài học là xây một phép thử có thể lặp lại để đánh giá các công cụ Java theo **cùng nguồn, cấu hình tương đương về mục tiêu và loại vấn đề**. Ta sẽ xem cách chuẩn bị corpus có nhãn, đối chiếu true/false positives và negatives, đo độ chính xác và độ bao phủ, kiểm soát hiệu năng, xem xét tích hợp IDE/build/CI và đưa ra quyết định chọn công cụ dựa trên bằng chứng.

Các ví dụ về công cụ, cấu hình và số liệu trong bài là **minh họa**. Khả năng thực tế phụ thuộc phiên bản, edition, plugin, ruleset, Java/JDK support và input model của từng sản phẩm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao so sánh scanner trên **cùng source revision, dependency graph, build settings và scan scope**.
2. Chọn **cùng loại vấn đề** và xác định những rule tương đương về ý nghĩa giữa các công cụ.
3. Thiết kế một bộ mã Java thử nghiệm có cả **positive cases** và **negative cases**, kèm ground truth được review.
4. Phân biệt **true positive, false positive, false negative và true negative** trong một corpus có nhãn.
5. Tính và diễn giải **precision, recall, F1**, false-positive rate khi mẫu số phù hợp, cùng chi phí triage.
6. Chuẩn hóa findings theo rule, severity, location, trace và tool provenance trước khi so sánh.
7. Đo thời gian, bộ nhớ, cache behavior, khả năng incremental analysis và tính ổn định giữa các lần chạy.
8. Đánh giá mức tích hợp IDE, Gradle/Maven, CI, report formats, baseline, suppression và khả năng vận hành.
9. Nhận diện những phép so sánh không công bằng, chẳng hạn một tool không có rule tương ứng hoặc bị thiếu classpath.
10. Viết scorecard có trọng số và đưa ra lựa chọn phù hợp với yêu cầu của dự án, không chỉ dựa trên tổng số warnings.

## 2. Vì sao phải kiểm soát điều kiện so sánh?

Hãy tưởng tượng ba công cụ chạy trên cùng một repository:

- Tool A phân tích source của module `web`.
- Tool B phân tích bytecode của toàn bộ module `web` và `service`.
- Tool C chỉ chạy các rule style trên những file được sửa trong pull request.

Kết quả:

~~~text
Tool A: 18 findings
Tool B: 31 findings
Tool C: 6 findings
~~~

Không thể kết luận Tool B phát hiện tốt nhất vì có 31 findings. Tool B quét thêm module và dùng frontend khác; Tool C chỉ chạy trên diff và có mục tiêu style khác. **Số lượng findings không phải thước đo độc lập của chất lượng.**

### 2.1. Các yếu tố phải cố định hoặc ghi rõ

| Yếu tố | Vì sao ảnh hưởng kết quả? |
|---|---|
| Source revision/commit | Mã thay đổi có thể thêm hoặc loại đường lỗi |
| Dependency versions và lockfile | API, bytecode, annotations và method behavior thay đổi |
| JDK/compiler version | Parser, type resolution và bytecode target khác |
| Compiler options | Generated classes, debug info, source/target level |
| Source sets/modules | Main, test, generated và module scope khác nhau |
| Classpath/module path | Call graph và type resolution phụ thuộc dependencies |
| Analyzer version | Parser, engine, rules và bug fixes có thể đổi |
| Rule set/configuration | Rule bật/tắt, thresholds, models, exclusions |
| Input kind | Source AST, compiler symbols, bytecode, JAR hoặc hybrid |
| Suppressions/exclusions | Có thể che findings hoặc bỏ qua code |
| Baseline | Ảnh hưởng phân loại existing/new và gate |
| Execution budget | Timeout/memory limits có thể khiến scan partial |
| Environment | OS, locale, paths, environment variables có thể tác động |
| Cache state | Warm/cold run có thể làm thay đổi thời gian; stale cache có thể ảnh hưởng kết quả |

Một phép thử công bằng không nhất thiết yêu cầu **cùng một command line** vì các công cụ có CLI và mô hình khác nhau. Điều cần cố định là **cùng mục tiêu kiểm tra và điều kiện đầu vào tương đương**, sau đó ghi rõ khác biệt không thể loại bỏ.

## 3. “Cùng nguồn” nghĩa là gì?

Cùng nguồn không chỉ là cùng tên repository hoặc branch. Cần định danh chính xác:

- Commit hash hoặc source snapshot bất biến;
- Submodules và generated sources;
- Dependency lockfile/resolution;
- JDK và compiler options;
- Main/test/generated source sets;
- Các module được đưa vào scope;
- File exclusions và generated-code policy;
- Artifact digest nếu một tool đọc bytecode/JAR.

Ví dụ manifest đầu vào:

~~~yaml
evaluation_input:
  repository: "java-commerce-service"
  commit: "<immutable-commit-id>"
  jdk: "<pinned-jdk-version>"
  compiler:
    source_level: "<configured-level>"
    target_level: "<configured-level>"
    encoding: "UTF-8"
  dependency_lock_digest: "<digest>"
  modules:
    - web
    - service
    - persistence
  source_sets:
    - main
  generated_sources: "included-after-generation"
  excluded_paths: []
~~~

Đây là **manifest minh họa**, không phải schema chung của các công cụ. Các giá trị phải lấy từ build thật, không điền giả để làm report có vẻ đầy đủ.

### 3.1. Không thay đổi source giữa các lần chạy

Nếu tool A chạy trước khi sửa một method, còn tool B chạy sau khi sửa, findings không thể so trực tiếp. Cách an toàn:

1. Chốt commit/snapshot.
2. Tạo workspace sạch hoặc checkout bất biến.
3. Resolve dependencies theo lockfile.
4. Sinh source và compile đúng quy trình.
5. Cấp đúng source/bytecode tương ứng cho từng analyzer.
6. Lưu digest của đầu vào và reports.

Không nhất thiết mọi tool phải đọc cùng **dạng vật lý**: source checker đọc `.java`, bytecode checker đọc `.class` được tạo từ chính snapshot đó. Điều cần chứng minh là hai đầu vào có **cùng nguồn gốc và phạm vi logic**.

### 3.2. Cẩn thận với generated code

Nếu một công cụ quét source đã sinh còn công cụ khác loại generated code, kết quả không cùng scope. Cần chọn một trong hai cách:

- Yêu cầu mọi công cụ có khả năng quét cùng tập generated sources;
- Hoặc công bố rõ generated code bị loại khỏi phép so sánh và lý do.

Nếu generated bytecode có thể ảnh hưởng production behavior, việc loại source sinh khỏi style analysis không nhất thiết có nghĩa được phép bỏ qua nó trong bug/security analysis.

## 4. “Cùng cấu hình” không có nghĩa dùng cùng tên rule

Mỗi công cụ có rule IDs, taxonomy và tham số riêng. Một rule của PMD có thể kiểm tra code smell, trong khi SpotBugs có bug pattern trên bytecode; Checkstyle thường tập trung style/structure; Error Prone chạy cùng compiler và kiểm tra những pattern Java-specific.

Vì vậy, so sánh đúng là **cấu hình tương đương về mục tiêu và phạm vi**, không phải copy một file config cho mọi tool.

### 4.1. Ví dụ nhóm vấn đề null dereference

Mục tiêu chung:

> Phát hiện phép dereference có thể nhận giá trị null trên một đường thực thi khả thi.

Một tool có thể dùng rule nullness chuyên biệt, tool khác suy ra từ bytecode data flow, tool khác cần annotations hoặc method contracts. Trước khi so:

1. Xác định rule của mỗi tool có thực sự kiểm tra null dereference không.
2. Kiểm tra có bật rule hay rule group tương ứng không.
3. Xác minh tool hiểu annotation/contracts đang dùng.
4. Cấp classpath và generated sources đầy đủ.
5. Xem rule có chỉ kiểm tra local variables hay cả fields/returns/parameters.
6. Ghi rõ tool không hỗ trợ một dạng flow nào đó.

Không được đánh dấu tool là “false negative” chỉ vì nó không có rule tương ứng hoặc rule chưa được bật.

### 4.2. Bảng mapping rule theo ý nghĩa

| Property cần đánh giá | Tool A | Tool B | Tool C | Điều cần ghi |
|---|---|---|---|---|
| Null dereference | Rule ID/version | Pattern ID/version | Compiler checker | Nullness sources/contracts |
| Resource leak | Rule ID/version | Bug pattern | Không hỗ trợ | Ownership/close semantics |
| SQL injection | Taint rule | Security query | Không có rule tương đương | HTTP source, JDBC sink, sanitizers |
| Unchecked cast | Compiler warning | Bytecode pattern | Source rule | Runtime/type assumptions |
| Unused imports/style | Style rule | Source rule | Không thuộc scope | Không so như security detection |

Bảng mapping phải được review bởi người hiểu **ngữ nghĩa của từng rule**, không chỉ dựa vào tên gần giống.

## 5. “Cùng loại vấn đề” và độ bao phủ của rule

Một phép đánh giá nên chọn một hoặc vài **issue families** có ý nghĩa với dự án, ví dụ:

- Nullness và null dereference;
- Resource lifecycle/leaks;
- Injection và taint propagation;
- API misuse;
- Bounds/index errors;
- Concurrency misuse;
- Type safety/casts;
- Error handling;
- Maintainability/style (được đánh giá riêng với bug/security).

Không gộp tất cả thành một tổng “static analysis quality” mà không xem từng nhóm. Một tool có thể rất tốt về style nhưng không có khả năng phân tích SQL taint; một tool khác có security analysis sâu nhưng không kiểm tra import ordering.

### 5.1. Chia nhỏ issue family thành scenario

Ví dụ nhóm nullness:

| Scenario | Ví dụ | Câu hỏi đánh giá |
|---|---|---|
| Direct null dereference | Tham số null bị gọi method | Rule có nhận diện? |
| Guarded dereference | Null branch đã return | Có false positive? |
| Interprocedural return | Callee có thể trả null | Call graph/summary có đúng? |
| Field alias | Field có thể thay đổi qua alias | Heap model có đủ? |
| Branch correlation | Hai biến có quan hệ giữa nhánh | Có mất tương quan tại join? |
| Library boundary | API thiếu nullness contract | Tool xử lý unknown ra sao? |
| Exception path | Value/ownership thay đổi khi throw | CFG có xét exceptional edges? |

Đây là cách tránh một fixture đơn giản duy nhất đại diện sai cho toàn bộ issue family.

## 6. Xây dựng corpus có ground truth

**Corpus** là tập chương trình hoặc fixtures dùng trong đánh giá. Để tính precision/recall, cần biết fixture nào thực sự có vấn đề theo định nghĩa đã chọn.

Một corpus hữu ích có:

1. **Positive cases:** có lỗi/vi phạm được xác nhận.
2. **Negative cases:** code không vi phạm property dù có cấu trúc gần giống.
3. **Boundary cases:** phụ thuộc assumptions, configuration hoặc contract.
4. **Regression cases:** lỗi/false positive từng gặp trong dự án.
5. **Real-world cases:** findings từ repository thực đã được expert review.
6. **Generated/library cases:** tình huống liên quan dependency và generated code nếu thuộc scope.

### 6.1. Positive và negative phải có cặp đối chứng

Ví dụ:

~~~java
// Positive: null dereference is possible.
static int unsafeLength(String value) {
    return value.length();
}

// Negative: the null branch exits before dereference.
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

Nếu chỉ có positive cases, tool báo mọi nơi có `.length()` có thể đạt recall cao nhưng precision thấp. Negative cases gần giống positive cases giúp đo khả năng phân biệt đường lỗi thật với đường không khả thi.

### 6.2. Ground truth phải được review

Một test case nên có:

~~~yaml
case:
  id: "NULL-INTERPROC-003"
  issue_family: "nullness"
  expected: "TRUE_POSITIVE"
  source_revision: "<fixture-version>"
  entry_point: "ExampleController.handle"
  expected_location: "ExampleService.lookup"
  rationale: "The callee can return null on a feasible branch"
  reviewer: "<review-role-or-id>"
~~~

Đây là cấu trúc học thuật minh họa. Không ghi `TRUE_POSITIVE` chỉ vì một scanner báo finding. Ground truth cần căn cứ vào semantics Java, call path, API contract, assumptions và review.

### 6.3. Tránh leakage giữa tuning và evaluation

Nếu dùng cùng fixtures để chỉnh rule thresholds rồi báo kết quả trên chính fixtures ấy, metrics dễ bị lạc quan. Nên tách:

- **Calibration/tuning set:** dùng cấu hình và điều chỉnh rules;
- **Evaluation set:** dùng để so sánh cuối cùng;
- **Holdout/regression set:** giữ lại để kiểm tra sau nâng version.

Với corpus nhỏ, ghi rõ giới hạn và tránh tuyên bố độ chính xác tổng quát cho mọi dự án.

## 7. Quy trình thực nghiệm có thể lặp lại

~~~mermaid
flowchart TD
    A["Chọn issue family và câu hỏi đánh giá"] --> B["Chốt source snapshot và dependencies"]
    B --> C["Chuẩn bị corpus + ground truth"]
    C --> D["Chọn tool versions và rule mapping"]
    D --> E["Chuẩn hóa môi trường/build inputs"]
    E --> F["Chạy từng tool trên cùng scope"]
    F --> G["Thu raw reports và execution status"]
    G --> H["Normalize findings, locations, severity"]
    H --> I["Match findings với ground truth"]
    I --> J["Tính metrics và chi phí vận hành"]
    J --> K["Review false positives/negatives"]
    K --> L["Scorecard + quyết định có điều kiện"]
~~~

### 7.1. Chạy công cụ riêng để tránh nhiễu

Mỗi tool nên chạy trong cùng điều kiện máy hoặc runner tương đương. Nếu chạy đồng thời trên cùng runner, CPU/memory contention có thể làm sai số liệu thời gian và timeout.

Ghi lại:

- Tool/plugin version;
- JDK/compiler version;
- Command/task và exit status;
- Wall-clock time và CPU time nếu có;
- Peak memory nếu đo được;
- Cache warm/cold state;
- Scan scope và excluded files;
- Report output path/digest;
- Scanner complete/partial/failed.

Nếu tool yêu cầu build/compile trước, hãy tạo bytecode từ cùng source snapshot và ghi artifact digest. Không để tool A dùng incremental cache còn tool B chạy cold rồi kết luận về performance mà không nói rõ.

## 8. Chuẩn hóa findings trước khi so sánh

Các tool có thể dùng severity, locations và message khác nhau. Cần adapter chuyển sang một mô hình nội bộ nhưng vẫn giữ raw fields:

~~~json
{
  "tool": "ToolA",
  "toolVersion": "1.x",
  "ruleId": "JAVA_NULL_DEREF",
  "rawSeverity": "High",
  "normalizedSeverity": "HIGH",
  "message": "Possible null dereference",
  "primaryLocation": {
    "uri": "src/main/java/com/demo/Service.java",
    "startLine": 42,
    "startColumn": 16
  },
  "fingerprint": "tool-specific-value",
  "scanStatus": "COMPLETE"
}
~~~

Đây là JSON minh họa, không phải schema chung.

### 8.1. Giữ raw severity và mapping version

Một tool có thể dùng priority 1–5, tool khác dùng `error/warning/note`. Không nên tự coi `priority=2` tương đương `HIGH` nếu chưa định nghĩa mapping. Giữ cả:

- Raw severity/priority;
- Normalized severity;
- Policy mapping version;
- Lý do mapping.

Nếu mapping đổi, có thể làm quality gate thay đổi dù scanner không đổi.

### 8.2. Location và fingerprint cần được kiểm tra

- Source AST checker có thể báo token location;
- Bytecode checker có thể báo class/method/offset hoặc line table;
- Một finding có thể có nhiều related locations;
- Hai tools có thể báo cùng một vấn đề nhưng khác line;
- Fingerprints giữa các tools không nhất thiết tương thích.

Không deduplicate chỉ theo `file+line` hoặc message. Cần so rule semantics, code context và trace; giữ raw findings để audit.
## 9. Đo precision, recall và F1

Khi có ground truth được review, ta có thể phân loại mỗi **issue instance**:

- **True Positive (TP):** công cụ báo đúng một vấn đề có thật trong corpus.
- **False Positive (FP):** công cụ báo một vấn đề nhưng ground truth xác định không có vi phạm theo property/assumptions đã chọn.
- **False Negative (FN):** corpus có vấn đề đã xác nhận nhưng công cụ không báo.
- **True Negative (TN):** một case âm tính được công cụ không báo, trong phạm vi corpus và cách đếm đã định nghĩa.

Các công thức:

\[
Precision=\frac{TP}{TP+FP}
\]

\[
Recall=\frac{TP}{TP+FN}
\]

\[
F1=2\times\frac{Precision\times Recall}{Precision+Recall}
\]

Precision trả lời **trong số những cảnh báo đã phát ra, bao nhiêu là đúng**. Recall trả lời **trong số những vấn đề có thật trong corpus, công cụ tìm được bao nhiêu**. F1 là trung bình điều hòa của hai đại lượng, hữu ích khi cần nhìn cân bằng nhưng có thể che khác biệt quan trọng giữa hai metric.

### 9.1. Ví dụ tính toán

Giả sử một corpus nullness có **40 issue instances** được xác nhận và **30 negative cases** được review:

~~~text
Positive cases: 40
Negative cases: 30

Tool findings matched to real issues: 24  (TP)
Tool findings on negative cases:    6  (FP)
Real issues not reported:          16 (FN)
Negative cases with no finding:     24 (TN)
~~~

Khi đó:

\[
Precision=\frac{24}{24+6}=0.80=80\%
\]

\[
Recall=\frac{24}{24+16}=0.60=60\%
\]

\[
F1=2\times\frac{0.8\times0.6}{0.8+0.6}\approx0.686
\]

Diễn giải: trong corpus này, 80% findings được đối chiếu là đúng, nhưng tool chỉ tìm được 60% issue instances đã biết. Một tool có precision cao vẫn có thể bỏ sót nhiều lỗi; một tool có recall cao có thể tạo quá nhiều false positives khiến nhóm không triage nổi.

### 9.2. Cẩn thận khi dùng TN và false-positive rate

Trong một repository thực, không có tập hữu hạn dễ liệt kê toàn bộ “mọi vị trí không có lỗi”. Vì vậy **TN và false-positive rate** chỉ có ý nghĩa khi đơn vị âm tính và corpus được định nghĩa rõ. Không nên chia số false positives cho tổng số dòng code rồi gọi đó là FPR nếu mỗi dòng không phải một negative test case độc lập.

Với static analysis, thường thực tế hơn khi báo:

- Precision trên **findings đã được adjudicate**;
- Recall trên **known issue instances** trong corpus;
- FP per KLOC hoặc per module như một chỉ số vận hành, kèm định nghĩa;
- Số findings cần triage và thời gian triage;
- Những lớp issue không được tool hỗ trợ như một giới hạn riêng.

### 9.3. Đếm theo finding hay theo issue instance?

Một lỗi SQL injection có thể được hai rule báo tại hai location, hoặc một taint trace chứa nhiều bước. Nếu đếm mọi record là một TP, tool có thể được thưởng vì phát ra duplicate findings.

Cần quy định **unit of analysis**:

- **Issue-instance level:** một lỗi logic được ground truth xác nhận.
- **Finding-record level:** một record mà tool xuất.
- **File/rule level:** số cặp file-rule có finding.
- **Scenario level:** một fixture có/không có lỗi.

Đối chiếu nên map nhiều finding records về một issue instance khi có bằng chứng, nhưng giữ duplicate count như một metric noise riêng.

## 10. Đánh giá severity và khả năng phát hiện theo mức độ

Không phải mọi finding đều có tác động giống nhau. Một công cụ có thể tìm được nhiều style warnings nhưng bỏ lỡ lỗi bảo mật có hậu quả cao.

Một scorecard có thể báo theo severity:

| Mức normalized | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Critical | 4 | 0 | 1 | 100% | 80% |
| High | 8 | 2 | 4 | 80% | 66.7% |
| Medium | 10 | 5 | 6 | 66.7% | 62.5% |
| Low | 12 | 14 | 9 | 46.2% | 57.1% |

Số liệu là ví dụ. Severity phải được mapping theo **policy có version**, không tùy tiện lấy raw priority của tool A so với raw rank của tool B.

### 10.1. Không chỉ dùng một weighted score

Có thể tính weighted recall để nhấn mạnh vấn đề nghiêm trọng, nhưng trọng số là quyết định của tổ chức:

\[
WeightedRecall=
\frac{\sum_i w_i TP_i}
{\sum_i w_i(TP_i+FN_i)}
\]

Nếu `w_{critical}` lớn hơn `w_{low}`, bỏ sót một critical issue tác động nhiều hơn bỏ sót một low issue. Tuy nhiên, weighted score **không được phép che một mức bắt buộc**: policy có thể yêu cầu zero missed critical cases trong corpus cho một số rule families.

Nên báo **metrics theo từng issue family/severity** cùng aggregate, tránh một điểm số duy nhất che điểm yếu.

## 11. Triage cost: cảnh báo đúng nhưng khó dùng vẫn tốn kém

Precision không mô tả hết trải nghiệm developer. Một finding đúng nhưng thiếu vị trí, thiếu trace hoặc lặp nhiều lần vẫn có thể tốn hàng giờ để hiểu.

Đo thêm:

- **Actionable rate:** tỷ lệ findings dẫn đến hành động xác định (fix, model correction, documented FP).
- **Triage time:** thời gian trung vị/trung bình để phân loại một finding.
- **Duplicate rate:** findings lặp lại cùng issue instance.
- **Trace usefulness:** reviewer có xác định source, propagation và sink không?
- **Location accuracy:** vị trí report có trỏ đúng đoạn code?
- **Fix guidance:** đề xuất sửa có đúng và an toàn không?
- **Stability:** finding có biến mất/đổi ID bất thường sau refactor hoặc upgrade?
- **Developer acceptance:** nhóm có tiếp tục dùng tool sau giai đoạn thử nghiệm không?

Một tool có precision 85% nhưng mỗi finding mất 20 phút triage có thể đắt hơn tool precision 80% nhưng có trace tốt và triage 3 phút. Cần đo trên task thực tế, không suy ra chỉ từ report demo.

## 12. Đo hiệu năng một cách công bằng

Các số liệu thường dùng:

| Metric | Ý nghĩa | Điều kiện đo |
|---|---|---|
| Wall-clock time | Tổng thời gian từ bắt đầu đến kết thúc | Runner và workload tương đương |
| CPU time | Tổng thời gian CPU | Cần công cụ đo phù hợp |
| Peak memory | RAM tối đa | Cùng giới hạn và môi trường |
| Cold scan | Chạy khi chưa có cache liên quan | Xóa/đổi cache theo cách có kiểm soát |
| Warm scan | Chạy lại khi cache hợp lệ | Cùng commit/config |
| Incremental scan | Chạy sau một thay đổi nhỏ | Cùng change set và baseline |
| Startup/config time | Chi phí khởi tạo tool/plugin | Tách với analysis time nếu cần |
| Throughput | Modules/KLOC/bytecode units mỗi phút | Chỉ so nếu đơn vị tương đương |
| Timeout/partial rate | Tần suất không hoàn tất | Không được tính như scan sạch |
| Resource cost | Runner minutes, memory, storage | Tính cả upload/processing report |

### 12.1. Cold và warm run không được trộn

Một phép đo có thể gồm:

1. Chạy cold sau khi chuẩn bị input;
2. Chạy warm trên cùng input;
3. Chạy incremental sau một change set đã định;
4. Lặp đủ số lần để thấy dao động;
5. Báo median và percentile phù hợp thay vì chỉ một lần may mắn.

Nếu tool A dùng cache còn tool B bị ép cold mỗi lần, số liệu không đại diện cùng chế độ vận hành. Cũng không được chỉ báo warm time mà bỏ cold initialization nếu CI thường chạy cold.

### 12.2. Không hy sinh độ chính xác để lấy tốc độ

Nếu tool có chế độ fast/preview và thorough/full, đo chúng thành **hai profile khác nhau**. So sánh cần ghi:

- Có bật interprocedural analysis không?
- Có giảm context/path sensitivity không?
- Có cắt call graph hay loại dependencies không?
- Timeout/memory budget bao nhiêu?
- Kết quả partial có được xuất không?

Một chế độ nhanh có thể phù hợp IDE, trong khi CI release cần profile sâu hơn. Không gọi hai profile là tương đương nếu chúng phân tích khác phạm vi.

## 13. Đánh giá các họ công cụ Java theo đúng mục tiêu

Các ví dụ dưới đây giúp xác định **vai trò điển hình**, không phải xếp hạng tuyệt đối. Phiên bản, plugins và cấu hình quyết định tính năng thực tế.

| Công cụ/họ | Đầu vào/phương pháp điển hình | Nhóm vấn đề phù hợp để thử | Không nên giả định |
|---|---|---|---|
| **Checkstyle** | Java source và conventions | Formatting, naming, structural conventions | Thay thế taint/security analyzer |
| **PMD** | Source-oriented rules | Code patterns, design issues, một số bug/security rules tùy ruleset | Mọi rule có cùng độ sâu liên phương thức |
| **SpotBugs** | Compiled JVM bytecode | Bug patterns, nullness/resource/API misuse theo pattern support | Quét source chưa compile |
| **Error Prone** | Tích hợp javac, AST/types | Java-specific compile-time checks và API misuse | Mặc định có mọi report formats/security traces |
| **Sonar analyzers/platform** | Nhiều language analyzers và platform integration | Quality rules, issues, reporting/workflow tùy edition/config | Mọi rule/feature có ở mọi edition |
| **CodeQL** | Database/representation và query-based analysis | Security/data-flow queries, interprocedural patterns tùy query | Query pack mặc định bao phủ mọi custom source/sink |
| **Semgrep** | Pattern-based analysis trên source với engine/features theo edition | Pattern rules, framework/API patterns và một số taint use cases | Mọi query có độ nhạy/độ bao phủ như engine khác |

### 13.1. So sánh theo issue family, không so tên thương hiệu

Ví dụ khi đánh giá **SQL injection**:

- Checkstyle có thể không có rule tương đương với taint analysis; ghi **not in scope/not supported**.
- PMD có thể có một số security rules nhưng cần kiểm tra đúng rule và data-flow depth.
- SpotBugs có bug patterns nhất định trên bytecode; không suy ra nó bao phủ mọi HTTP source-to-JDBC sink.
- CodeQL hoặc một taint-capable analyzer có thể truy vết nhiều method nếu query/models phù hợp.
- Semgrep có thể dùng rules/patterns và các khả năng taint tùy engine/version/config.

Nếu một tool không có rule tương đương, không cộng nó vào recall denominator như thể nó đã chạy một rule mà nó không hỗ trợ. Nhưng ghi nhận **functional gap** trong quyết định chọn công cụ.

### 13.2. Một tool có thể thắng ở issue family này, thua ở issue family khác

Ví dụ:

~~~text
Style / conventions:
    Checkstyle may fit the need well.

Bytecode bug patterns:
    SpotBugs may provide useful coverage.

Compiler-time Java misuse:
    Error Prone may provide fast feedback.

Cross-layer security data flow:
    A taint-capable engine/query set may be more appropriate.
~~~

Đây là minh họa về **phân công vai trò**, không phải kết quả benchmark. Nhiều dự án dùng nhiều tools vì mục tiêu bổ sung nhau, thay vì chọn một công cụ “thắng tất cả”.
## 14. Đánh giá chất lượng findings theo từng issue family

Một scorecard có thể có cấu trúc:

~~~text
Issue family: nullness
Corpus: 40 positive, 30 negative
Tool: Tool A / version 1.x
TP: 24
FP: 6
FN: 16
Precision: 80%
Recall: 60%
F1: 68.6%
Median triage time: 4 minutes
Critical cases missed: 0
Scan status: COMPLETE
~~~

Đừng gộp metrics của nullness, taint và style trước khi nhìn từng nhóm. Một công cụ có thể có F1 cao ở naming/style nhưng không có khả năng phát hiện resource leaks.

### 14.1. Đánh giá theo case và theo finding

Một case có thể chứa nhiều lỗi; một lỗi có thể tạo nhiều findings. Trước khi đếm cần thống nhất:

- **Case-level:** công cụ có báo ít nhất một finding phù hợp trong fixture không?
- **Issue-level:** từng issue đã xác nhận có được nhận diện không?
- **Finding-level:** mỗi record của tool có được adjudicate đúng không?
- **Location-level:** finding có chỉ đúng source/sink hoặc dòng code?

Với taint analysis, một finding đúng sink nhưng trace thiếu source có thể vẫn phát hiện issue, nhưng **khả năng giải thích** thấp hơn. Có thể chấm detection và trace quality riêng thay vì biến tất cả thành một TP/FP nhị phân.

### 14.2. Ghi nhận unsupported và out-of-scope

Một tool không có rule hoặc không hỗ trợ kiểu input không nên bị chấm FN cho một property nằm ngoài khả năng đã công bố. Tuy nhiên, điều này vẫn là thông tin quan trọng khi chọn tool:

~~~text
Issue family: SQL injection
Tool: StyleChecker
Capability: no comparable taint rule in evaluated edition
Detection metric: NOT_EVALUATED
Selection note: requires complementary security analyzer
~~~

**NOT_EVALUATED khác 0% recall.** Một công cụ không được thiết kế cho việc đó không nên bị đánh giá sai bằng mẫu số không phù hợp.

## 15. Ví dụ Java để tạo corpus so sánh

Một corpus nên có positive và negative pairs. Các đoạn dưới đây minh họa fixtures độc lập, không phải chương trình ứng dụng hoàn chỉnh.

### 15.1. Nullness: positive và negative

~~~java
final class NullnessCases {
    static int positive(String value) {
        // Positive: caller may pass null.
        return value.length();
    }

    static int negative(String value) {
        // Negative: null branch exits before dereference.
        if (value == null) {
            return 0;
        }
        return value.length();
    }

    static int interprocedural(String value) {
        // Depends on whether normalize can return null.
        return normalize(value).length();
    }

    static String normalize(String value) {
        return value == null ? null : value.trim();
    }
}
~~~

Một ground-truth review cần ghi rõ:

- `positive` có caller nào truyền null hay parameter contract cho phép null?
- `negative` có reassignment/field mutation hay không? Ở đây là parameter local.
- `interprocedural` có thể null vì `normalize` trả null trên nhánh null.
- Tool có hiểu nullness contract hoặc phân tích body callee không?

Không chấm tool là false positive nếu nó chỉ cảnh báo `positive` và `interprocedural`, còn `negative` không báo; đó là hành vi mong muốn.

### 15.2. SQL injection: source-to-sink và prepared statement

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class SqlCases {
    void unsafe(Connection db, String userInput)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + userInput + "'";
        try (Statement st = db.createStatement()) {
            st.executeQuery(sql);
        }
    }

    void safeValueBinding(Connection db, String userInput)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, userInput);
            ps.executeQuery();
        }
    }
}
~~~

Để đánh giá taint analyzer, cần định nghĩa `userInput` có phải untrusted source trong harness không và `Statement.executeQuery(String)` có phải sink model. `PreparedStatement.setString` cho SQL value là biện pháp binding phù hợp, nhưng không nên khẳng định mọi dynamic SQL identifier đều an toàn nếu dùng placeholder ở vị trí không hỗ trợ.

Một corpus tốt còn có negative case **input không tin cậy nhưng được bind đúng** để kiểm tra tool không báo quá mức.

### 15.3. Resource leak: positive và negative

~~~java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

final class ResourceCases {
    String leak(String path) throws IOException {
        BufferedReader reader =
            new BufferedReader(new FileReader(path));
        return reader.readLine();
    }

    String closed(String path) throws IOException {
        try (BufferedReader reader =
                 new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
~~~

Ground truth phụ thuộc resource ownership và exceptional paths. `closed` dùng try-with-resources; `leak` không đóng reader. Khi đánh giá tool, xác định nó có model `AutoCloseable`, wrapper constructors và exception handling không.

## 16. Ví dụ mapping rule và kết quả

Một bảng so sánh **minh họa** cho nullness:

| Case ID | Ground truth | Tool A | Tool B | Tool C |
|---|---|---|---|---|
| NULL-DIRECT-01 | True issue | Report | Report | Report |
| NULL-GUARD-02 | No issue | No report | Report | No report |
| NULL-CALLEE-03 | True issue | Report | No report | Report |
| NULL-FIELD-04 | Depends on concurrency model | Potential | No report | Potential |

Từ đó:

- Tool B có **FP** ở guarded case nếu ground truth xác nhận đường null bất khả thi.
- Tool B có **FN** ở interprocedural case nếu rule được cấu hình để hỗ trợ scenario này và scan complete.
- Field case cần ground truth và concurrency assumptions rõ trước khi chấm.

Không nên đánh dấu một finding là FP chỉ vì reviewer không tái tạo được crash trong test. Static analyzer thường cảnh báo **potential path**, không phải chỉ lỗi đã quan sát runtime.

## 17. Scorecard chọn công cụ có trọng số

Sau khi đo, nhóm có thể dùng scorecard để ra quyết định. Ví dụ:

| Tiêu chí | Trọng số minh họa | Cách chấm |
|---|---:|---|
| Detection quality theo issue family | 30% | Precision/recall và critical misses |
| False-positive/triage cost | 15% | FP density, median triage time |
| Coverage và model support | 15% | Source/bytecode, dependencies, frameworks |
| CI/build integration | 15% | Gradle/Maven, exit behavior, reports |
| Performance | 10% | Cold/warm/incremental, memory |
| Developer experience | 5% | IDE feedback, location, fixes, explainability |
| Maintainability/support | 5% | Release cadence, docs, compatibility |
| Cost/privacy/licensing | 5% | License, hosted data, retention, support cost |

Trọng số này chỉ là ví dụ. Một sản phẩm tài chính có thể đặt **security coverage và data handling** cao hơn; một thư viện public có thể ưu tiên compatibility, reproducibility và low-noise CI.

### 17.1. Không để tổng điểm che điều kiện bắt buộc

Một tool đạt 92/100 nhưng bỏ sót một nhóm critical vulnerability bắt buộc kiểm tra vẫn có thể không phù hợp. Nên có **hard gates** trước khi cộng điểm:

- Có hỗ trợ issue family bắt buộc không?
- Có chạy được với JDK/build system dự án không?
- Có scan hoàn chỉnh trong budget không?
- Có thể giữ report/provenance cần cho audit không?
- Có đáp ứng yêu cầu dữ liệu/license không?
- Có critical misses vượt ngưỡng cho phép không?

Chỉ những tool qua hard gates mới được xếp hạng theo scorecard.

### 17.2. Mẫu tính điểm

\[
Score=\sum_i w_i\frac{s_i}{5}
\]

với `w_i` là trọng số phần trăm và `s_i` là điểm từ 0 đến 5. Điểm cuối cùng nằm trong `0..100`. Bảng chấm phải ghi **ai đánh giá, dựa trên evidence nào và ngày nào**.

Không gán điểm cao cho một tính năng chỉ vì trang marketing nói có; phải có **thử nghiệm trên project và phiên bản cụ thể**.

## 18. Mẫu scorecard kết quả (số liệu giả định)

~~~text
Evaluation snapshot: commit abc... (example)
Issue family: nullness
Scope: web, service, persistence / main source set

Metric                 Tool A    Tool B    Tool C
-------------------------------------------------
Precision                80%       72%       90%
Recall                   60%       85%       50%
F1                     68.6%     78.0%     64.3%
Median triage            4 min     9 min     3 min
Cold scan               2.1 min   5.4 min   1.7 min
Warm scan               0.8 min   1.2 min   0.7 min
Critical misses             0         0         1
Scan completeness        100%      100%      100%
~~~

Ví dụ cho thấy:

- Tool A có precision tốt hơn Tool B nhưng recall thấp hơn.
- Tool B phát hiện nhiều issue hơn nhưng triage lâu hơn.
- Tool C nhanh và precision cao, nhưng có một critical miss — có thể bị loại bởi hard gate.
- Không thể chọn chỉ dựa trên F1 hoặc tốc độ.

### 18.1. Kiểm tra tính nhất quán của số liệu

Nếu một tool báo 0 findings nhưng corpus có positive cases, hãy xác minh:

1. Rule tương ứng đã bật chưa?
2. Scan status COMPLETE hay PARTIAL?
3. Đúng source set và dependency graph chưa?
4. Finding có bị suppression/baseline filter trước export?
5. Adapter có parse đúng schema và severity?
6. Tool có hỗ trợ scenario đó trong edition/version đang thử?

**Zero findings không tự là precision 100%.** Precision không xác định khi tool không đưa finding nào ra (mẫu số TP+FP bằng 0), trong khi recall có thể là 0 nếu corpus có issue thật và scan đã hoàn tất.

## 19. Đánh giá tích hợp IDE, build và CI

Một công cụ phù hợp về detection nhưng không tích hợp được vào workflow có thể khó duy trì. Cần thử các đường:

| Điểm tích hợp | Câu hỏi thực nghiệm |
|---|---|
| IDE | Có diagnostics tại dòng code, quick navigation, local suppression? |
| Pre-commit | Có chạy nhanh trên diff và tránh false sense of full scan? |
| Gradle/Maven | Có task đúng source set/classpath, report outputs và incremental support? |
| CI pull request | Có annotations/check summaries, exit behavior và retry semantics? |
| Main branch/nightly | Có full scan và report history? |
| Dashboard | Có filter, ownership, trend, triage states? |
| Baseline | Có matching ổn định và review updates? |
| SARIF/API | Có exporter/importer thật và version tương thích? |
| Offline/air-gapped | Có hoạt động trong môi trường không gửi source ra ngoài? |
| Monorepo | Có phân chia modules, parallelism và cross-module analysis? |

### 19.1. Không dùng diff-only scan thay thế full scan

Scan chỉ các file thay đổi có thể phản hồi nhanh, nhưng một sửa đổi ở method callee có thể ảnh hưởng callers ở module khác. CI cần biết incremental scope có bảo đảm cập nhật dependencies không. Nếu không, hãy dùng diff scan như **early feedback** và có full scan hoặc analysis rộng hơn ở mốc phù hợp.

### 19.2. Exit code và report semantics

Thử các tình huống:

- Scan complete, không có findings;
- Scan complete, có findings dưới threshold;
- Scan complete, có finding vượt threshold;
- Config invalid;
- Compilation failed;
- Timeout/partial;
- Report write/parse failed;
- Baseline file missing hoặc không hợp lệ.

Một tool không phù hợp CI nếu không thể phân biệt rõ **analysis failure** với **policy violation**, trừ khi có wrapper đáng tin xử lý điều đó.

## 20. Chi phí vận hành và tổng chi phí sở hữu

Chi phí không chỉ là license:

- Phí license/hosted analysis;
- Runner CPU/memory minutes;
- Thời gian thiết lập build/IDE/CI;
- Bảo trì rule configs và custom models;
- Triaging false positives;
- Nâng cấp plugin và xử lý breaking changes;
- Storage/report retention;
- Training cho developer/security reviewers;
- Quản trị token/credentials và dữ liệu source nếu dùng service ngoài;
- Công sức xử lý duplicate findings và baseline drift.

Một tool miễn phí có thể có tổng chi phí cao nếu cần nhiều custom glue và false positives. Một nền tảng trả phí có thể giảm chi phí vận hành, nhưng cần kiểm tra license, edition, data residency và các giới hạn tích hợp.

### 20.1. Đo effort triage thay vì đo cảm giác

Một thử nghiệm nhỏ:

1. Chọn 30 findings đã được normalize.
2. Ẩn tên tool khỏi reviewer nếu muốn giảm bias.
3. Giao cho cùng nhóm reviewer hoặc nhóm có năng lực tương đương.
4. Đo thời gian từ lúc mở finding đến lúc có disposition.
5. Ghi false positive, confirmed issue, needs-more-context và duplicate.
6. Hỏi reviewer có đủ location/trace/fix guidance không.

Ẩn tool identity không phải lúc nào cũng khả thi vì message/format đặc trưng; nếu không làm được, ghi rõ khả năng bias trong kết luận.

## 21. Kết luận lựa chọn theo yêu cầu, không theo bảng xếp hạng

Một quyết định có thể có dạng:

~~~text
Requirement:
    Detect cross-module HTTP-to-JDBC SQL injection.

Evidence:
    Tool A: no equivalent taint rule in evaluated configuration.
    Tool B: detects seeded direct flows, misses configured framework source.
    Tool C: detects framework source-to-sink flows, 2 reviewed false positives.

Decision:
    Tool C selected for security gate.
    Tool A retained for style checks.
    Tool B retained as complementary bytecode bug-pattern analysis.

Conditions:
    Add framework source model.
    Keep regression fixtures for missed flow and false positives.
    Review rule-pack changes on upgrades.
    Measure CI completeness and triage cost.
~~~

Đây là **mẫu kết luận minh họa**, không phải đánh giá thực tế một sản phẩm. Lựa chọn tốt thường là **bộ công cụ có vai trò bổ sung**, với rule ownership rõ ràng và không chồng lặp vô ích.

## 22. Thiết kế pilot trước khi chọn chính thức
Không nên bật một tool cho toàn bộ tổ chức chỉ dựa trên một demo. Một pilot có thể đi qua các bước:

1. **Chọn phạm vi đại diện:** một module có business logic, một module persistence và một nhóm tests.
2. **Chọn issue families:** nullness, resource lifecycle và SQL taint nếu đây là các rủi ro quan trọng.
3. **Tạo corpus có ground truth:** positive/negative, interprocedural, framework boundaries.
4. **Chốt versions:** JDK, dependencies, analyzer, plugins và rulesets.
5. **Cấu hình tương đương:** map các rules theo property; ghi rõ unsupported cases.
6. **Chạy riêng từng tool:** giữ raw reports và execution status.
7. **Adjudicate findings:** reviewer xác nhận TP/FP/unknown và duplicate.
8. **Đo hiệu năng/triage:** cold/warm/incremental, memory và thời gian xử lý.
9. **Thử trong workflow:** IDE, local build, pull request, nightly scan.
10. **Review với team:** xem noise, critical misses, integration effort và chi phí.
11. **Đưa ra lựa chọn có điều kiện:** tool, rule ownership, limitations, rollout plan.
12. **Đặt lịch đánh giá lại:** khi nâng tool/JDK/framework hoặc threat model.

### 22.1. Cỡ pilot và tính đại diện

Một corpus 10 fixtures có thể giúp phát hiện lỗi cấu hình nhưng không đủ để khẳng định recall toàn repository. Nên phối hợp:

- **Micro fixtures:** nhỏ, deterministic, dễ biết ground truth.
- **Representative modules:** phản ánh framework, dependencies và coding patterns thật.
- **Historical findings:** issues đã được sửa hoặc xác minh trước đó.
- **Adversarial/boundary cases:** guard, alias, exceptions, reflection, sanitizers và branch correlations.
- **Real PR sample:** xem hiệu quả trong workflow hằng ngày.

Ghi rõ cỡ mẫu, nguồn fixtures và cách chọn. Nếu corpus chủ yếu chứa pattern mà Tool A được thiết kế để bắt, kết quả sẽ thiên lệch.

## 23. Reproducibility và báo cáo kết quả đánh giá

Mỗi evaluation run cần manifest:

~~~yaml
tool_evaluation:
  evaluation_id: "JAVA-SA-PILOT-01"
  source:
    commit: "<immutable-commit>"
    dependency_lock_digest: "<digest>"
    jdk: "<pinned-jdk>"
    modules:
      - web
      - service
      - persistence
  issue_family: "nullness"
  corpus:
    version: "corpus-v1"
    positive_cases: 40
    negative_cases: 30
    reviewer_process: "two-person-adjudication"
  tool:
    name: "ExampleAnalyzer"
    version: "<actual-version>"
    ruleset_digest: "<actual-digest>"
    input_kind: "source-and-bytecode"
  execution:
    status: "COMPLETE"
    cache_mode: "COLD"
    timeout_seconds: 900
  metrics:
    tp: 24
    fp: 6
    fn: 16
    precision: 0.80
    recall: 0.60
    f1: 0.686
~~~

Đây là **schema minh họa**. Không dùng placeholder như thể đã chạy benchmark. Một report thật cần links tới raw findings, reviewer decisions, rule mapping và môi trường chạy.

### 23.1. Ghi lại những gì không thể so sánh

Có thể một tool chỉ đọc bytecode, một tool đọc source; một tool hỗ trợ taint liên module, tool khác không. Không cần che khác biệt đó, nhưng phải ghi:

- Phần scope tương đương;
- Phần scope riêng của từng tool;
- Rules không có counterpart;
- Assumptions và library models;
- Các lần chạy partial/timeout;
- Mọi bước chuyển đổi report hoặc severity.

Kết luận trung thực có thể là **“Tool A tốt hơn cho property X trong corpus Y”**, không phải “Tool A chính xác hơn mọi công cụ trong mọi Java project”.

## 24. Nâng version và duy trì phép đánh giá

Một analyzer upgrade có thể thay đổi parser, rule semantics, default configuration, fingerprints và report schema. Vì vậy, đánh giá không kết thúc ở lần chọn đầu tiên.

Trước khi upgrade:

1. Giữ golden corpus và expected labels.
2. Chạy bản hiện tại và bản mới trên **cùng source/dependencies/config scope**.
3. So sánh findings thêm/mất/đổi severity/location.
4. Review false positives mới và regressions trên positive fixtures.
5. Kiểm tra performance và memory.
6. Kiểm tra report schema/importer compatibility.
7. Đánh giá baseline migration và suppression validity.
8. Chỉ cập nhật version/ruleset sau review.

### 24.1. Không tự động chấp nhận mọi thay đổi findings

Nếu version mới giảm findings 30%, có thể là:

- Precision tốt hơn;
- Một rule bị tắt hoặc đổi default;
- Một regression gây false negatives;
- Scope hoặc classpath khác;
- Fingerprint/matching đổi;
- Một số findings được sửa thật trong source snapshot.

Cần so **raw findings và execution manifests**, không chỉ dashboard count.

## 25. Tối ưu phối hợp nhiều công cụ
Một lựa chọn thực tế là phân công **vai trò bổ sung** cho từng công cụ trong một toolchain:

| Vai trò | Họ công cụ minh họa | Kết quả chính |
|---|---|---|
| Quy ước source | Checkstyle | Findings về formatting/naming |
| Pattern source | PMD | Findings về code patterns và design |
| Kiểm tra trong compiler | javac / Error Prone | Compiler diagnostics |
| Bug patterns trên bytecode | SpotBugs | Findings theo class/method |
| Data flow bảo mật | Taint-capable analyzer | Source-to-sink traces |
| Tổng hợp | CI/report platform | Findings đã chuẩn hóa và gate |

### 25.1. Phân công rule ownership và kiểm soát trùng lặp

Khi nhiều công cụ có các rule gần nhau, nhóm nên:

- Chọn một công cụ **primary** cho từng issue family nếu nó đáp ứng yêu cầu;
- Giữ công cụ khác khi có khả năng phát hiện bổ sung đã được chứng minh;
- So sánh theo issue instance và semantics, không chỉ file/line;
- Lưu raw findings cùng tool/rule provenance;
- Tránh tạo nhiều tickets cho một bug đã xác nhận là duplicate;
- Giữ riêng những findings cùng vị trí nhưng kiểm tra các properties khác nhau.

Một ma trận ownership cần nêu rõ người tune rules, người review false positives và người duy trì models sau khi nâng version.

### 25.2. Đánh giá ensemble theo issue instances

Hai công cụ cùng báo một issue chỉ tạo **một issue instance được phát hiện**, dù có thể có hai finding records. Recall của ensemble phải tính trên hợp các issue instances đã nhận diện so với ground truth. Precision cần adjudicate và deduplicate có kiểm soát; không cộng trực tiếp precision/recall riêng của các công cụ.
## 26. Những sai lầm thường gặp khi benchmark

1. Chạy tools trên **commit khác nhau**.
2. Một tool quét toàn repository, tool khác chỉ quét diff.
3. So style checker với security analyzer bằng tổng findings.
4. Không kiểm tra rule tương đương có được bật.
5. Dùng dependency/JDK/classpath khác nhau.
6. Dùng warm cache cho tool này, cold cache cho tool kia mà không công bố.
7. Coi mọi finding là true positive.
8. Gọi warning không tái tạo runtime là false positive mà không review path/contract.
9. Gọi mọi issue tool bỏ sót là false negative dù rule không hỗ trợ.
10. Đếm duplicate records như nhiều lỗi độc lập.
11. So severity labels khác taxonomy mà không normalize.
12. Đếm missing report thành zero findings.
13. Không lưu tool version/ruleset/config.
14. Chỉ đo thời gian một lần.
15. Chọn tool theo số lượng warnings lớn nhất.
16. Tuning trên cùng corpus rồi dùng nó để công bố chất lượng.
17. Bỏ qua chi phí triage, maintenance và data handling.
18. Dùng score tổng che critical misses hoặc unsupported issue families.

## 27. Bài tập thực hành

### Bài 1 — Điều kiện cùng nguồn

Tool A chạy trên commit X, Tool B chạy trên commit Y sau khi một method được sửa. Có thể so findings trực tiếp không? Cần cố định những dữ liệu nào?

### Bài 2 — Cùng cấu hình hay tương đương?

Checkstyle không có rule taint tương ứng với CodeQL query về SQL injection. Có nên bật một rule naming để coi như cùng cấu hình? Làm sao ghi kết quả?

### Bài 3 — Positive và negative pair

~~~java
static int unsafe(String s) {
    return s.length();
}

static int safe(String s) {
    if (s == null) return 0;
    return s.length();
}
~~~

Method nào là positive/negative trong corpus nullness? Những assumptions nào cần ghi?

### Bài 4 — Tính precision/recall

Một tool phát hiện 18 trong 30 issue instances đã xác nhận và tạo thêm 6 false positives. Tính TP, FP, FN, precision và recall.

### Bài 5 — Tính F1

Dùng kết quả bài 4. Tính F1 và giải thích vì sao không thể chỉ dựa vào F1 để chọn tool.

### Bài 6 — Tool không báo finding nào

Một scanner chạy complete nhưng không báo finding nào trên corpus có 10 positive cases. Precision là bao nhiêu? Recall là bao nhiêu? Cần tránh cách diễn giải nào?

### Bài 7 — Unsupported capability

Một style checker không có taint rules. Có nên tính 20 SQL injection positives bị bỏ sót thành FN của nó không? Nên ghi trạng thái gì?

### Bài 8 — Duplicate findings

SpotBugs và PMD cùng báo một resource leak tại một method, với hai rule IDs khác nhau. Khi tính issue-level precision, đếm thế nào?

### Bài 9 — Severity mapping

Tool A dùng priority 1–5, Tool B dùng error/warning/note. Cần làm gì trước khi so critical/high findings?

### Bài 10 — Cold và warm performance

Tool A cold scan 4 phút, warm scan 1 phút. Tool B cold scan 2 phút, warm scan 1,8 phút. Nếu CI chạy cold cho mỗi PR, kết luận nào phù hợp? Cần thêm dữ liệu gì?

### Bài 11 — False positive do mất correlation

Tool A báo null dereference sau guard; reviewer chứng minh nhánh null return trước dereference. Nên đánh giá ở đâu trong corpus? Chỉ số nào bị ảnh hưởng?

### Bài 12 — False negative do thiếu classpath

Tool B không resolve được dependency và không báo SQL sink. Có nên ghi FN ngay? Trạng thái scan cần thể hiện gì?

### Bài 13 — Đánh giá SpotBugs

Một nhóm muốn dùng SpotBugs trước khi compile vì chỉ có source code. Điều gì không phù hợp về input? Cần thay đổi quy trình nào?

### Bài 14 — Scorecard có critical miss

Tool A đạt F1 90%, nhưng bỏ sót một critical vulnerability thuộc nhóm bắt buộc. Tool B F1 82% và không bỏ sót critical case. Chọn theo cách nào?

### Bài 15 — Chạy đồng thời

Hai tools được benchmark song song trên cùng runner, khiến thời gian tăng và một tool timeout. Có thể so wall time với lần chạy riêng trước đó không? Cần thiết kế lại thế nào?

### Bài 16 — Nâng version

Tool upgrade làm findings giảm 30%, source và dependencies giữ nguyên. Những nguyên nhân nào cần kiểm tra trước khi ghi nhận precision tốt hơn?

### Bài 17 — Triage cost

Tool A precision 90%, trung vị triage 15 phút. Tool B precision 82%, triage 3 phút, cùng recall ở mức chấp nhận. Cần thêm tiêu chí nào để lựa chọn?

### Bài 18 — Tích hợp CI

Một plugin xuất HTML nhưng CI gate cần dữ liệu máy. Nên parse DOM HTML hay tìm reporter structured khác? Khi nào adapter HTML mới có thể chấp nhận?

### Bài 19 — Ensemble

Tool A phát hiện issue set `{1,2,3}`, Tool B phát hiện `{2,3,4}`. Corpus ground truth có `{1,2,3,4,5}`. Tính recall của ensemble theo issue instances.

### Bài 20 — Thiết kế pilot

Hãy lập kế hoạch pilot cho một ứng dụng Java nhiều module với ba issue families: nullness, resource leak và SQL injection. Nêu source snapshot, corpus, rule mapping, metrics, CI trial và điều kiện ra quyết định.

## 28. Gợi ý lời giải

**Bài 1.** Không thể so trực tiếp như cùng input. Cần cùng commit/source snapshot, lockfile/dependencies, JDK/compiler options, generated sources, modules/source sets, rule configuration và scope.

**Bài 2.** Không. Naming không tương đương SQL taint. Ghi `NOT_EVALUATED/UNSUPPORTED_FOR_THIS_ISSUE_FAMILY` cho Checkstyle; chọn scanner có taint capability để so property đó.

**Bài 3.** `unsafe` là positive nếu parameter có thể null; `safe` là negative với điều kiện parameter local không bị thay đổi và guard bảo vệ dereference. Cần ghi caller/contract assumptions.

**Bài 4.** TP=18, FP=6, FN=12. Precision=18/(18+6)=75%; recall=18/(18+12)=60%.

**Bài 5.** F1=2×0,75×0,60/(0,75+0,60)≈66,7%. F1 che việc recall còn thấp; cần xem critical misses, severity và triage cost.

**Bài 6.** Precision không xác định vì TP+FP=0; recall=0/10=0 nếu scan complete và tool được kỳ vọng hỗ trợ rule. Không nói precision 100% hoặc “không có lỗi”.

**Bài 7.** Không. Tool không hỗ trợ property này nên ghi NOT_EVALUATED/unsupported; đây vẫn là functional gap trong lựa chọn tool.

**Bài 8.** Nếu hai records map về cùng một issue instance, TP issue-level là 1, duplicate records là 1; giữ provenance và rule IDs riêng.

**Bài 9.** Xây mapping có version, giữ raw severity và review các rule cụ thể; không giả định priority số học tương đương label khác.

**Bài 10.** Nếu CI cold mỗi PR, cold time có liên quan hơn: Tool B nhanh hơn theo ví dụ. Cần lặp nhiều lần, cùng runner, scan completeness, memory và chất lượng findings.

**Bài 11.** Đây là negative case cho nullness theo assumptions đã chứng minh. Finding của Tool A là FP; precision giảm và triage cost tăng.

**Bài 12.** Chưa nên tính FN nếu scan thiếu dependency và chưa hoàn tất semantic analysis. Ghi incomplete/unresolved input; sửa classpath rồi chạy lại.

**Bài 13.** SpotBugs thường phân tích bytecode; source-only chưa đủ. Compile đúng snapshot, cung cấp class files/dependencies rồi chạy checker.

**Bài 14.** Hard gate critical có thể loại Tool A dù F1 cao. Tool B có thể phù hợp hơn nếu đạt các yêu cầu khác và không bỏ sót critical case trong corpus.

**Bài 15.** Không. CPU/memory contention làm thời gian không tương đương. Chạy riêng trên runner tương đương hoặc thiết kế benchmark concurrency riêng có kiểm soát.

**Bài 16.** Kiểm tra ruleset/defaults, scan scope, exclusions, severity filters, parser/classpath, execution status, report schema, fingerprint và code/artifact digest. Chỉ ground-truth review mới cho biết precision đổi.

**Bài 17.** Tính tổng effort = số findings × triage time, critical misses, recall, coverage, developer workflow, cost và mức độ chấp nhận của team. Tool B có thể có tổng chi phí thấp hơn nhưng cần kiểm tra FP/recall cụ thể.

**Bài 18.** Ưu tiên machine-readable report. Adapter HTML chỉ chấp nhận khi không có output cấu trúc, DOM được kiểm soát/versioned, parser có golden tests và gate ghi rõ limitations.

**Bài 19.** Ensemble phát hiện hợp `{1,2,3,4}` = 4 issue instances trên 5 positives. Recall=4/5=80%. Issue 2 và 3 chỉ đếm một lần ở issue-level.

**Bài 20.** Chốt commit/lockfile/JDK; chuẩn bị positive/negative fixtures và historical cases cho ba families; mapping rules theo semantic support; chạy tool riêng với scope đồng nhất; adjudicate TP/FP/FN; đo precision/recall/F1, critical misses, triage, cold/warm performance; tích hợp PR/nightly; đặt hard gates và scorecard; pilot có owner, review version và rollback.
## 29. Checklist trước khi chọn công cụ

1. **Nguồn:** tất cả tools đã chạy trên cùng commit và dependency graph?
2. **Build:** JDK, compiler options, generated sources và artifacts có khớp?
3. **Scope:** modules, source sets, tests và exclusions có tương đương?
4. **Issue family:** đang so cùng property hay chỉ cùng tên gần giống?
5. **Rule mapping:** rule IDs/versions và assumptions có được review?
6. **Corpus:** có positive, negative, boundary và historical cases?
7. **Ground truth:** đã được người có chuyên môn xác nhận?
8. **Metrics:** precision, recall, F1, critical misses và triage cost có được báo riêng?
9. **Unsupported:** khả năng không hỗ trợ có được phân biệt với FN?
10. **Duplicates:** findings được map về issue instances đúng cách?
11. **Performance:** cold/warm/incremental runs có điều kiện đo tương đương?
12. **Completeness:** tool có timeout, partial scan hoặc missing input?
13. **Integration:** IDE, Gradle/Maven, CI, report formats và baseline có hoạt động?
14. **Maintenance:** rule tuning, models, upgrades và compatibility có chi phí?
15. **Governance:** license, privacy, data residency và quyền truy cập?
16. **Hard gates:** có critical misses hoặc thiếu capability bắt buộc?
17. **Reproducibility:** source/config/tool versions và raw reports có được lưu?
18. **Decision:** kết luận có nêu rõ phạm vi, limitations và điều kiện review?

## 30. Tổng kết

- So sánh công cụ chỉ có ý nghĩa khi **source snapshot, dependencies, JDK, scope và điều kiện thực nghiệm** được cố định hoặc mọi khác biệt được công bố.
- **Cùng cấu hình** nghĩa là mục tiêu/rule semantics tương đương, không phải dùng cùng một file config hay cờ CLI.
- **Cùng loại vấn đề** cần được chia thành scenarios cụ thể: direct, interprocedural, guarded, alias, exceptional path và library boundary.
- Corpus phải có **positive, negative, boundary và ground-truth review**; tuning set không nên đồng nhất với evaluation set.
- **Precision, recall và F1** phải được tính trên unit of analysis rõ ràng; unsupported capability khác false negative.
- **Critical misses, false-positive triage cost, trace quality, performance và scan completeness** đều quan trọng, không thể chỉ nhìn tổng findings.
- Checkstyle, PMD, SpotBugs, Error Prone, Sonar analyzers, CodeQL và Semgrep có vai trò/engine khác nhau; chọn theo **issue family và bằng chứng trên phiên bản thực**.
- Scorecard cần có **hard gates** để một điểm tổng cao không che thiếu sót nghiêm trọng.
- Một pilot tốt phải kiểm tra **IDE, build, CI, reports, baseline, upgrades và chi phí vận hành**.
- Kết luận nên nêu rõ **tool nào phù hợp với property nào, trong scope nào, với limitations và điều kiện nào**, thay vì tuyên bố một sản phẩm tốt nhất trong mọi tình huống.

**Câu hỏi then chốt:** “Nếu các công cụ nhận cùng một phiên bản chương trình, cùng dependency/build context và được giao cùng một property với rule mapping rõ ràng, công cụ nào tìm đúng nhiều vấn đề nhất với chi phí triage và vận hành mà nhóm có thể chấp nhận?”**











