# Tránh suy ra chất lượng chỉ từ tổng số cảnh báo hoặc điểm tổng hợp

## Mục tiêu học tập

Khi đánh giá công cụ phân tích tĩnh Java, dashboard thường đưa ra những con số dễ nhìn: tổng số cảnh báo, số cảnh báo nghiêm trọng, số issue mới, tỷ lệ đã sửa hoặc một **điểm chất lượng tổng hợp**. Những con số này hữu ích để theo dõi, nhưng không tự trả lời được câu hỏi quan trọng nhất: **công cụ có giúp phát hiện và xử lý đúng những rủi ro của hệ thống trong phạm vi cần bảo vệ hay không?**

Hai công cụ có thể báo 40 và 400 findings trên cùng một repository mà công cụ thứ nhất không nhất thiết tốt hơn. Một công cụ có thể báo ít vì rule chính xác và ít trùng lặp; cũng có thể báo ít vì thiếu rule bảo mật, không quét module quan trọng hoặc không mô hình hóa được framework. Một điểm tổng hợp cao có thể che việc công cụ không phát hiện được một lỗi nghiêm trọng trong luồng dữ liệu nhạy cảm.

Bài học thuộc chương **Đánh giá và chọn công cụ** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Ta sẽ xây dựng cách đánh giá dựa trên **phạm vi, chất lượng findings, độ bao phủ rule, bằng chứng false positive/false negative, khả năng tích hợp và chi phí vận hành**. Nội dung áp dụng cho phân tích source/AST, bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng và các công cụ Java dùng trong IDE, build, CI.

Sau bài học, bạn có thể:

1. Phân biệt **finding, issue, bug pattern, occurrence, duplicate và accepted risk**.
2. Giải thích vì sao số cảnh báo thô phụ thuộc scope, rule set, version, cấu hình và cách nhóm kết quả.
3. Chọn mẫu đánh giá có positive, negative, boundary và lỗi thực tế; đo precision có kiểm soát và nhận diện giới hạn khi ước lượng recall.
4. Đọc severity, confidence, exploitability, exposure và tác động như những chiều khác nhau.
5. Nhận diện rủi ro khi chuẩn hóa hoặc cộng điểm từ nhiều chỉ số thành một score.
6. So sánh công cụ bằng ma trận yêu cầu, bằng chứng và các điều kiện loại trừ không thể bù bằng điểm tổng.
7. Thiết kế quality gate theo rủi ro, issue mới, baseline và trạng thái hoàn tất của lần phân tích.

## 1. Vì sao tổng số cảnh báo không phải thước đo chất lượng?

Giả sử hai analyzer quét cùng một ứng dụng:

```text
Analyzer A: 38 findings
Analyzer B: 310 findings
```

Không thể kết luận A tốt hơn chỉ vì báo ít hơn, cũng không thể kết luận B tốt hơn vì tìm thấy nhiều vấn đề hơn. Có nhiều cách giải thích:

- B có nhiều detector hơn và phát hiện các bug pattern mà A không hỗ trợ.
- B báo nhiều occurrence cho cùng một nguyên nhân, còn A nhóm chúng thành một issue.
- A bỏ sót một module hoặc không resolve được dependency.
- B có false positive cao hơn, khiến developer mất thời gian xác minh.
- A đã suppress nhiều pattern hoặc dùng baseline cũ.
- Hai công cụ phân loại một vấn đề ở các severity khác nhau.
- Một công cụ phân tích source, công cụ kia phân tích bytecode với scope khác.
- Phiên bản rule hoặc compiler khác nhau làm kết quả thay đổi.

**Số finding chỉ là đầu ra của một cấu hình phân tích cụ thể**, không phải phép đo trực tiếp số lỗi thật của chương trình.

### 1.1. Tách ba câu hỏi

| Câu hỏi | Bằng chứng cần xem |
| --- | --- |
| Công cụ đã phân tích đúng phạm vi chưa? | Module, source set, class targets, classpath, entry points, rule set, trạng thái hoàn tất |
| Findings có hữu ích và đúng không? | Trace, pattern ID, vị trí, false positives, false negatives, khả năng tái hiện |
| Công cụ có phù hợp để vận hành lâu dài không? | Tốc độ, tài nguyên, IDE/build/CI integration, báo cáo, triage effort, licensing và governance |

Nếu chưa xác minh câu hỏi thứ nhất, không nên so số finding ở câu hỏi thứ hai. Một công cụ quét ít code hơn có thể báo ít cảnh báo hơn một cách hoàn toàn dễ hiểu.

### 1.2. Ít cảnh báo có thể là tín hiệu tốt hoặc xấu

**Tín hiệu tốt:** detector chính xác hơn, trùng lặp được nhóm hợp lý, code đã sửa lỗi, baseline được xử lý có kỷ luật.

**Tín hiệu xấu:** rule bị tắt, scope thiếu, dependency không được resolve, model sai, timeout, filter rộng hoặc tool không nhận diện được pattern quan trọng.

Muốn phân biệt hai trường hợp phải xem **nguyên nhân thay đổi**, không nhìn một con số cuối.

## 2. Hiểu đúng đơn vị đang được đếm

Dashboard có thể hiển thị “warning”, “issue”, “bug”, “finding”, “violation” hoặc “problem”. Những thuật ngữ này không có nghĩa thống nhất giữa các công cụ.

### 2.1. Các đơn vị thường gặp

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rule / detector** | Một quy tắc hoặc bộ phát hiện | Rule tìm null dereference |
| **Bug pattern** | Mẫu hành vi có nguy cơ | Dereference một giá trị có thể null |
| **Finding / occurrence** | Một vị trí cụ thể bị báo | Method A dereference biến x ở dòng 42 |
| **Issue** | Đối tượng quản lý có thể nhóm một hoặc nhiều findings | Một lỗi thiết kế được báo ở nhiều call sites |
| **Duplicate** | Finding trùng hoặc cùng nguyên nhân theo chính sách grouping | Cùng bug pattern trên các nhánh tương tự |
| **Suppression** | Finding bị loại/ẩn theo cơ chế được cấu hình | Annotation hoặc filter |
| **Baseline item** | Finding cũ được ghi nhận để so sánh issue mới | Nợ cảnh báo trước khi áp gate |
| **Accepted risk** | Rủi ro được review và chấp nhận có lý do | Một warning không thể sửa ngay, có owner và hạn xem lại |

Ví dụ một bug trong helper được gọi từ 30 nơi có thể tạo:

- 1 finding tại helper.
- 30 findings tại caller.
- 1 issue được nhóm thành “cùng nguyên nhân”.
- 30 occurrence được giữ riêng để review từng đường gọi.

Tất cả cách đếm trên có thể hợp lý cho một mục đích cụ thể. Nhưng **không thể so trực tiếp** số “1” của một công cụ với số “30” của công cụ khác mà không chuẩn hóa định nghĩa.

### 2.2. Unique bug pattern không đồng nghĩa unique bug

