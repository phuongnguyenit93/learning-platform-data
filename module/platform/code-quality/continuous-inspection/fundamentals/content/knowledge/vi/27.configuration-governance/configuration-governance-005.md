# Đánh giá tác động khi thay analyzer hoặc hồ sơ chất lượng

Kết quả continuous inspection có thể thay đổi dù source code không đổi. Một phiên bản analyzer mới có thể sửa lỗi phát hiện, bổ sung rule, thay đổi cách phân tích cú pháp hoặc cải thiện mapping vị trí. Một Quality Profile mới có thể bật/tắt rule, đổi severity hoặc thay tham số. Nếu nhóm chỉ nhìn số finding trước và sau khi nâng cấp, họ có thể nhầm thay đổi của công cụ với thay đổi chất lượng mã.

Đánh giá tác động (impact assessment) là quá trình so sánh có kiểm soát để xác định thay đổi analyzer hoặc hồ sơ chất lượng ảnh hưởng thế nào đến finding, metric, thời gian chạy, tính tương thích và Quality Gate. Mục tiêu là hiểu nguyên nhân của chênh lệch, dự báo ảnh hưởng đến developer/PR và triển khai thay đổi có thể truy nguyên, kiểm soát và rollback.

Nguyên tắc quan trọng là so sánh hai cấu hình trên cùng một source revision và cùng điều kiện phân tích. Nếu commit, dependency, build output, exclusions hoặc baseline cũng thay đổi, kết quả sẽ trộn nhiều nguyên nhân và khó kết luận. Một đợt nâng cấp tốt cần ghi lại cả cấu hình cũ và mới, dữ liệu đầu vào, report, chênh lệch và quyết định phê duyệt.

## 1. Phân biệt analyzer và Quality Profile

Hai thành phần này có liên quan nhưng tác động theo những cách khác nhau.

**Analyzer** là engine hoặc bộ phân tích thực thi trên source/build artifacts. Nó có thể bao gồm parser, semantic engine, language plugin, rule implementation, dependency resolver và report exporter. Nâng analyzer có thể thay đổi khả năng hiểu ngôn ngữ, framework, bytecode, symbol, luồng dữ liệu, fingerprint hoặc cách xác định vị trí finding.

**Quality Profile** là tập rule được chọn và cấu hình để áp dụng cho một ngôn ngữ hoặc phạm vi dự án. Profile thường quyết định rule nào active, severity hoặc tham số nào được dùng và có thể chứa cấu hình kế thừa từ profile khác. Thay profile có thể làm số lượng và loại finding thay đổi dù engine vẫn giữ nguyên.

Các cấu hình khác cũng có thể ảnh hưởng kết quả:

- Exclusions/inclusions theo file, thư mục, test code hoặc generated code.
- Source roots, binaries, dependency classpath và module mapping.
- Branch/PR settings và cách xác định new code baseline.
- Scanner properties, report import settings và rule parameters.
- Quality Gate conditions và cách mapping severity.
- Suppressions, accepted issues và trạng thái finding đã lưu.

Khi điều tra kết quả thay đổi, phải xác định thành phần nào thực sự được sửa. Không gọi mọi thay đổi là “nâng scanner” nếu cùng lúc profile, exclusions và gate cũng thay đổi.

## 2. Vì sao cùng source có thể tạo kết quả khác?

Một analyzer mới có thể:

- Phát hiện thêm trường hợp trước đây parser hoặc rule chưa nhận diện.
- Ngừng báo một false positive do logic rule được sửa.
- Thay đổi cách hiểu type, annotation, generic, lambda hoặc framework API.
- Cải thiện data-flow/taint analysis và tìm thấy đường đi mới.
- Sửa lỗi mapping file, dòng, symbol hoặc module.
- Thay đổi fingerprint khiến finding cũ được nhận diện là finding mới hoặc updated.
- Thay đổi report schema hoặc metadata khiến bước import hoạt động khác.
- Tăng/giảm thời gian, bộ nhớ hoặc yêu cầu build metadata.

Một Quality Profile mới có thể:

- Bật rule mới hoặc tắt rule cũ.
- Thay severity của rule.
- Thay ngưỡng hoặc tham số rule.
- Thay kế thừa từ profile cha.
- Thay cấu hình theo ngôn ngữ hoặc module.
- Thay rule được áp dụng cho production/test/generated code.

Quality Gate cũng có thể cho kết quả khác nếu điều kiện hoặc baseline thay đổi, dù số finding không đổi. Vì vậy, cần tách “delta của analyzer”, “delta của profile”, “delta của metric/baseline” và “delta của gate”.

## 3. Phân loại các loại tác động cần đánh giá

Không nên chỉ so sánh tổng số finding. Hãy đánh giá nhiều chiều:

| Chiều tác động | Điều cần so sánh | Câu hỏi cần trả lời |
|---|---|---|
| Finding count | Tổng finding và unique finding theo module/rule/severity | Có tăng/giảm bất thường không? |
| Finding identity | New, unchanged, updated, absent, duplicate | Vấn đề mới hay fingerprint/mapping thay đổi? |
| Rule coverage | Rule active, inactive, added, removed | Phạm vi kiểm tra có thay đổi không? |
| Severity | Mức severity cũ/mới và mapping | Có finding nào bị nâng/hạ mức không? |
| Metric | Coverage, duplication, complexity, debt estimate | Định nghĩa hoặc mẫu số có đổi không? |
| Quality Gate | Điều kiện pass/fail và new-code scope | PR/release nào bị ảnh hưởng? |
| Accuracy | False positive, missed finding đã biết, precision mẫu | Chất lượng phát hiện tốt hơn hay chỉ nhiều hơn? |
| Compatibility | Language, framework, build, report schema | Có module nào không phân tích được? |
| Performance | Runtime, memory, report size | Pipeline có vượt thời gian hoặc tài nguyên không? |
| Developer workflow | Annotation, quick fix, rule links, IDE/PR behavior | Feedback có thay đổi hoặc gây nhiễu không? |

Một thay đổi chỉ được xem là cải thiện khi nhóm hiểu được cả lợi ích lẫn chi phí. Ví dụ, analyzer mới tìm thêm security finding có thể là cải thiện độ bao phủ, nhưng nếu nó làm mất mapping dòng hoặc tạo hàng nghìn false positive thì cần xử lý trước khi bật gate.

## 4. Thiết lập phép so sánh có kiểm soát

Để xác định nguyên nhân, hãy chạy cấu hình cũ và cấu hình mới trên cùng một commit.

### Cố định đầu vào

Ghi nhận và giữ ổn định:

- Repository và commit SHA.
- Branch/ref và baseline reference.
- Source files và generated sources.
- Build outputs, bytecode và dependency classpath nếu analyzer cần.
- JDK/runtime, OS/container và architecture.
- Build tool, plugin và dependency versions.
- Scanner properties, exclusions và source roots.
- Rule profile, rule parameters và Quality Gate version.
- Report format và importer version.

Nếu analyzer yêu cầu build, dùng cùng build artifact cho hai lần phân tích khi tương thích. Nếu phải build riêng do version analyzer hoặc plugin, ghi rõ sự khác biệt và kiểm tra output build có tương đương không.

### Tạo hai bộ kết quả

- **Run A:** analyzer/profile hiện tại (old configuration).
- **Run B:** analyzer/profile dự kiến (new configuration).

Mỗi run cần có ID riêng, timestamp, tool/profile version, commit SHA và raw report. Không ghi đè report A khi chạy B.

### Kiểm tra độ ổn định

Nếu có thể, chạy lặp lại cùng một cấu hình trên cùng commit để biết bản thân pipeline có kết quả ổn định không. Nếu cùng cấu hình nhưng finding thay đổi do nondeterminism, cache, dependency resolution hoặc report ordering, cần xử lý vấn đề đó trước khi diễn giải delta giữa A và B.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Chọn commit và baseline cố định] --> B[Chụp cấu hình A: analyzer/profile hiện tại]
    A --> C[Chụp cấu hình B: analyzer/profile đề xuất]
    B --> D[Chạy analysis A và lưu raw report]
    C --> E[Chạy analysis B và lưu raw report]
    D --> F[Chuẩn hóa finding và metric]
    E --> F
    F --> G[So sánh delta theo rule/module/severity]
    G --> H[Review mẫu finding mới, mất và thay đổi]
    H --> I[Đánh giá Quality Gate, hiệu năng và compatibility]
    I --> J[Phê duyệt, rollout hoặc rollback]