Nếu repository có 20 findings thuộc pattern null dereference, ta biết có 20 occurrence được detector gắn pattern đó. Ta chưa biết:

- Có bao nhiêu lỗi độc lập?
- Bao nhiêu occurrence bắt nguồn từ cùng một API contract?
- Có bao nhiêu đường thực thi khả thi?
- Bao nhiêu findings là false positive?
- Có finding nào bị nhóm hoặc suppress?

**Đếm theo pattern** giúp hiểu phân bố rule; **đếm theo nguyên nhân** giúp ưu tiên sửa; **đếm theo occurrence** giúp kiểm tra từng đường. Ba góc nhìn phục vụ mục đích khác nhau.

### 2.3. Định nghĩa metric trước khi so sánh

Mỗi chỉ số cần có:

```text
Metric name:
Unit:
Numerator:
Denominator:
Inclusion / exclusion rules:
Grouping / deduplication policy:
Analysis scope:
Tool and rule version:
Time window:
Data source:
Known limitations:
```

Ví dụ “findings per KLOC” không có ý nghĩa rõ nếu không biết:

- KLOC tính source hay generated code?
- Có tính test code không?
- Một finding ở nhiều dòng được tính một hay nhiều?
- Code bị exclude có nằm trong mẫu số?
- Hai công cụ có quét cùng module và cùng ngôn ngữ không?

## 3. Scope và denominator: so sánh trên cùng mặt bằng

Một so sánh công bằng cần chốt **tập mã và rule mà mỗi công cụ được kỳ vọng phân tích**.

### 3.1. Scope manifest

Trước khi benchmark, ghi:

```text
Repository commit:
Build modules:
Source sets: main / test / generated / integration
Analysis targets:
Excluded packages and generated code:
JDK / compiler version:
Dependency lockfile and classpath:
Framework entry points:
Enabled rules / categories:
External models / annotations:
Suppressions / filters / baseline:
Analyzer and plugin versions:
Run completion status:
```

Nếu công cụ A quét main còn công cụ B quét main cùng test và generated code, tổng finding khác nhau không thể được diễn giải như khác biệt chất lượng detector.

### 3.2. Denominator phải khớp với metric

| Metric | Mẫu số phù hợp có thể là | Điều cần tránh |
| --- | --- | --- |
| Findings trên KLOC | KLOC thuộc đúng target scope | Chia findings của main + test cho KLOC chỉ main |
| Findings trên class | Số class thực sự được phân tích | Dùng tổng class trong repository khi nhiều class bị skip |
| Rule coverage | Số rule bắt buộc có bằng chứng được áp dụng / số rule yêu cầu | Đếm rule chỉ được bật trong config |
| Positive-control pass rate | Số fixture dương tính được phát hiện / số fixture dương tính thuộc scope hỗ trợ | Đưa fixture ngoài năng lực công cụ vào mẫu số mà không phân loại |
| Review precision | Số findings được reviewer xác nhận đúng / số findings đã adjudicate | Coi finding chưa review là false positive |
| Triage effort | Tổng thời gian review / số findings được review | So thời gian nhóm khác nhau mà không kiểm soát độ phức tạp |

### 3.3. Coverage không chỉ là số file

Đối với static analysis Java, scope có thể bị giới hạn bởi:

- Class file chưa được biên dịch hoặc không nằm trong target.
- Reflection và dynamic loading.
- Framework callback/entry point không được mô hình hóa.
- Native methods và thư viện ngoài.
- Call graph, alias, heap hoặc context sensitivity.
- Rule không hỗ trợ API/framework cụ thể.
- Timeout, path budget, solver unknown.

Vì vậy “đã quét 100% class” chỉ nói về target coverage theo đơn vị class, không chứng minh mọi method, mọi rule hay mọi đường thực thi đã được phân tích sâu như nhau.

## 4. Severity, confidence và impact là các chiều khác nhau

Một finding cần được đọc trong bối cảnh:

- **Severity:** mức độ hậu quả nếu vấn đề xảy ra theo thang của công cụ/chính sách.
- **Confidence:** mức độ tin cậy của detector rằng pattern được nhận diện đúng.
- **Exploitability:** điều kiện để tác nhân bên ngoài hoặc môi trường kích hoạt vấn đề.
- **Exposure:** phần hệ thống hoặc dữ liệu bị ảnh hưởng và khả năng tiếp cận đường lỗi.
- **Reachability:** đường từ entry point tới vị trí nguy hiểm có khả thi không.
- **Business impact:** hậu quả với dịch vụ, người dùng, dữ liệu hoặc vận hành.
- **Remediation cost:** chi phí và phạm vi cần thay đổi để sửa.

Không được dùng một trường thay cho tất cả các trường còn lại.

### 4.1. Ví dụ hai finding cùng severity

| Finding | Severity do policy gán | Confidence | Exposure/điều kiện | Cách triage |
| --- | --- | --- | --- | --- |
| SQL string nối dữ liệu request | Cao | Cao nếu trace source-to-sink rõ | Endpoint công khai, input do client kiểm soát | Ưu tiên xử lý ngay |
| API nội bộ có thể trả null | Trung bình | Thấp nếu thiếu model | Caller chỉ chạy trong migration hiếm | Xác minh contract và đường gọi |

Severity cao không tự chứng minh đường khai thác; confidence thấp không có nghĩa finding vô dụng. Cần xem bằng chứng và điều kiện.

### 4.2. Priority của tool không phải mức rủi ro tổ chức

SpotBugs và các analyzer khác có thể dùng priority/category riêng. Tổ chức cần mapping từ trường của tool sang policy nội bộ, nhưng phải lưu lại:

- Priority/category nguyên bản.
- Mapping version.
- Điều kiện bổ sung từ context ứng dụng.
- Ai đã quyết định nâng/hạ mức rủi ro và lý do.

Không âm thầm đổi priority để dashboard đẹp hơn hoặc để một quality gate dễ pass.

## 5. Precision: đo bao nhiêu findings được xác nhận đúng

Trong một tập mẫu đã được review, có thể định nghĩa:

```text
Precision = TP / (TP + FP)
```

Trong đó:

- **TP (true positive):** finding được xác nhận phản ánh một vấn đề thuộc rule/policy đang xét.
- **FP (false positive):** finding không có đường vi phạm khả thi theo semantics và scope đã định.

Ví dụ: review 100 findings, 82 được xác nhận true positive và 18 false positive:

```text
Precision = 82 / (82 + 18) = 0.82 = 82%
```

Con số 82% chỉ mô tả **mẫu đã review**, với cách adjudication đã dùng. Nó không tự đại diện cho toàn bộ repository, mọi category hay mọi phiên bản tương lai.

### 5.1. Sampling phải tránh thiên lệch

Nếu reviewer chỉ xem các finding severity cao, precision đo được là precision của **nhóm severity cao được lấy mẫu**, không phải toàn bộ findings.

Các chiến lược lấy mẫu:

- **Random sample:** chọn ngẫu nhiên trong từng nhóm có cùng định nghĩa.
- **Stratified sample:** chia theo category, severity, priority, module hoặc rule rồi lấy mẫu trong mỗi nhóm.
- **Risk-based sample:** ưu tiên findings có tác động cao, nhưng phải báo đây là mẫu ưu tiên rủi ro.
- **New-finding sample:** tập trung findings mới so với baseline để đánh giá chất lượng gate.

Ghi số lượng từng strata, cách chọn và findings chưa review. Không trộn nhóm mẫu khác nhau rồi so phần trăm như thể cùng population.

### 5.2. Adjudication: ai quyết định đúng hay sai?

Một finding có thể phụ thuộc contract hoặc business context mà reviewer đầu tiên chưa biết. Nên định nghĩa:

1. Reviewer xác minh rule ID, source location và trace.
2. Kiểm tra input, path condition, API contract, model và classpath.
3. Tìm witness hoặc phản chứng.
4. Phân loại TP, FP, inconclusive hoặc accepted risk.
5. Với finding bất đồng, có reviewer thứ hai hoặc người sở hữu domain quyết định.
6. Lưu lý do và bằng chứng để tái sử dụng trong regression.

**Inconclusive không được gộp vào FP** chỉ vì chưa tái hiện được lỗi. Static finding có thể phản ánh một đường hiếm hoặc phụ thuộc cấu hình chưa có trong test.

## 6. Recall: khó đo hơn precision

Trong một tập có ground truth đã biết:

```text
Recall = TP / (TP + FN)
```

**FN (false negative)** là lỗi thuộc phạm vi mà công cụ đáng lẽ phát hiện nhưng không được báo.

Ví dụ một bộ fixture có 40 lỗi đã biết, analyzer phát hiện 34 và bỏ sót 6:

```text
Recall = 34 / (34 + 6) = 85%
```

Đây chỉ là recall trên **bộ fixture và các rule đã định nghĩa**. Trong một repository thực, ta thường không biết toàn bộ lỗi chưa được phát hiện. Vì vậy không thể lấy số findings hiện tại làm mẫu số để tính recall toàn hệ thống.

### 6.1. Vì sao không biết toàn bộ FN?

Những lỗi bị bỏ sót có thể:

- Chưa từng được phát hiện bởi test hoặc incident.
- Nằm ở module, rule hoặc framework ngoài scope.
- Phụ thuộc reflection, native code hoặc cấu hình runtime.
- Bị model sai cắt mất taint/null/alias flow.
- Nằm trên đường hiếm hoặc tương tác nhiều method.
- Không thuộc bug patterns mà tool hỗ trợ.

Nếu không có ground truth, số FN là **không quan sát trực tiếp được**. Hãy đánh giá bằng nhiều loại bằng chứng thay vì tuyên bố một recall chính xác giả tạo.

### 6.2. Các nguồn tạo ground truth hữu ích

| Nguồn | Giá trị | Giới hạn |
| --- | --- | --- |
| Lỗi đã sửa trong lịch sử repository | Gắn với lỗi thực tế và patch | Không phải mọi lỗi cũ đều có thể tái tạo thành fixture |
| Security advisories / bug reports của dependency | Có mô tả nguyên nhân và phiên bản | Có thể không khớp framework/config của dự án |
| Mutation/injected bugs có chủ đích | Biết chính xác nơi lỗi được tạo | Có thể dễ hơn lỗi production |
| Positive-control suite của rule | Xác nhận detector nhận dạng một số mẫu | Không đại diện mọi biến thể |
| Regression tests sau incident | Có input và expected behavior | Chỉ bao phủ incident đã biết |
| Expert review độc lập | Phát hiện rủi ro chưa được tool báo | Tốn thời gian, có bất đồng |

### 6.3. Không biến fixture pass rate thành recall toàn cục

Nếu analyzer phát hiện 19/20 injected bugs:

```text
Fixture detection rate = 19/20 = 95%
```

Tên phù hợp là **tỷ lệ phát hiện trên bộ fixture**, không phải “recall của công cụ là 95%”. Fixture có thể thiên về các pattern dễ, một framework hoặc một loại input. Cần báo rõ:

- Bug classes được thử.
- Các biến thể không có trong bộ test.
- Số positive/negative/boundary cases.
- Version và configuration.
- Lý do một fixture không được tính là supported.

## 7. F-score và điểm tổng hợp: tiện cho báo cáo, nguy hiểm khi dùng làm quyết định duy nhất

Precision và recall đôi khi được gộp thành F1:

```text
F1 = 2 × Precision × Recall / (Precision + Recall)
```

F1 có thể tóm tắt một trade-off trên một tập ground truth xác định. Nhưng nếu recall không đo được hoặc fixture không đại diện, F1 không tự biến thành thước đo chất lượng tổng thể của công cụ.

### 7.1. Ví dụ điểm tổng hợp

Một nhóm đánh giá đặt các trọng số minh họa:

```text
Overall score =
    0.35 × Detection evidence
  + 0.25 × Precision
  + 0.15 × Coverage
  + 0.15 × Integration
  + 0.10 × Performance
```

Giả sử công cụ X có:

| Thành phần | Điểm giả định | Trọng số | Đóng góp |
| --- | ---: | ---: | ---: |
| Detection evidence | 90 | 0,35 | 31,50 |
| Precision | 88 | 0,25 | 22,00 |
| Coverage | 60 | 0,15 | 9,00 |
| Integration | 95 | 0,15 | 14,25 |
| Performance | 92 | 0,10 | 9,20 |
| **Tổng** |  |  | **85,95/100** |

Điểm 85,95 trông cao, nhưng coverage 60 có thể có nghĩa một nhóm API bảo mật hoặc module quan trọng chưa được phân tích. Nếu đó là yêu cầu bắt buộc, điểm integration/performance cao **không được phép bù** cho việc thiếu coverage.

### 7.2. Vấn đề compensability

Weighted sum cho phép một chiều yếu được bù bởi chiều khác. Điều này hợp lý với một số tiêu chí có thể đánh đổi, như thời gian chạy và chi phí vận hành. Nó không phù hợp với các điều kiện **bắt buộc** như:

- Không bỏ qua module thanh toán hoặc xử lý dữ liệu nhạy cảm.
- Có rule bắt buộc cho lỗ hổng bảo mật trọng yếu.
- Có thể xuất raw findings và trạng thái run.
- Không chấp nhận timeout âm thầm.
- Model của API trọng yếu phải được kiểm chứng.

Nên dùng **hard gates** trước điểm tổng hợp:

```text
If mandatory security coverage < threshold:
    tool is NOT ELIGIBLE

If required targets are skipped or completion is unknown:
    evaluation is INCOMPLETE

Only eligible tools:
    compare quality, integration, cost and performance
```

### 7.3. Trọng số là quyết định chính sách

Trọng số 35% detection và 25% precision không phải sự thật khoa học áp dụng cho mọi dự án. Một hệ thống tài chính, ứng dụng nội bộ và thư viện open-source có thể ưu tiên khác nhau.