```

## 5. Lập hồ sơ thay đổi trước khi chạy

Một change record nên ghi:

| Trường | Nội dung |
|---|---|
| Change ID | Định danh yêu cầu thay đổi |
| Scope | Repository, module, ngôn ngữ và branch áp dụng |
| Current analyzer | Tên, version, plugin và runtime hiện tại |
| Proposed analyzer | Version/plugin/runtime dự kiến |
| Current profile | Profile ID/version và rule set hiện tại |
| Proposed profile | Profile ID/version và thay đổi rule/parameter |
| Source revision | Commit dùng để so sánh |
| Baseline | Reference/new-code definition |
| Expected benefit | Lý do nâng cấp hoặc thay profile |
| Known risks | Compatibility, finding delta, false positive, performance |
| Validation plan | PoC, test, report comparison và gate simulation |
| Rollback plan | Cách khôi phục version/profile/gate trước |
| Owners/approvers | Người đề xuất, reviewer và owner chất lượng |

Mẫu YAML minh họa:

```yaml
change:
  id: QCFG-2026-014
  scope: payment-service
  source_revision: "<commit-sha>"
  analyzer:
    current: "<current-version>"
    proposed: "<proposed-version>"
  quality_profile:
    current: "payments-java-v4"
    proposed: "payments-java-v5"
  expected_benefit:
    - "Cải thiện phát hiện luồng dữ liệu không tin cậy"
  validation:
    same_commit_comparison: true
    review_new_findings: true
    simulate_quality_gate: true
  rollback:
    previous_configuration: "<config-reference>"