Khi dùng weighted score:

1. Công bố trọng số trước khi xem kết quả nếu có thể.
2. Gắn mỗi điểm với dữ liệu và rubric có thể kiểm tra.
3. Báo điểm thành phần cùng điểm tổng.
4. Phân tích độ nhạy khi thay đổi trọng số hợp lý.
5. Đặt hard gate cho điều kiện không được bù.
6. Không dùng điểm tổng để xóa bỏ một finding critical đã xác nhận.

## 8. Chuẩn hóa metric: một con số có thể thay đổi vì cách chia

### 8.1. Findings trên KLOC

Một metric phổ biến:

```text
Finding density = findings / KLOC
```

Giả sử:

| Dự án | Findings | KLOC | Density |
| --- | ---: | ---: | ---: |
| A | 80 | 40 | 2,0 |
| B | 120 | 120 | 1,0 |

Dự án B có tổng finding nhiều hơn nhưng density thấp hơn. Điều này **không chứng minh B có code quality tốt hơn** vì:

- Code A và B có thể khác độ phức tạp, ngôn ngữ, domain và mức exposure.
- Finding có thể tập trung ở một module nhỏ nhưng critical.
- Tool/rule/scope có thể khác.
- KLOC không đo số entry points, độ phức tạp đường đi hay lượng dữ liệu nhạy cảm.
- Generated code/test code có thể làm mẫu số phình lên.

Density chỉ là một góc nhìn để theo dõi **xu hướng trong scope ổn định**, không phải thước đo độc lập để xếp hạng hệ thống.

### 8.2. Z-score và min-max

Chuẩn hóa có thể giúp so metric khác đơn vị, nhưng cũng tạo rủi ro:

- **Min-max** phụ thuộc min/max của tập công cụ được so. Thêm một công cụ cực trị có thể đổi điểm của các công cụ còn lại.
- **Z-score** phụ thuộc mean và standard deviation của population. Đổi tập mẫu có thể đổi điểm dù tool không thay đổi.
- Metric lệch mạnh hoặc có outlier có thể làm diễn giải khó.
- Chuẩn hóa không sửa được dữ liệu đầu vào không tương đương.

Nếu phải dùng, lưu cả **giá trị gốc**, công thức, population, thời điểm và cách xử lý outlier.

### 8.3. Tránh double-counting

Một finding có thể tác động đồng thời:

- Số findings.
- Số high-severity findings.
- Số findings theo category.
- Số issue mới.
- Điểm risk-weighted.

Nếu các chỉ số này đều đưa vào score như các bằng chứng độc lập, cùng một finding có thể bị tính nhiều lần. Điểm tổng sẽ vô tình ưu tiên công cụ có cách phân loại hoặc grouping khác.

## 9. So sánh công cụ bằng bộ kiểm thử có kiểm soát

Một evaluation tốt không chỉ chạy hai tool trên một repository rồi so report. Nó cần **bộ dữ liệu và câu hỏi đánh giá** có thể lặp lại.

### 9.1. Ba nhóm chương trình kiểm thử

**A. Positive corpus — có lỗi đã biết**

- Lỗi thực tế đã sửa trong repository.
- Fixture có chủ đích cho null dereference, resource leak, SQL injection, path traversal hoặc concurrency issue.
- Bug pattern ở các đường trực tiếp và liên phương thức.
- Case có overload, generic, inheritance, alias và framework call.

**B. Negative corpus — mẫu an toàn**

- Defensive copy đúng.
- Try-with-resources đúng.
- Parameterized SQL đúng.
- Guard null trên cùng giá trị.
- Validation đúng context.
- Code có tên method đáng ngờ nhưng semantics an toàn.

**C. Boundary/unknown corpus — vùng khó**

- Reflection, native method, dynamic plugin.
- Missing dependency hoặc unresolved symbol.
- Callback asynchronous.
- Generic erasure và bridge methods.
- Path explosion/timeout.
- Framework entry point và external model.

### 9.2. Ma trận mẫu

| Nhóm | Ví dụ Java | Mục tiêu đánh giá |
| --- | --- | --- |
| Nullness | Gọi length trên nhánh có thể null | Detector nullness và path reasoning |
| Resource | Mở stream không đóng trên exceptional path | Ownership và cleanup model |
| Security | User input nối SQL | Source-to-sink/taint |
| Safe security | PreparedStatement với placeholder | Negative control |
| Alias | Getter trả field byte array | Heap/points-to |
| Safe alias | Defensive clone | Copy summary |
| Dynamic dispatch | Interface có implementation an toàn/nguy hiểm | Call graph |
| Generic | Holder chứa byte array | Type metadata và erasure |
| Callback | Executor chạy lambda sau khi return | Async model |
| Unknown | Native method không có model | Trạng thái inconclusive |

### 9.3. Chạy cùng điều kiện

Với mỗi công cụ, ghi:

```text
Tool and version:
Plugin / runtime version:
JDK / compiler:
Repository commit:
Build artifacts and dependency hashes:
Target modules / source sets / classes:
Rule IDs and categories enabled:
Models / annotations / entry points:
Suppressions / filters / baseline:
Path / time / memory budgets:
Cache mode:
Completion / skipped / timeout / unknown:
Raw findings:
Machine-readable report:
```

Nếu một công cụ không hỗ trợ một nhóm rule, ghi **unsupported**. Không âm thầm loại nhóm đó khỏi kết quả rồi tuyên bố hai công cụ có cùng coverage.

## 10. Ví dụ Java: cùng một lỗi, nhiều cách đánh giá

Xét lỗi chia cho 0:

```java
final class PriceCalculator {
    private PriceCalculator() {}

    static int discount(int amount, int divisor) {
        return amount / divisor;
    }
}
```

Một tool có thể báo tại phép chia vì divisor không được chứng minh khác 0. Tool khác chỉ báo khi có call path cụ thể truyền 0. Một tool thứ ba không có rule phù hợp.

### 10.1. Ba mức kết quả khác nhau

| Kết quả | Diễn giải |
| --- | --- |
| Possible division by zero tại method | Method-level warning: tham số có thể nhận 0 theo abstraction |
| Trace từ calculateInvoice truyền 0 | Có witness liên phương thức cụ thể |
| Không có finding | Có thể an toàn, ngoài scope, thiếu rule, thiếu summary hoặc detector không hỗ trợ |

Không thể xếp hạng ba công cụ chỉ bằng số lượng. Cần xem **mức bằng chứng** và mục tiêu rule.

### 10.2. Positive và negative call sites

```java
static int safeInvoice(int amount) {
    return PriceCalculator.discount(amount, 2);
}

static int unsafeInvoice(int amount, int configuredDivisor) {
    return PriceCalculator.discount(amount, configuredDivisor);
}
```