```

Đây là cấu trúc nội bộ ví dụ, không phải schema bắt buộc của analyzer. Giá trị placeholder phải được thay bằng thông tin thực tế trong change record.

## 6. So sánh finding theo identity, không chỉ theo số lượng

Khi analyzer hoặc rule thay đổi, fingerprint có thể thay đổi. Một finding cũ có thể xuất hiện với ID mới; một finding mới có thể là vấn đề thực sự hoặc chỉ là mapping khác. Hãy chuẩn hóa kết quả trước khi tính delta.

Các trường nên dùng để đối chiếu:

- Repository/module và path tương đối.
- Rule ID gốc và rule family mapping.
- Symbol hoặc vùng mã.
- Native fingerprint và canonical identity nếu có.
- Message và related location.
- Commit, run ID và baseline state.
- Severity gốc và severity sau mapping.

Không dùng message text hoặc line number đơn lẻ để kết luận hai finding khác nhau. Ngược lại, cũng không gộp chỉ vì cùng file và cùng rule family nếu có hai occurrence độc lập.

### Phân loại delta

| Delta | Ý nghĩa | Cách xử lý |
|---|---|---|
| New | Chỉ xuất hiện trong cấu hình B | Review xem là phát hiện mới, rule mới hay thay đổi fingerprint |
| Resolved/Absent | Có ở A nhưng không còn ở B | Kiểm tra rule bị tắt, scope/exclusion thay đổi hay detector đã sửa false positive |
| Unchanged | Cùng vấn đề xuất hiện ở cả hai | Giữ liên kết identity và trạng thái |
| Updated | Finding còn nhưng severity, message, location hoặc evidence đổi | Review tác động và mapping |
| Split | Một finding cũ thành nhiều finding mới | Kiểm tra rule precision và các occurrence độc lập |
| Merged | Nhiều finding cũ thành một finding | Kiểm tra dedup; tránh che vấn đề độc lập |
| Not analyzed | Không có kết quả vì module/file không được phân tích | Đánh dấu thiếu dữ liệu, không xem là resolved |

`Absent` không đồng nghĩa với `Fixed`. Nếu rule bị tắt hoặc file bị loại khỏi scope, finding biến mất khỏi report nhưng vấn đề trong source vẫn còn. Phải giữ nguyên nhân biến mất trong delta report.

## 7. Phân tích thay đổi của Quality Profile

Thay profile thường tạo ra delta dễ dự đoán hơn nếu thay đổi rule được ghi rõ. Hãy tạo danh sách khác biệt giữa hai profile.

### Rule được bật mới

Đối với mỗi rule mới active:

- Rule kiểm tra điều kiện nào và vì sao được thêm?
- Có áp dụng cho production, test hay generated code?
- Rule có severity mặc định và tham số gì?
- Có finding mới trên code hiện tại không?
- Tỷ lệ false positive trên mẫu đại diện ra sao?
- Có remediation guidance và ví dụ đủ rõ không?
- Rule có cần bật ở chế độ theo dõi trước khi gate không?

### Rule bị tắt hoặc loại bỏ

Khi rule bị tắt, finding cũ có thể biến mất khỏi kết quả. Cần ghi lý do:

- Rule trùng chức năng với rule khác?
- Rule không còn được hỗ trợ?
- False positive quá cao?
- Rule không phù hợp framework hoặc codebase?
- Thay đổi chỉ áp dụng cho một phạm vi cụ thể?

Không xóa lịch sử finding hoặc coi việc tắt rule là remediation. Nếu rule được thay thế, lưu mapping tới rule mới và xác định các finding cũ cần xử lý tiếp.

### Severity hoặc parameter thay đổi

Severity tăng có thể làm Quality Gate fail dù số finding không đổi. Threshold thay đổi có thể làm một finding vượt ngưỡng hoặc không còn bị báo. Với mỗi thay đổi, cần mô phỏng kết quả trước khi áp dụng và xác định có cần thông báo tới owner.

### Profile inheritance

Nếu profile kế thừa profile cha, thay đổi ở profile cha có thể tác động nhiều dự án. Impact assessment cần tính cả profile con, module và ngôn ngữ đang dùng; không chỉ xem file cấu hình trực tiếp của một project.

## 8. Phân tích thay đổi của analyzer engine

Nâng analyzer có thể thay đổi cả cách rule hoạt động lẫn khả năng phân tích source. Ngoài release notes, cần kiểm tra trên codebase đại diện.

### Khả năng tương thích

- Phiên bản ngôn ngữ và syntax có được hỗ trợ không?
- JDK/compiler hoặc bytecode version có phù hợp không?
- Framework và annotation processor có được nhận diện đúng không?
- Source roots, test roots, generated code và multi-module có mapping đúng không?
- Analyzer có yêu cầu binaries hoặc dependency classpath khác trước không?
- Report schema/exporter có tương thích với importer và dashboard không?
- Có thay đổi API, plugin hoặc license không?

### Thay đổi logic phân tích

Một analyzer mới có thể thay đổi parser, symbol resolution, data-flow analysis, taint propagation, rule implementation hoặc suppression handling. Đọc release notes và migration notes để tìm các thay đổi có thể ảnh hưởng tới module quan trọng.

### Hiệu năng và tài nguyên

Đo thời gian wall-clock, CPU, memory, report size và tỷ lệ timeout trên cùng runner. Nếu thời gian tăng, phân tích theo module và rule để biết chi phí đến từ parser, semantic analysis, network hoặc report upload.

Không đánh giá hiệu năng bằng một lần chạy nếu runner có biến động lớn. Có thể dùng nhiều lần chạy trong cùng điều kiện và so sánh median/p95 phù hợp với quy mô pipeline.

## 9. Đánh giá tác động lên metric

Metric chỉ có thể so sánh khi định nghĩa, scope và mẫu số tương đương.

### Coverage

Coverage có thể thay đổi do:

- Instrumentation hoặc mapping source/class thay đổi.
- Test discovery hoặc test execution thay đổi.
- Generated/test code được đưa vào hoặc loại khỏi scope.
- Branch/line counter được tính khác.
- Report path hoặc import behavior thay đổi.

Nếu analyzer upgrade không thay đổi coverage producer nhưng dashboard coverage đổi, kiểm tra importer, scope và mapping trước khi kết luận test quality thay đổi. So sánh raw JaCoCo/LCOV report độc lập với giá trị sau import.

### Duplication

Duplication có thể đổi do tokenization, minimum block size, language parser, exclusions hoặc cách xử lý generated code. Ghi rõ định nghĩa và ngưỡng. Không coi duplication giảm là cải thiện nếu scanner mới đơn giản bỏ qua file hoặc thay đổi phạm vi.

### Complexity

Cyclomatic, cognitive hoặc metric khác có thể có cách tính riêng. Nếu analyzer thay cách đếm nhánh, lambda, exception hoặc construct ngôn ngữ, so sánh số trước/sau có thể không còn tương đương. Ghi version và metric definition bên cạnh snapshot.

### Technical debt estimate

Remediation effort hoặc debt ratio có thể đổi khi rule effort model, severity mapping hoặc active rule set thay đổi. Không diễn giải delta này thành nhóm đã tạo thêm hoặc trả bớt nợ nếu source không đổi.

## 10. Tách delta do công cụ khỏi delta do source code

Đây là nguyên tắc quan trọng nhất khi báo cáo tác động.

| Thí nghiệm | Source revision | Analyzer/profile | Mục đích |
|---|---|---|---|
| A | Commit cố định | Cấu hình hiện tại | Baseline so sánh |
| B | Cùng commit | Cấu hình đề xuất | Đo tác động của thay đổi cấu hình |
| C (nếu cần) | Commit mới | Cấu hình hiện tại | Đo tác động source độc lập |
| D (nếu cần) | Commit mới | Cấu hình đề xuất | Xem tương tác giữa source và cấu hình |

Không dùng A so với D để kết luận tác động analyzer vì cả source và cấu hình đều thay đổi. Nếu cần đánh giá tương tác, dùng cả bốn kết quả và mô tả rõ.

### Ví dụ

Giả sử:

- A: 120 finding trên commit `abc123` với analyzer 5.2/profile v4.
- B: 137 finding trên cùng commit `abc123` với analyzer 5.4/profile v4.
- C: 128 finding trên commit `def456` với analyzer 5.2/profile v4.
- D: 145 finding trên commit `def456` với analyzer 5.4/profile v4.

Chênh lệch A→B là tác động của analyzer trong điều kiện đã giữ cố định. Chênh lệch A→C là tác động của source theo cấu hình cũ. D giúp kiểm tra kết hợp. Các số liệu chỉ có ý nghĩa sau khi dedup và xác nhận scope/import đầy đủ.

## 11. Review finding mới và finding biến mất

Không thể review toàn bộ delta chỉ bằng tổng số. Cần phân nhóm và chọn mẫu theo rủi ro.

### Finding mới

Với finding mới trong B:

- Kiểm tra code path và evidence của rule.
- Xác định rule đã active ở A hay mới được bật.
- Xác định analyzer mới phát hiện hành vi mà bản cũ bỏ sót hay chỉ đổi mapping.
- Kiểm tra false positive bằng code context và test khi phù hợp.
- Xác định severity và tác động nghiệp vụ.
- Ghi owner và remediation guidance.

### Finding biến mất

Với finding có ở A nhưng không ở B:

- Rule có bị tắt hoặc thay đổi ID không?
- File có bị exclude hoặc không còn được phân tích không?
- Fingerprint có đổi khiến finding không match không?
- Rule có sửa false positive không?
- Parser/semantic analysis có mất khả năng hiểu module không?
- Finding có thực sự được sửa không? (trong phép so sánh cùng commit, source không đổi nên không thể là do remediation source).

### Mẫu review

Chọn mẫu theo:

- Rule mới có severity cao.
- Module quan trọng hoặc thường xuyên thay đổi.
- Finding có confidence thấp hoặc location bất thường.
- Finding biến mất không rõ lý do.
- Rule có số lượng delta lớn.
- Finding có thể ảnh hưởng Quality Gate.

Ghi kết quả review: confirmed improvement, expected new detection, false positive, mapping change, regression, unsupported module hoặc chưa kết luận.

## 12. Đánh giá tác động lên Quality Gate

Một thay đổi analyzer/profile có thể khiến nhiều PR chuyển từ pass sang fail. Trước khi áp dụng, hãy mô phỏng gate trên cùng tập commit.

Kiểm tra:

- Bao nhiêu PR/branch hiện tại sẽ fail theo điều kiện mới?
- Bao nhiêu failure đến từ finding mới có giá trị?
- Bao nhiêu đến từ severity mapping hoặc threshold change?
- Bao nhiêu do report thiếu, import lỗi hoặc module không được phân tích?
- New-code baseline có giữ nguyên không?
- Các exception/suppression hiện tại có còn hiệu lực và đúng scope không?
- Gate có phân biệt Failed, Error và Not evaluated không?

### Không tự động nới gate để che delta

Nếu gate fail sau khi nâng analyzer, cần xác định nguyên nhân trước. Có thể chọn rollout theo giai đoạn, cập nhật remediation plan hoặc điều chỉnh profile có lý do. Không nên tăng threshold hoặc reset baseline chỉ để khôi phục màu xanh mà không lưu quyết định.

### Shadow evaluation

Trong giai đoạn đầu, chạy cấu hình mới và hiển thị kết quả song song nhưng chưa dùng nó để chặn merge/release. Shadow mode giúp nhóm đánh giá false positive, volume và hiệu năng. Khi kết quả đã được xác minh, có thể chuyển sang advisory hoặc enforcement theo phạm vi.

## 13. Phân biệt lỗi cấu hình với regression của analyzer

Khi một module đột nhiên có ít finding hoặc không có report, không được kết luận analyzer mới tốt hơn. Kiểm tra:

- Module có còn nằm trong project scope không?
- Source roots và exclusions có thay đổi không?
- Build có tạo bytecode đúng không?
- Dependency classpath có đầy đủ không?
- Language plugin có được nạp không?
- Report exporter/importer có tương thích không?
- Scanner có kết thúc thành công hay timeout?
- Số file analyzed có tương đương không?

Một report rỗng do scanner không phân tích được phải là Error/Not evaluated. Không được xem nó là zero finding hoặc Quality Gate pass.

## 14. Rollout thay đổi theo giai đoạn

Thay đổi có tác động rộng nên được triển khai dần.

1. **Lab/PoC:** chạy trên repository hoặc module đại diện, cùng commit, lưu old/new reports.
2. **Shadow:** chạy cấu hình mới song song, chưa enforce gate.
3. **Pilot:** áp dụng cho một nhóm/module có owner và hỗ trợ remediation.
4. **Advisory:** hiển thị finding và gate result nhưng chưa chặn merge trong thời gian đã định.
5. **Enforcement:** bật gate theo phạm vi đã phê duyệt.
6. **Observe:** theo dõi finding delta, failure rate, false positive, runtime và feedback.
7. **Expand:** mở rộng sau khi đạt tiêu chí.

Không cần mọi thay đổi đều đi qua đủ mọi giai đoạn. Một bản vá nhỏ cho false positive có thể có quy trình rút gọn; thay analyzer major version hoặc thay profile tổ chức cần kiểm chứng rộng hơn.

## 15. Rollback và khôi phục kết quả

Trước khi triển khai, giữ được:

- Analyzer/plugin version cũ và cách pin lại.
- Profile cũ, rule parameters và exclusions.
- Quality Gate conditions/version.
- Report A và B, commit SHA, run metadata.
- Baseline reference và mapping finding.
- Hướng dẫn khôi phục importer hoặc report schema nếu cần.

Rollback có thể cần khi analyzer không tương thích build, report sai, runtime vượt giới hạn hoặc false positive tăng nghiêm trọng. Khi rollback, ghi rõ phạm vi và thời điểm; không xóa report của cấu hình mới vì chúng là bằng chứng để điều tra.

Nếu finding ID/fingerprint đã thay đổi, cần duy trì mapping hoặc alias để issue history không bị đứt. Không đóng hàng loạt finding mới chỉ vì quay về analyzer cũ.

## 16. Quản trị thay đổi analyzer và profile

Mỗi thay đổi nên có owner và quy trình review phù hợp với phạm vi tác động.

### Trách nhiệm gợi ý

| Vai trò | Trách nhiệm |
|---|---|
| Tool/platform owner | Theo dõi version, tương thích, rollout và rollback |
| Quality profile owner | Review rule, severity, parameters và exclusions |
| Module/service owner | Đánh giá finding mới và ảnh hưởng tới codebase |
| Security owner | Review thay đổi rule bảo mật và finding có rủi ro cao |
| CI/CD owner | Kiểm tra pipeline, permissions, runtime và artifact flow |
| Developer/reviewer | Xác minh finding mẫu, feedback và remediation guidance |

Với thay đổi profile cấp tổ chức, cần thông báo trước về rule mới, ngày hiệu lực, module bị ảnh hưởng và cách phản hồi false positive. Thay đổi có thể tác động nhiều nhóm nên không nên chỉ sửa cấu hình mà không ghi release note.

### Quản lý version cấu hình

Lưu cấu hình profile/gate trong version control hoặc hệ thống có audit/version history. Ghi:

- Version hoặc commit của cấu hình.
- Người thay đổi và reviewer.
- Rule add/remove/update.
- Parameter/severity change.
- Scope/exclusion change.
- Ngày hiệu lực và phạm vi rollout.
- Liên kết impact assessment và quyết định phê duyệt.

Nếu nền tảng lưu profile ngoài repository, cần có export/snapshot để tái tạo cấu hình đã chạy trong quá khứ.

## 17. Ví dụ đánh giá một lần nâng analyzer

Giả sử nhóm nâng Java analyzer từ phiên bản A lên B để cải thiện data-flow analysis. Profile không đổi và cả hai lần chạy dùng cùng commit.

Kết quả giả định:

| Chỉ số | Analyzer A | Analyzer B | Delta |
|---|---:|---:|---:|
| Files analyzed | 1.240 | 1.240 | 0 |
| Raw findings | 320 | 356 | +36 |
| Unique canonical findings | 287 | 309 | +22 |
| New security findings | — | 8 | Cần review |
| Findings absent | — | 14 | Cần xác định rule/mapping |
| Import errors | 0 | 0 | 0 |
| Median runtime | 6m 20s | 7m 05s | +45s |

Nhóm review 8 security findings mới:

- 5 finding có data-flow evidence mới và được xác nhận là phát hiện hữu ích.
- 2 finding là false positive do framework wrapper chưa được cấu hình.
- 1 finding trùng với cảnh báo từ scanner khác và được liên kết về canonical finding hiện có.

Nhóm review 14 finding absent:

- 9 finding biến mất do analyzer B sửa false positive.
- 3 finding có rule ID được thay thế và cần mapping.
- 2 finding không còn được phân tích do lỗi cấu hình module; đây là blocker cần sửa, không phải resolved.

Kết luận có thể là analyzer B cải thiện phát hiện security nhưng cần bổ sung framework configuration và mapping rule ID trước khi enforcement. Runtime tăng 45 giây vẫn nằm trong budget pipeline. Nhóm có thể chạy shadow thêm một chu kỳ rồi bật cho pilot.

Các số liệu trên chỉ là ví dụ minh họa, không phải kết quả thực tế của một sản phẩm.

## 18. Mẫu báo cáo impact assessment

Một báo cáo đủ để reviewer ra quyết định có thể gồm:

```text
Change: QCFG-2026-014
Scope: payment-service / Java production sources
Source revision: <commit-sha>