Một analyzer context-sensitive có thể phân biệt hai caller tốt hơn một analyzer gộp input vào summary chung. Tuy nhiên, finding ở method discount vẫn có thể đúng ở mức method vì API cho phép tham số 0.

**Evaluation phải xác định đơn vị đúng:** đánh giá method-level contract hay đường lỗi ở entry point cụ thể.

## 11. Đánh giá chất lượng findings: từ report tới kết luận

Một finding hữu ích cần có đủ thông tin để developer xác minh:

- Rule ID/pattern ID và mô tả.
- Class, method, location và artifact revision.
- Source, sink hoặc thao tác nguy hiểm.
- Trace/đường dữ liệu hoặc điều kiện nhánh nếu có.
- Severity/priority và confidence.
- Hướng khắc phục có liên quan đến semantics.
- Trạng thái model, suppression và rule version.

### 11.1. Rubric review

| Tiêu chí | Câu hỏi | Ví dụ điểm đánh giá |
| --- | --- | --- |
| Correctness | Có đường vi phạm khả thi không? | Confirmed / disproved / unknown |
| Trace quality | Có lần theo nguồn tới sink đủ rõ không? | Complete / partial / absent |
| Context | Có hiểu API, ownership và framework không? | Correct / missing model / incorrect |
| Actionability | Developer biết sửa ở đâu và vì sao không? | Direct / needs investigation / vague |
| Duplication | Có trùng nguyên nhân với finding khác không? | Unique / duplicate / related |
| Risk relevance | Hậu quả có liên quan policy của dự án không? | Critical / material / low / none |

Không cần biến rubric thành một điểm số duy nhất. Các trạng thái định tính thường giúp giữ nguyên lý do reviewer ra quyết định.

### 11.2. Phân biệt false positive với accepted risk

**False positive:** tool báo một vi phạm nhưng sau điều tra, điều kiện vi phạm không thể xảy ra trong scope/contract đã xác định.

**Accepted risk:** có vấn đề hoặc điều kiện rủi ro thật, nhưng tổ chức quyết định tạm thời chấp nhận vì trade-off đã được review.

**Won't fix** cũng không tự động đồng nghĩa false positive. Nếu dashboard gộp cả ba nhóm vào “dismissed”, precision và số issue mở sẽ bị sai lệch.

### 11.3. Reviewer disagreement

Nếu hai reviewer bất đồng:

1. Giữ trạng thái inconclusive.
2. Bổ sung input, trace, contract hoặc reproduction.
3. Mời domain owner/security reviewer khi cần.
4. Ghi lý do kết luận cuối và bằng chứng.
5. Dùng kết quả để cải thiện fixture/model/rule.

Không ép reviewer chọn TP/FP chỉ để hoàn tất dashboard.

## 12. Đánh giá theo category, không chỉ tổng điểm

Một công cụ có thể mạnh về correctness nhưng yếu về security; công cụ khác có nhiều security detectors nhưng báo nhiều issue trùng.

Nên tách kết quả theo nhóm:

| Category | Ví dụ câu hỏi |
| --- | --- |
| **Correctness** | Nullness, bounds, sai hợp đồng API có được phát hiện không? |
| **Resource management** | Stream, connection, lock có được xử lý trên mọi đường thoát? |
| **Security** | Có source-to-sink flow, sanitizer context và framework sources không? |
| **Concurrency** | Có mô hình shared state, synchronization và async callbacks không? |
| **API misuse** | Có hiểu overload, generic, inheritance và version-specific contracts? |
| **Maintainability/design** | Có rule về code smell/complexity và chúng có phù hợp policy? |
| **Performance** | Có phát hiện allocation/hot-path patterns trong scope hữu ích? |

### 12.1. Không lấy điểm trung bình che một category bắt buộc

Ví dụ một ứng dụng xử lý thanh toán có thể yêu cầu:

- Security source-to-sink coverage đạt mức tối thiểu.
- Nullness/resource findings có trace đủ dùng.
- Không có lỗi nghiêm trọng chưa xử lý.
- Build/CI có thể chạy ổn định trong ngân sách.

Nếu một công cụ đạt 95 điểm maintainability nhưng không hỗ trợ framework source quan trọng, **điểm trung bình không làm nó đủ điều kiện**.

### 12.2. Pareto thay vì ép một thứ hạng duy nhất

Một công cụ có thể:

- Chính xác hơn nhưng chậm hơn.
- Bao phủ rộng hơn nhưng cần nhiều triage.
- Tích hợp IDE tốt hơn nhưng report CI kém.
- Dễ tùy biến model hơn nhưng tốn công bảo trì.

Nếu không có công cụ nào tốt nhất ở mọi chiều, biểu diễn các lựa chọn trên **Pareto frontier** có thể trung thực hơn xếp hạng 1–N. Một lựa chọn bị Pareto-dominated nếu có công cụ khác không kém ở mọi chiều và tốt hơn ít nhất một chiều, trong cùng điều kiện đo.

## 13. Ví dụ so sánh hai công cụ bằng evidence thay vì tổng findings

Giả sử Tool A và Tool B được chạy trên cùng snapshot và scope mục tiêu. Dữ liệu dưới đây là **ví dụ giả định để học cách đọc**, không phải benchmark sản phẩm thật:

| Chỉ số | Tool A | Tool B |
| --- | ---: | ---: |
| Target classes bắt buộc | 1.000 | 1.000 |
| Target đã xử lý hoặc cache hợp lệ | 1.000 | 1.000 |
| Rule bắt buộc có evidence | 42/45 | 45/45 |
| Raw findings | 72 | 180 |
| Findings đã adjudicate | 60 | 100 |
| TP trong mẫu đã review | 51 | 70 |
| FP trong mẫu đã review | 9 | 30 |
| Inconclusive trong mẫu | 0 | 0 |
| Positive fixtures phát hiện | 27/30 | 29/30 |
| Negative fixtures bị báo sai | 2/30 | 8/30 |
| Wall time median | 4 phút | 9 phút |
| CI report machine-readable | Có | Có |

Tính precision trên **mẫu đã adjudicate**:

```text
Tool A: 51 / (51 + 9) = 85%
Tool B: 70 / (70 + 30) = 70%
```

Tỷ lệ phát hiện positive fixtures:

```text
Tool A: 27 / 30 = 90%
Tool B: 29 / 30 ≈ 96.7%
```

Negative fixture false-alert rate trong bộ test:

```text
Tool A: 2 / 30 ≈ 6.7%
Tool B: 8 / 30 ≈ 26.7%
```

### 13.1. Diễn giải đúng

- Tool B có evidence trên nhiều rule bắt buộc hơn và phát hiện nhiều positive fixtures hơn trong bộ mẫu này.
- Tool A có precision mẫu cao hơn, ít negative fixtures bị báo hơn và chạy nhanh hơn.
- Tool B có nhiều findings hơn, nhưng một phần lớn hơn trong mẫu review là false positive.
- Cả hai đã xử lý đủ target theo thông tin giả định; vì vậy chênh lệch không được giải thích đơn giản bằng scope thiếu.
- Không có recall toàn repository từ các số này; fixture detection rate chỉ phản ánh bộ fixture đã chọn.