Current configuration:
- Analyzer: <old-version>
- Quality Profile: payments-java-v4
- Quality Gate: payments-gate-v3

Proposed configuration:
- Analyzer: <new-version>
- Quality Profile: payments-java-v4
- Quality Gate: payments-gate-v3

Validation:
- Same commit and build artifacts: PASS
- Import completeness: PASS
- Files analyzed: <old> -> <new>
- Findings: <old> -> <new>
- New/absent/updated findings reviewed: <summary>
- Metric comparability: <pass/limitations>
- Quality Gate simulation: <pass/fail summary>
- Runtime/memory: <old> -> <new>

Decision:
- Accepted benefits: <summary>
- Known limitations: <summary>
- Rollout: <shadow/pilot/advisory/enforcement>
- Owner and review date: <owner/date>
- Rollback reference: <config/version>
```

Các placeholder phải được thay bằng kết quả đo. Nếu một phép đo không thực hiện được, ghi `Not evaluated` và lý do thay vì bỏ trống hoặc suy đoán.

## 19. Những sai lầm thường gặp

1. **So sánh hai commit khác nhau:** trộn tác động source với tác động analyzer/profile.
2. **Chỉ so tổng finding:** bỏ qua rule, severity, identity và scope.
3. **Coi finding biến mất là đã sửa:** có thể do rule bị tắt, file bị exclude hoặc module không được phân tích.
4. **Bật profile mới ngay trên toàn tổ chức:** không có thời gian review false positive và hỗ trợ developer.
5. **Không lưu cấu hình cũ:** không thể tái tạo hoặc rollback.
6. **Thay analyzer, profile và gate cùng lúc:** không xác định được nguyên nhân của delta.
7. **Không kiểm tra report importer:** schema/path mapping thay đổi làm mất finding.
8. **So sánh metric khác định nghĩa:** diễn giải sai coverage, duplication, complexity hoặc debt ratio.
9. **Bỏ qua runtime và tài nguyên:** pipeline mới vượt giới hạn CI.
10. **Reset baseline sau nâng cấp:** biến finding mới thành legacy và che tác động.
11. **Không thông báo rule mới:** developer bị bất ngờ bởi nhiều PR fail.
12. **Không có rollback plan:** lỗi cấu hình ảnh hưởng toàn bộ pipeline.

## 20. Checklist trước khi thay analyzer hoặc Quality Profile

### Chuẩn bị

- [ ] Mục tiêu và phạm vi thay đổi được ghi rõ.
- [ ] Analyzer/plugin/profile/gate version hiện tại và đề xuất được lưu.
- [ ] Source revision và baseline dùng để so sánh được cố định.
- [ ] Build, dependency, exclusions và source mapping được giữ ổn định.
- [ ] Raw reports và cấu hình cũ được lưu để rollback.

### So sánh kết quả

- [ ] Cấu hình cũ và mới chạy trên cùng commit.
- [ ] Files/modules analyzed và import completeness được đối chiếu.
- [ ] Finding new/unchanged/updated/absent/merged/split được phân loại.
- [ ] Rule add/remove, severity và parameters được review.
- [ ] Finding mới và finding biến mất có mẫu được xác minh.
- [ ] Coverage, duplication, complexity và debt estimate có định nghĩa tương đương.
- [ ] Runtime, memory, report size và compatibility được đo.

### Gate và rollout

- [ ] Quality Gate được mô phỏng trên PR/branch đại diện.
- [ ] Failed, Error và Not evaluated được phân biệt.
- [ ] Baseline không bị reset để che finding.
- [ ] Có shadow/pilot/advisory khi thay đổi tác động rộng.
- [ ] Owner, approver, thông báo và thời điểm hiệu lực được xác định.
- [ ] Có rollback và mapping finding identity khi cần.

## 21. Nguyên tắc thực hành

- Tách thay đổi analyzer, Quality Profile, exclusions, baseline và Quality Gate để có thể quy nguyên nhân.
- So sánh cấu hình cũ/mới trên cùng source revision và điều kiện build tương đương.
- Lưu raw reports, version, rule metadata, commit và run ID của cả hai lần phân tích.
- Phân loại finding new, absent, updated, merged, split và not analyzed; không chỉ so tổng số.
- Review finding mới và finding biến mất theo rule, severity, module và bằng chứng.
- Xác minh metric có cùng định nghĩa, scope và mẫu số trước khi so sánh.
- Mô phỏng Quality Gate và dùng shadow rollout khi chưa đủ confidence.
- Không coi report thiếu hoặc module không được phân tích là zero finding.
- Version hóa profile/gate, ghi change record, owner, approval và rollback plan.
- Thông báo tác động và remediation guidance cho developer trước khi enforcement.

Đánh giá tác động giúp nhóm thay analyzer hoặc Quality Profile mà vẫn hiểu được vì sao kết quả thay đổi. Khi giữ cố định source revision, lưu cấu hình cũ/mới, phân tích delta theo rule và identity, xác minh metric, mô phỏng Quality Gate và rollout có kiểm soát, nhóm có thể tận dụng khả năng phát hiện mới mà không làm mất lịch sử hoặc tạo gián đoạn bất ngờ cho quy trình phát triển.