Không thể kết luận Tool A hoặc B tốt hơn cho mọi dự án. Nếu security rule coverage 45/45 là hard requirement, Tool A chưa đạt điều kiện; nếu ngân sách CI chỉ cho phép 5 phút, Tool B cần chiến lược khác hoặc không phù hợp. Nếu team có năng lực triage cao và cần thêm rule coverage, B có thể đáng cân nhắc.

### 13.2. Những dữ liệu còn cần trước quyết định

- Rule nào Tool A chưa có evidence và có quan trọng không?
- 30 FP của Tool B tập trung vào một model dễ sửa hay nhiều nhóm detector?
- Các 3 positive fixtures bị Tool A bỏ có thuộc rule ngoài scope hỗ trợ?
- Có finding critical nào bị cả hai bỏ sót trong lịch sử bug?
- Kết quả có ổn định qua nhiều lần chạy và phiên bản không?
- IDE feedback, onboarding, license và bảo trì rule custom ra sao?

Một bảng số liệu là **điểm bắt đầu điều tra**, không phải kết luận mua/chọn tool.

## 14. Đánh giá chất lượng theo vòng đời vận hành

Một analyzer được chọn sẽ sống cùng nhóm phát triển trong thời gian dài. Cần đánh giá cả khả năng đưa findings vào công việc.

### 14.1. IDE

Kiểm tra:

- Finding có hiển thị gần source và điều hướng được không?
- Có phân biệt pattern, severity, confidence và trace không?
- Kết quả local có nhất quán với CI không?
- Developer có thể xem model/config hiệu lực không?
- Có cơ chế suppression kèm justification?
- Quét có làm IDE phản hồi chậm hoặc tiêu thụ quá nhiều tài nguyên?

### 14.2. Build

Kiểm tra:

- Plugin có tương thích JDK/build tool/version dự án?
- Target bytecode/source set có đúng không?
- Có incremental/cache và invalidation hợp lệ?
- Có machine-readable report?
- Build fail khi issue vượt policy hay chỉ in warning?
- Task skipped/timeout có được phân biệt?

### 14.3. CI

Kiểm tra:

- Có thể pin analyzer, plugin và rule versions?
- Có lưu raw report, artifact digest và scope manifest?
- Có baseline để quản lý nợ cũ nhưng vẫn chặn issue mới?
- Có phân biệt partial/unknown với completed?
- Có thể chạy song song mà không vượt memory/time budget?
- Có API/export để tổng hợp findings và review status?

### 14.4. Governance

Kiểm tra:

- Ai sở hữu custom rules và library models?
- Ai phê duyệt suppression/accepted risk?
- Có review khi nâng version?
- Có quy trình xử lý FP/FN và cập nhật regression suite?
- Dữ liệu source/report được lưu ở đâu, ai truy cập?
- License, support, maintenance và chi phí có phù hợp?

## 15. Một khung chấm điểm có hard gates

Nếu tổ chức cần scorecard, hãy xây theo hai tầng.

### 15.1. Tầng 1: điều kiện bắt buộc

Ví dụ:

| Gate | Tiêu chí | Nếu không đạt |
| --- | --- | --- |
| Scope | Quét được module/source set bắt buộc | Không đủ điều kiện |
| Critical rules | Có detector/model hoặc phương án bổ sung cho yêu cầu trọng yếu | Không đủ điều kiện hoặc cần compensating control |
| Completion | Phân biệt completed, partial, skipped, unknown | Không cho quality PASS khi thiếu bằng chứng |
| Reporting | Xuất raw findings và định danh ổn định | Không đủ khả năng audit |
| Integration | Tích hợp được build/CI theo ngân sách tối đa | Không phù hợp vận hành hiện tại |
| Governance | Có versioning, suppression justification và ownership | Chưa sẵn sàng triển khai rộng |

### 15.2. Tầng 2: so sánh có trọng số

Sau khi qua hard gates, có thể đánh giá:

| Nhóm | Ví dụ trọng số minh họa | Evidence |
| --- | ---: | --- |
| Detection quality | 30% | Positive corpus, historical bugs, trace quality |
| Precision / triage effort | 20% | Adjudicated sample, review time |
| Category coverage | 15% | Rule matrix theo risk requirements |
| Developer experience | 10% | IDE navigation, actionable messages |
| CI/build integration | 10% | Stability, reports, quality gates |
| Performance/cost | 10% | Median/p95, CPU/RSS, runner cost |
| Governance/customization | 5% | Model lifecycle, rule ownership, auditability |

Trọng số trên **chỉ là ví dụ**. Nhóm cần điều chỉnh theo threat model, architecture và năng lực vận hành. Báo cả điểm từng nhóm, raw evidence và các giới hạn; đừng công bố riêng một số tổng.

### 15.3. Sensitivity analysis

Hãy thử thay đổi trọng số trong một khoảng hợp lý:

```text
Scenario 1: ưu tiên detection/security coverage
Scenario 2: ưu tiên precision và developer adoption
Scenario 3: ưu tiên CI runtime/cost
Scenario 4: hard gates nghiêm ngặt hơn cho module nhạy cảm
```

Nếu thứ hạng thay đổi mạnh chỉ vì đổi trọng số nhỏ, kết luận lựa chọn **không ổn định**. Hãy nêu trade-off và để người có trách nhiệm chọn theo ưu tiên thực tế.

## 16. Risk-weighted prioritization: không chỉ cộng severity

Một backlog có thể được ưu tiên dựa trên nhiều chiều:

```text
Priority decision considers:
    severity
    confidence
    reachability / exposure
    asset and data sensitivity
    exploit preconditions
    business impact
    remediation cost
    existing compensating controls
```

Không nên đưa tất cả thành một công thức duy nhất nếu các yếu tố không có thang đo đáng tin. Có thể dùng ma trận định tính:

| Severity | Confidence | Exposure | Hướng xử lý |
| --- | --- | --- | --- |
| Critical | High | Public entry point | Xử lý khẩn, chặn release theo policy |
| High | Medium | Internal service, sensitive data | Điều tra ưu tiên, bổ sung witness/model |
| Medium | High | Narrow path | Đưa vào sprint gần, thêm regression |
| Low | Low | Không rõ reachability | Giữ inconclusive, cần thêm evidence |

Các hàng chỉ là ví dụ. Policy thật cần gắn với loại tài sản, yêu cầu bảo mật và khả năng khai thác của hệ thống.

### 16.1. Đừng để điểm thấp xóa finding nghiêm trọng

Nếu dashboard có risk score tổng, một finding critical có thể bị “pha loãng” bởi hàng trăm điểm tốt ở các category khác. Hãy dùng **non-compensatory gate**: một finding đã xác nhận thuộc nhóm cấm phát hành phải được xử lý theo policy dù tổng điểm vẫn cao.

## 17. Theo dõi xu hướng theo thời gian

Metric tốt để theo dõi nhóm không nhất thiết tốt để so sánh hai tool. Một nhóm có thể dùng trend nếu định nghĩa và scope ổn định:

- Findings mới theo category/severity.
- Findings được xác nhận TP/FP/inconclusive.
- Thời gian từ finding đến triage và remediation.
- Tỷ lệ issue quay lại sau refactor.
- Suppression mới và suppression hết hạn.
- Module/rule coverage.
- Run completion, timeout và cache validity.
- Median/p95 CI duration và peak memory.

### 17.1. Không đọc trend mà bỏ qua thay đổi cấu hình

Nếu số findings giảm 25% sau nâng version:

1. Code có thực sự thay đổi không?
2. Tool/rule version có đổi không?
3. Pattern ID hoặc grouping có đổi không?
4. Scope, exclusions, baseline, suppression có đổi không?
5. Model/library dependencies có đổi không?
6. Có timeout hoặc task skip mới không?

Nếu không lưu manifest, khó phân biệt cải thiện chất lượng code với thay đổi cách đo.

### 17.2. Baseline không phải nơi cất findings mãi mãi

Baseline giúp không chặn toàn bộ dự án cũ ngay khi bật analyzer. Nhưng cần:

- Chốt snapshot và fingerprint có thể kiểm tra.
- Phân biệt issue cũ với issue mới.
- Review issue cũ theo mức rủi ro.
- Không tự thêm finding mới vào baseline chỉ để build pass.
- Có owner và kế hoạch xử lý accepted risks.
- Rà soát baseline khi đổi tool/rule version.

Nếu baseline không được quản lý, số “new issues = 0” có thể chỉ có nghĩa mọi thứ đã được suppress hoặc hấp thụ vào baseline.

## 18. Những câu hỏi nên đặt khi demo một công cụ

Không chỉ yêu cầu vendor/demo team chạy một scan và xem dashboard. Hãy hỏi:

### Về khả năng phát hiện

- Rule nào phát hiện nullness, resource, taint, concurrency và API misuse?
- Có trace source-to-sink hoặc interprocedural path không?
- Có hỗ trợ framework và entry points của ứng dụng không?
- Có thể cung cấp model/annotation/stub cho thư viện nội bộ không?
- Rule nào không hỗ trợ hoặc chỉ heuristic?

### Về chất lượng findings

- Có thể xuất raw findings trước suppression/baseline không?
- Finding identity/grouping/dedup được định nghĩa ra sao?
- Có thể phân biệt confidence với severity không?
- Có trace và evidence để reviewer xác minh không?
- Làm sao gửi FP report và nhận bản sửa rule/model?

### Về độ đầy đủ

- Làm sao biết module/class/rule nào đã được quét?
- Timeout, unknown, unresolved dependency được báo thế nào?
- Cache key gồm những input nào?
- Incremental scan xử lý caller/consumer không đổi như thế nào?
- Có thể chạy full scan và so findings không?

### Về vận hành

- Plugin hỗ trợ những JDK/build tool versions nào?
- Report machine-readable ở định dạng nào?
- CI gate có thể fail theo pattern/severity/new issue không?
- Có thể pin version và tái tạo kết quả không?
- Tài nguyên, chi phí runner và thời gian review trung bình ra sao?

### Về governance

- Ai sở hữu model/rule custom?
- License và quyền sử dụng dữ liệu source/report thế nào?
- Quy trình nâng cấp, support và vulnerability disclosure ra sao?
- Dữ liệu có thể xuất/di chuyển nếu đổi công cụ không?

## 19. Mẫu báo cáo đánh giá công cụ

Một báo cáo có thể dùng mẫu sau:

```text
Evaluation ID:
Repository / commit:
Business and technical scope:
Mandatory requirements:

Tool:
Version / plugin / JDK:
Rule configuration:
Target scope / exclusions:
Models / dependencies:
Run completion:
Raw findings:
Grouping / dedup policy:
Baseline / suppressions:

Positive corpus:
    Supported cases:
    Detected:
    Missed:

Negative corpus:
    Cases:
    Incorrect alerts:

Human review sample:
    Sampling strategy:
    TP:
    FP:
    Inconclusive:
    Reviewers / adjudication:

Performance:
    Median / p95:
    CPU / memory:
    CI cost:

Coverage gaps:
Integration and governance:
Hard gates: PASS / FAIL / UNKNOWN
Trade-offs:
Decision and rationale:
Re-evaluation triggers:
```

Mẫu này khuyến khích kết luận dựa trên evidence và nêu rõ điều chưa biết. Nếu một metric không được tool cung cấp, ghi `NOT_REPORTED`, không điền 0.

## 20. Quy trình chọn công cụ từng bước

**Bước 1 — Xác định rủi ro cần giảm.** Liệt kê asset, dữ liệu, entry points, framework và loại lỗi ưu tiên.

**Bước 2 — Viết yêu cầu bắt buộc.** Ví dụ rule bảo mật cần có, module phải quét, báo cáo cần xuất, build/CI phải hỗ trợ.

**Bước 3 — Chọn corpus đại diện.** Dùng lỗi lịch sử, fixture positive, negative và boundary; bảo đảm có API/framework thật của dự án.

**Bước 4 — Cố định scope và cấu hình.** Pin commit, JDK, dependencies, analyzer/rules, target và budgets.

**Bước 5 — Chạy thử và lưu raw evidence.** Không chỉ chụp dashboard; giữ report, run status, manifest và log.

**Bước 6 — Review findings theo sampling plan.** Phân loại TP, FP, inconclusive và accepted risk; tránh lấy mẫu thiên lệch.

**Bước 7 — Đánh giá detection evidence.** So positive/negative corpus và historical bugs; không tuyên bố recall toàn cục nếu không có ground truth.

**Bước 8 — Đánh giá vận hành.** IDE, build, CI, thời gian, tài nguyên, triage effort, model maintenance và governance.

**Bước 9 — Áp hard gates.** Loại công cụ thiếu yêu cầu không thể bù bằng điểm performance hoặc dashboard.

**Bước 10 — So sánh trade-off.** Dùng scorecard có trọng số nếu hữu ích, nhưng báo điểm thành phần, sensitivity và Pareto alternatives.

**Bước 11 — Pilot trên dự án thật.** Chạy trong một khoảng thời gian đủ để đo adoption, false-positive burden và regression.

**Bước 12 — Quyết định và lập kế hoạch tái đánh giá.** Ghi lý do chọn, rủi ro chấp nhận, owner và trigger khi nâng JDK/tool/framework.

## 21. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| Chọn tool có ít findings nhất | Có thể thiếu scope/rules | So target, rule và completion trước |
| Chọn tool có nhiều findings nhất | Có thể nhiều FP/duplicates | Review mẫu và trace |
| So số issue mà không định nghĩa grouping | Unit khác nhau | Chuẩn hóa finding/issue/occurrence |
| Dùng findings/KLOC để xếp hạng chất lượng | KLOC không đo exposure/complexity | Dùng như trend trong scope ổn định |
| Lấy precision của severity cao đại diện mọi finding | Sampling bias | Stratified/random sample |
| Tuyên bố recall từ injected bugs | Fixture không đại diện mọi lỗi | Gọi đúng fixture detection rate |
| Cộng mọi chỉ số thành một score | Một chiều tốt bù được yêu cầu bắt buộc | Hard gates + scorecard |
| Không báo raw findings | Filter/baseline che kết quả | Lưu raw và visible reports |
| Gộp FP với accepted risk | Sai ý nghĩa thống kê và triage | Phân loại riêng |
| Không pin rule/tool version | Kết quả không tái tạo | Lưu manifest/version |
| Bỏ qua timeout/unknown | Report có thể thiếu | Completeness gate |
| Chỉ dùng một repository demo | Không đại diện framework/domain | Nhiều corpus và pilot thật |
| Không kiểm tra model | Sai sanitizer/nullness/alias có thể che lỗi | Model fixtures và version review |
| Để score trung bình che critical issue | Rủi ro bị pha loãng | Non-compensatory gate |

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao công cụ báo 38 findings không mặc nhiên tốt hơn công cụ báo 310 findings?

**Đáp án:** Scope, rule set, grouping, suppression, detector capability và false-positive rate có thể khác. Cần so cùng nhiệm vụ và xem bằng chứng.

**Câu 2.** Finding, issue và bug pattern có giống nhau không?

**Đáp án:** Không. Pattern là mẫu lỗi; finding là occurrence cụ thể; issue có thể nhóm nhiều findings theo nguyên nhân hoặc policy.

**Câu 3.** Vì sao phải ghi denominator khi báo findings/KLOC?

**Đáp án:** Cần biết chính xác KLOC thuộc scope nào, có generated/test code không và số findings được đếm theo đơn vị nào.

**Câu 4.** Severity và confidence khác nhau thế nào?

**Đáp án:** Severity mô tả hậu quả theo policy; confidence mô tả độ tin cậy của detector với finding. Severity cao không tự chứng minh finding đúng.

**Câu 5.** Một mẫu review có 51 TP và 9 FP. Precision là bao nhiêu?

**Đáp án:** `51 / (51 + 9) = 85%`, chỉ trong mẫu đã adjudicate và theo rubric đã dùng.

**Câu 6.** Vì sao không thể tính recall toàn repository chỉ từ số findings?

**Đáp án:** Không biết toàn bộ false negatives/lỗi chưa được phát hiện, nên thiếu ground truth làm mẫu số.

**Câu 7.** Phát hiện 19/20 injected bugs nên gọi là gì?

**Đáp án:** Tỷ lệ phát hiện trên bộ fixture là 95%, không phải recall toàn cục của công cụ.

**Câu 8.** Weighted score có thể che vấn đề gì?

**Đáp án:** Một yêu cầu bắt buộc bị thiếu có thể được bù bởi performance/integration điểm cao. Cần hard gates cho yêu cầu không thể bù.

**Câu 9.** Min-max normalization phụ thuộc điều gì?

**Đáp án:** Min/max của tập công cụ/population được so. Thêm một outlier có thể thay đổi điểm tương đối của các tool khác.

**Câu 10.** Tại sao số findings bằng nhau không chứng minh hai tool tìm cùng vấn đề?

**Đáp án:** Hai tập có thể chứa rule ID, class, method hoặc đường lỗi khác nhau; cần so identity và trace.

**Câu 11.** Collections.unmodifiableList và List.copyOf có cùng semantics alias không?

**Đáp án:** Không. Một cái là view trên source, cái kia là snapshot cấu trúc; cả hai vẫn không deep-copy phần tử.

**Câu 12.** Nếu tool không có rule cho framework source quan trọng, điểm performance cao có bù được không?

**Đáp án:** Không nếu đó là hard requirement. Phải loại hoặc bổ sung compensating control đã được xác minh.

**Câu 13.** Vì sao phải tách false positive khỏi accepted risk?

**Đáp án:** FP là finding sai; accepted risk là vấn đề/rủi ro được xác nhận nhưng tổ chức chấp nhận. Gộp chúng làm sai precision và backlog.

**Câu 14.** Một task exit code 0 nhưng module bị skipped có thể được coi là scan đầy đủ không?

**Đáp án:** Không. Phải kiểm tra target coverage và completion evidence.

**Câu 15.** Khi score thứ hạng thay đổi mạnh với thay đổi trọng số nhỏ, nên kết luận gì?

**Đáp án:** Quyết định không ổn định; cần báo trade-off và xem hard gates/Pareto alternatives thay vì khẳng định một tool tốt nhất.

**Câu 16.** Vì sao cần cả positive và negative corpus?

**Đáp án:** Positive kiểm tra khả năng phát hiện lỗi; negative kiểm tra cảnh báo sai trên code an toàn. Chỉ dùng positive không đo được FP burden.

**Câu 17.** Nếu tool có 0 finding sau khi tắt rule security, có thể báo security posture tốt hơn không?

**Đáp án:** Không. Rule đã bị tắt nên kết quả không phản ánh việc phát hiện security issues.

**Câu 18.** Metric nào nên dùng để so thời gian CI?

**Đáp án:** Cùng scope và điều kiện, đo nhiều lần rồi báo median/p95 hoặc độ biến thiên; tách compile, analysis, report và cache mode.

**Câu 19.** Vì sao một finding critical đã xác nhận không nên bị xóa bởi điểm tổng cao?

**Đáp án:** Điểm tổng có tính bù trừ; critical issue là điều kiện rủi ro riêng cần hard gate theo policy.

**Câu 20.** Khi một finding chưa đủ bằng chứng để phân loại, nên gán FP hay TP?

**Đáp án:** Inconclusive/unknown. Không ép kết luận khi chưa có witness hoặc phản chứng.

## Ghi nhớ

- **Tổng số cảnh báo và điểm tổng hợp không trực tiếp đo chất lượng**: trước tiên phải xác minh scope, rule, unit đếm, grouping và trạng thái hoàn tất.
- **Precision có thể đo trên mẫu đã adjudicate; recall cần ground truth** và thường chỉ có thể ước lượng trên corpus cụ thể, không nên tuyên bố recall toàn repository khi không biết FN.
- **Severity, confidence, exploitability, exposure và impact là các chiều khác nhau**; không dùng một điểm để thay tất cả.
- **Weighted score có thể che yêu cầu bắt buộc**; dùng hard gates trước, rồi mới so sánh trade-off bằng scorecard minh bạch hoặc Pareto frontier.
- **Đánh giá công cụ cần positive, negative, boundary corpus, raw findings, model/version evidence và pilot vận hành** trong IDE, build, CI.
- Một kết luận tốt luôn nêu **điều đã đo, phạm vi đã quét, điều chưa biết và lý do chọn**; không để con số đẹp thay cho bằng chứng.
