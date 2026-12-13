# Giữ chính sách chất lượng đủ độc lập để có thể đổi công cụ

Continuous inspection thường gắn với một scanner, nền tảng quản lý issue và dịch vụ quality gate. Công cụ có thể thay đổi theo chi phí, ngôn ngữ được hỗ trợ, mô hình triển khai, khả năng tích hợp hoặc yêu cầu bảo mật. Nếu quy tắc, ngưỡng, ngoại lệ và quy trình review đều được viết trực tiếp theo cấu hình riêng của một sản phẩm, việc đổi công cụ sẽ trở thành một dự án chuyển đổi chính sách: nhóm phải diễn giải lại hàng trăm rule, dựng lại baseline và giải thích vì sao kết quả trước/sau không giống nhau.

Để có thể thay công cụ mà vẫn giữ được ý định kiểm soát chất lượng, hãy quản lý **chính sách chất lượng như một tài sản độc lập**. Chính sách mô tả điều tổ chức muốn bảo đảm, phạm vi áp dụng, tiêu chí chấp nhận, bằng chứng cần có và cách xử lý ngoại lệ. Mỗi scanner hoặc nền tảng CI có một lớp tích hợp chuyển chính sách đó thành cấu hình thực thi và chuyển kết quả riêng của công cụ về mô hình báo cáo chung.

Độc lập với công cụ không có nghĩa mọi scanner phải cho kết quả giống hệt nhau hoặc mọi rule đều có thể chuyển đổi tự động. Các công cụ có mô hình phát hiện, metric và mức độ hỗ trợ khác nhau. Thiết kế tốt làm rõ phần tương đương, phần chỉ tương tự và phần chưa có ánh xạ; từ đó nhóm có thể quyết định có chấp nhận khoảng trống hay cần bổ sung kiểm soát.

## 1. Chính sách và công cụ có hai vai trò khác nhau

Chính sách chất lượng định nghĩa mục tiêu và yêu cầu. Công cụ cung cấp cơ chế quan sát hoặc thực thi một phần yêu cầu đó.

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Chính sách (policy) | Tổ chức muốn bảo đảm điều gì? | Mã mới không đưa dữ liệu không tin cậy tới truy vấn mà thiếu kiểm soát phù hợp. |
| Kiểm soát (control) | Yêu cầu được diễn đạt thành tiêu chí nào? | Mọi đường dữ liệu liên quan phải có validation hoặc parameterization phù hợp với sink. |
| Rule | Công cụ có thể phát hiện phần nào của kiểm soát? | Rule phân tích luồng dữ liệu tới API truy vấn. |
| Quality profile | Nhóm rule và tham số nào được bật cho một phạm vi? | Profile Java cho production source. |
| Quality gate | Điều kiện nào khiến thay đổi được chấp nhận hoặc bị chặn? | Không có finding mới thuộc nhóm blocker; coverage mã mới đạt ngưỡng đã thống nhất. |
| Adapter/integration | Làm thế nào chuyển policy sang cấu hình và dữ liệu của công cụ? | Sinh cấu hình scanner, đọc report và chuẩn hóa finding. |

Nếu policy chỉ tồn tại dưới dạng quality profile trên một server, tổ chức dễ mất ý định gốc khi thay scanner. Tên rule có thể thay đổi, rule có thể bị gộp/tách và cách tính metric có thể khác. Vì vậy, hãy lưu yêu cầu ở cấp cao hơn tên rule hoặc menu cấu hình của sản phẩm.

## 2. Kiến trúc phân lớp để giảm phụ thuộc

Một mô hình tham khảo gồm bốn lớp:

~~~text
Chính sách chất lượng chuẩn
  - mục tiêu, phạm vi, mức chấp nhận
  - control ID, metric definition, gate condition
  - ngoại lệ, owner, thời hạn
              |
              v
      Lớp ánh xạ / Adapter
  - ánh xạ control sang rule và tham số
  - ánh xạ scope, profile và gate
  - chuyển đổi report và trạng thái
              |
       +------+------+
       |             |
       v             v
    Công cụ A      Công cụ B
    scanner        scanner
       |             |
       +------+------+
              |
              v
      Mô hình bằng chứng chuẩn
  - findings, metrics, coverage
  - revision, tool version, source IDs
  - trạng thái và giới hạn phát hiện
              |
              v
     Báo cáo và quyết định gate
~~~

Chính sách chuẩn là nơi con người xem xét và phê duyệt yêu cầu. Adapter chịu trách nhiệm cho khác biệt kỹ thuật của từng công cụ. Mô hình bằng chứng chuẩn cho phép báo cáo và quy trình downstream không phải hiểu mọi định dạng report riêng.

Không nhất thiết phải tự xây một hệ thống adapter lớn ngay từ đầu. Với một scanner, có thể bắt đầu bằng policy document có cấu trúc và file mapping nhỏ. Điều quan trọng là không để cấu hình vendor trở thành bản duy nhất thể hiện ý định chính sách.

### 2.1. Những gì nên nằm trong policy layer

- Mục tiêu chất lượng hoặc rủi ro cần kiểm soát.
- Control ID ổn định, không phụ thuộc rule ID của vendor.
- Phạm vi: ngôn ngữ, module, production/test, mã mới hoặc toàn branch.
- Điều kiện chấp nhận, ngưỡng và đơn vị đo.
- Mức độ nghiêm trọng, priority hoặc hành động khi vi phạm.
- Bằng chứng tối thiểu cần lưu.
- Quy trình review, owner và quyền phê duyệt.
- Cách quản lý false positive, accepted risk và expiry.
- Ngày hiệu lực, phiên bản và người phê duyệt policy.

### 2.2. Những gì nên nằm trong adapter

- Tên scanner, phiên bản và plugin.
- Rule ID cụ thể và tham số của công cụ.
- Cách cấu hình source/test scope và exclusions.
- Cách upload report hoặc chờ analysis.
- Cách đọc finding, metric, status và quality gate.
- Quy tắc chuyển loại severity hoặc trạng thái.
- Giới hạn đã biết và kiểm soát bù trừ.

Một adapter có thể chứa logic riêng của sản phẩm, nhưng cần liên kết từng cấu hình đó với control ID trong policy. Khi đổi công cụ, nhóm thay adapter và mapping; các control và quyết định chính sách vẫn có thể được giữ lại.

## 3. Thiết kế control ID ổn định

Tên rule của scanner không phải định danh tốt cho yêu cầu dài hạn. Một rule có thể đổi tên hoặc ID khi công cụ nâng phiên bản; một control có thể cần nhiều rule phối hợp để phát hiện.

Hãy tạo ID riêng cho từng yêu cầu, ví dụ:

- SEC-INPUT-001: kiểm soát dữ liệu không tin cậy trước khi đi tới sink nhạy cảm.
- REL-COVERAGE-001: yêu cầu coverage cho mã mới theo định nghĩa đã thống nhất.
- MAINT-COMPLEXITY-001: giới hạn độ phức tạp theo metric và ngưỡng của tổ chức.
- CI-SCOPE-001: bảo đảm production source và test source được phân loại đúng.

ID nên ổn định khi đổi scanner hoặc đổi cách triển khai. Nếu nội dung kiểm soát thay đổi đáng kể, tạo version hoặc control ID mới theo quy tắc quản trị; không tái sử dụng ID cũ cho một mục tiêu khác.

### 3.1. Mẫu mô tả một control

Một control nên có:

| Trường | Mục đích |
| --- | --- |
| Control ID | Định danh ổn định trong policy registry. |
| Tên và mục tiêu | Nêu rõ điều cần bảo đảm. |
| Rationale | Vì sao kiểm soát này cần thiết. |
| Scope | Module, ngôn ngữ, production/test, branch và loại code. |
| Requirement | Điều kiện phải đáp ứng, diễn đạt độc lập với vendor. |
| Measurement/evidence | Metric hoặc bằng chứng dùng để đánh giá. |
| Acceptance criteria | Ngưỡng hoặc quy tắc pass/fail. |
| Enforcement | Cảnh báo, yêu cầu review hoặc chặn quality gate. |
| Owner | Người/nhóm chịu trách nhiệm policy. |
| Exception process | Cách xin miễn trừ, phê duyệt và xem xét lại. |
| Version/effective date | Phiên bản và ngày bắt đầu áp dụng. |

Mô tả control cần đủ rõ để hai người triển khai độc lập có thể hiểu cùng một ý định. Tránh các câu chung chung như “mã phải sạch”, “coverage phải tốt” hoặc “không có lỗi nghiêm trọng” nếu chưa định nghĩa cách đo và phạm vi.

## 4. Tách policy khỏi cấu hình scanner bằng dữ liệu có cấu trúc

Chính sách có thể được lưu trong repository dưới dạng YAML, JSON hoặc một định dạng có schema. Định dạng không quan trọng bằng việc nó có version, validation và review.

Ví dụ policy chuẩn:

~~~yaml
policy:
  id: continuous-inspection
  version: 3
  effective_date: 2026-12-01

controls:
  - id: SEC-INPUT-001
    title: Kiểm soát dữ liệu không tin cậy tại sink
    scope:
      languages: [java]
      code: [production]
      branches: [pull-request, main]
    requirement:
      statement: >
        Đường dữ liệu không tin cậy tới sink nhạy cảm phải có
        kiểm soát phù hợp với ngữ cảnh sử dụng.
    enforcement:
      action: block-on-confirmed-high-risk
    evidence:
      required:
        - finding
        - rule-reference
        - revision
    owner: application-security

  - id: REL-COVERAGE-001
    title: Coverage của mã mới
    scope:
      code: [production-new-code]
    metric:
      name: line-coverage
      definition: covered-executable-lines / executable-lines
      unit: percent
    acceptance:
      operator: greater-than-or-equal
      value: 80
    owner: engineering-quality
~~~

Đây là ví dụ minh họa. Schema thực tế cần xác định kiểu dữ liệu, giá trị hợp lệ, cách xử lý field bắt buộc và cách biểu diễn điều kiện phức tạp. Một đoạn mô tả bằng ngôn ngữ tự nhiên vẫn cần review của con người; không nên giả định adapter có thể tự suy ra rule chính xác từ mọi câu văn.

### 4.1. Policy source of truth

Chọn một nơi có thẩm quyền để quản lý policy, thường là repository có version control và quy trình pull request. Thay đổi policy nên có:

- Người đề xuất và lý do.
- Review từ owner chuyên môn.
- Diff thể hiện control hoặc ngưỡng thay đổi.
- Validation schema và mapping.
- Ngày hiệu lực.
- Kế hoạch rollout tới các pipeline.

Nếu cùng một threshold được chỉnh trực tiếp trên scanner server mà không cập nhật policy repository, hai nguồn sẽ lệch nhau. Cần audit và định kỳ phát hiện drift giữa policy chuẩn với cấu hình đang chạy.

### 4.2. Không đưa mọi chi tiết vendor vào policy

Policy không nên chứa tên menu, API endpoint, tên file cấu hình riêng hoặc rule ID cụ thể như điều kiện duy nhất. Các chi tiết đó thuộc adapter mapping. Ngược lại, adapter không nên tự quyết định mục tiêu nghiệp vụ hoặc thay đổi ngưỡng mà không có phê duyệt policy.

## 5. Ánh xạ control sang rule của công cụ

Một control có thể được thực thi bởi một hoặc nhiều rule. Một rule cũng có thể hỗ trợ nhiều phần của một control. Vì vậy, mapping không phải lúc nào cũng là quan hệ một-một.

### 5.1. Trạng thái mapping

Nên phân loại mapping rõ ràng:

| Trạng thái | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| Exact | Rule và cấu hình đáp ứng cùng điều kiện chính của control. | Có thể dùng làm triển khai chính sau khi kiểm chứng. |
| Partial | Chỉ phát hiện một phần ngôn ngữ, framework hoặc đường đi. | Ghi giới hạn và xem có cần kiểm soát bù trừ không. |
| Approximate | Có liên quan nhưng khác semantics hoặc phạm vi. | Không coi kết quả là tương đương; cần review. |
| No equivalent | Công cụ không có rule/metric phù hợp. | Dùng kiểm soát khác hoặc ghi nhận gap. |
| Unsupported scope | Công cụ có rule nhưng không hỗ trợ ngôn ngữ, source hoặc branch cần thiết. | Không đánh dấu control đã được đáp ứng. |
| Pending validation | Mapping mới đề xuất, chưa có bằng chứng. | Không dùng làm enforcement bắt buộc trước khi xác minh. |

Không dùng một dấu tick “supported” chung cho mọi trường hợp. Báo cáo mapping cần thể hiện công cụ/version, rule ID, tham số, scope, trạng thái và bằng chứng kiểm chứng.

### 5.2. Mapping registry

Ví dụ:

~~~yaml
tool_mappings:
  - control_id: SEC-INPUT-001
    tool: scanner-a
    tool_version: "5.x"
    implementation:
      rules:
        - id: A-TAINT-17
          parameters:
            framework-model: approved-set
    coverage:
      status: partial
      limitations:
        - "Chưa mô hình hóa custom framework của module legacy."
      compensating_control:
        - "Review thủ công các sink trong package legacy."

  - control_id: SEC-INPUT-001
    tool: scanner-b
    tool_version: "2.x"
    implementation:
      rules:
        - id: B-DATAFLOW-04
    coverage:
      status: pending-validation
~~~

Đây là registry khái niệm, không phải định dạng chính thức của scanner. Mapping phải được kiểm chứng trên code mẫu và lưu kết quả. Khi nâng tool version, cần xem lại mapping vì rule behavior hoặc model framework có thể thay đổi.

### 5.3. Một control cần nhiều rule

Ví dụ, policy về quản lý secret có thể cần:

- Rule phát hiện literal có hình dạng credential.
- Secret scanning trên lịch sử hoặc diff.
- Kiểm tra cấu hình CI để tránh log biến nhạy cảm.
- Quy trình xác minh và rotation nếu phát hiện secret thật.

Một rule đơn lẻ không thể đại diện cho toàn bộ control. Hãy biểu diễn các thành phần cần thiết và điều kiện tổng hợp để control được coi là đáp ứng.

## 6. Giữ ngữ nghĩa metric khi đổi công cụ

Metric thường là nơi dễ tạo ra “tương đương giả”. Hai công cụ có thể cùng hiển thị coverage hoặc duplication nhưng dùng cách tính, mẫu số và source scope khác nhau.

### 6.1. Định nghĩa metric độc lập

Một metric chuẩn cần nêu:

- Tên và mục đích.
- Công thức.
- Đơn vị.
- Phạm vi source/module/branch.
- Cách xử lý generated code và exclusions.
- Mẫu số và điều kiện không có dữ liệu.
- Thời điểm lấy mẫu và revision.
- Tool-specific source metric được ánh xạ.

Ví dụ:

| Metric chuẩn | Định nghĩa cần giữ | Khác biệt cần kiểm tra |
| --- | --- | --- |
| Line coverage | Số dòng executable được thực thi chia cho tổng dòng executable trong scope. | Cách xác định executable line, generated source và filter. |
| Branch coverage | Số nhánh điều kiện được thực thi chia cho tổng nhánh được tính. | Cách compiler/coverage engine mô hình hóa switch, exception và expression. |
| Duplication | Tỷ lệ block hoặc dòng được xem là trùng trong scope. | Ngưỡng token/line, loại file, cách gộp block và denominator. |
| Cyclomatic complexity | Số đường đi độc lập theo định nghĩa của metric. | Cách tính điều kiện, switch, exception và cấu trúc ngôn ngữ. |
| Cognitive complexity | Ước lượng độ khó đọc/hiểu theo quy tắc của phương pháp cụ thể. | Quy tắc cộng điểm, nesting và cấu trúc được hỗ trợ. |

Nếu công cụ B không có cognitive complexity tương đương, không nên thay bằng cyclomatic complexity rồi giữ nguyên nhãn. Có thể hiển thị metric thay thế với tên riêng và ghi rõ policy control chưa được đo trực tiếp.

### 6.2. Đơn vị và mẫu số

Coverage 80% chỉ có ý nghĩa khi biết 80% của những gì. Nếu một tool loại generated source khỏi denominator nhưng tool khác tính cả generated source, con số không thể so trực tiếp.

Tương tự, duplication percentage có thể khác vì công cụ nhận diện block khác nhau. Khi chuyển công cụ, hãy giữ định nghĩa chuẩn và đánh giá xem metric mới có đủ gần để tiếp tục trend. Nếu không, đánh dấu một điểm chuyển đổi trong dashboard thay vì nối hai chuỗi số liệu như thể không có thay đổi.

### 6.3. Giữ cả metric gốc và metric chuẩn hóa

Nên lưu:

- canonical_metric_id: định danh metric theo policy.
- canonical_value: giá trị sau khi chuẩn hóa nếu có thể.
- native_metric_name: tên metric từ scanner.
- native_value: giá trị gốc.
- scope và denominator.
- tool_version và analysis_id.
- mapping_status và ghi chú giới hạn.

Giữ dữ liệu gốc giúp điều tra khi số chuẩn hóa có vẻ bất thường và cho phép tính lại khi định nghĩa canonical thay đổi.

## 7. Quality gate không nên bị khóa vào một giao diện

Quality gate là quyết định dựa trên policy và bằng chứng. Một số tổ chức để scanner server đánh giá gate; tổ chức khác tổng hợp kết quả từ nhiều nguồn trong CI. Dù chọn cách nào, điều kiện gate cần có định nghĩa độc lập và kết quả phải truy vết được.

### 7.1. Mô tả gate ở cấp policy

Một gate có thể chứa:

- Phạm vi áp dụng: PR, main, release hoặc toàn branch.
- Các control bắt buộc.
- Metric, công thức, ngưỡng và new-code definition.
- Severity/priority nào chặn merge hoặc phát hành.
- Quy tắc cho finding chưa triage.
- Quy tắc xử lý ngoại lệ đã phê duyệt.
- Hành vi khi thiếu dữ liệu hoặc scanner thất bại.

Không nên coi “scanner upload thành công” là gate pass. Gate chỉ có kết quả khi đủ bằng chứng và evaluator đã hoàn tất.

### 7.2. Gate trong scanner hay evaluator độc lập?

| Cách triển khai | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- |
| Gate của scanner | Tận dụng native issue state, metric và tích hợp sẵn. | Điều kiện có thể gắn chặt với semantics và cấu hình vendor. |
| Evaluator độc lập trong CI | Có thể tổng hợp nhiều scanner và áp dụng policy chung. | Phải chuẩn hóa dữ liệu, xử lý thiếu bằng chứng và duy trì evaluator. |
| Kết hợp | Dùng native gate cho tín hiệu chuyên sâu, evaluator kiểm tra policy liên công cụ. | Cần quy định nguồn quyết định cuối và tránh hai gate mâu thuẫn. |

Nếu dùng evaluator độc lập, nó phải fail closed đối với điều kiện bắt buộc khi bằng chứng cần thiết bị thiếu hoặc không xác minh được. Không nên tự coi “không có finding trong report rỗng” là đạt.

### 7.3. Phân biệt fail do policy và fail do hạ tầng

Kết quả pipeline nên phân biệt:

- Policy violation: có bằng chứng cho thấy điều kiện chất lượng không đạt.
- Analysis incomplete: scanner chưa phân tích đủ hoặc thiếu report.
- Infrastructure failure: runner, mạng hoặc dịch vụ ngoài gặp lỗi.
- Configuration error: scope, profile hoặc mapping không hợp lệ.
- Superseded/stale: kết quả thuộc revision cũ.

Các trạng thái này dẫn tới hành động khác nhau. Không gộp tất cả thành “quality fail” vì sẽ khiến nhóm xử lý sai nguyên nhân.

## 8. Chuẩn hóa finding mà không làm mất thông tin gốc

Khi đổi scanner, finding ID, severity và trạng thái có thể không giống nhau. Mô hình dữ liệu chung giúp báo cáo xuyên công cụ, nhưng không nên xóa nguồn gốc.

Một finding chuẩn có thể chứa:

~~~yaml
finding:
  canonical_id: CI-ISSUE-8842
  control_id: SEC-INPUT-001
  project: payment-service
  revision: commit-sha
  location:
    file: src/main/java/PaymentHandler.java
    symbol: PaymentHandler.submit
  classification:
    canonical_type: security
    severity: high
    priority: P1
    confidence: medium
  source:
    tool: scanner-a
    tool_version: 5.x
    native_rule_id: A-TAINT-17
    native_finding_id: A-ISSUE-42
  mapping:
    status: partial
    notes: "Custom framework path requires manual validation."
  lifecycle:
    status: open
    first_seen: 2026-12-01
    last_seen: 2026-12-13
~~~

Ví dụ chỉ minh họa cách tổ chức dữ liệu. canonical_id không nên được tạo bằng cách ghép tên file và dòng đơn thuần vì refactor có thể làm định danh thay đổi. Có thể dùng finding key của nguồn kết hợp rule, code context và fingerprint; khi đổi scanner, việc ghép finding cũ/mới cần quy tắc và review.

### 8.1. Giữ native fields

Luôn lưu rule ID, tool name/version, issue ID, severity gốc, vị trí và report reference của scanner. Canonical type hoặc severity là lớp diễn giải thêm, không thay thế dữ liệu gốc.

### 8.2. Không ép severity khác hệ thành cùng một con số

Một scanner có thể dùng Blocker/Critical/Major/Minor; scanner khác dùng Critical/High/Medium/Low hoặc thang CVSS cho vulnerability. Mapping cần nêu cách chuyển và giới hạn. Không mặc định Critical của công cụ này có cùng tiêu chí với Critical của công cụ kia.

Với security finding, giữ CVSS/vector hoặc advisory severity gốc nếu có, cùng context về exposure và exploitability. Priority nội bộ là quyết định riêng dựa trên risk assessment.

### 8.3. Finding không có ánh xạ

Nếu tool mới tạo một loại finding chưa có canonical category, đưa vào unmapped hoặc hàng đợi mapping. Không bỏ nó khỏi báo cáo và không tự gán vào loại gần giống nhất nếu có thể làm thay đổi quyết định.

## 9. Ngoại lệ và suppression cũng phải độc lập

Ngoại lệ thường bị khóa vào cách một scanner lưu issue status hoặc suppression annotation. Khi đổi công cụ, các quyết định false positive và accepted risk có thể bị mất nếu chỉ tồn tại trong hệ thống cũ.

Hãy duy trì exception registry độc lập với các trường:

- Exception ID và control/finding liên quan.
- Lý do, bằng chứng và phạm vi.
- Loại quyết định: false positive, accepted risk hoặc waiver.
- Owner và approver.
- Biện pháp giảm thiểu.
- Ngày phê duyệt, review date và expiry date.
- Điều kiện mở lại.
- Trạng thái áp dụng ở từng scanner/version.

Adapter có thể chuyển registry thành suppression hoặc issue state mà công cụ hỗ trợ. Nhưng quyết định gốc vẫn nằm trong registry và phải được kiểm tra khi migration.

### 9.1. Không chuyển suppression mù quáng

Suppression theo line number, file pattern hoặc rule ID có thể có semantics khác nhau giữa các công cụ. Khi di chuyển:

1. Đối chiếu finding và code context.
2. Xác minh ngoại lệ còn đúng với mã hiện tại.
3. Chuyển sang cơ chế tương ứng nếu có.
4. Giữ owner, approver và expiry.
5. Kiểm tra không làm suppression rộng hơn dự kiến.

Nếu không có cơ chế tương đương, lưu ngoại lệ trong registry và thực thi bằng bước kiểm tra riêng hoặc quy trình review. Không bỏ qua finding chỉ vì tool mới không hiểu trạng thái cũ.

## 10. Giữ policy cho source scope và pipeline

Chính sách độc lập cần định nghĩa rõ đối tượng được phân tích, nếu không mỗi scanner có thể đánh giá một phần mã khác nhau.

Policy nên quy định:

- Ngôn ngữ và phiên bản runtime/compiler.
- Production source, test source và generated source.
- Generated code nào vẫn phải phân tích.
- Vendor/third-party source có nằm trong scope không.
- Branch, PR, main và release scope.
- Binary/source mapping và coverage report yêu cầu.
- Exclusion được phép và quy trình phê duyệt.
- Điều kiện scan thành công và freshness của report.

Adapter chuyển các định nghĩa này thành source roots, test roots, binaries, report paths và exclusion syntax của từng scanner. Sau khi cấu hình, cần kiểm tra số file được phân tích và danh sách file bị loại để xác nhận mapping thực sự có hiệu lực.

Không dùng một pattern exclusion rộng chỉ để hai công cụ có số finding gần nhau. Mục tiêu là giữ đúng scope của policy; kết quả khác nhau cần được giải thích bằng evidence.

## 11. Quản trị policy như code

Policy là tài sản cần quản lý vòng đời giống mã nguồn.

### 11.1. Quy trình thay đổi

~~~text
Đề xuất control hoặc thay đổi ngưỡng
              |
              v
Review owner chuyên môn
              |
              v
Validate schema và policy rules
              |
              v
Kiểm tra mapping với scanner hiện tại
              |
              v
Chạy fixture/conformance tests
              |
              v
Phê duyệt và đặt effective date
              |
              v
Triển khai adapter/configuration
              |
              v
Theo dõi drift và kết quả thực tế
~~~

### 11.2. Versioning

Nên version riêng:

- Policy version.
- Control version khi requirement thay đổi.
- Adapter version.
- Scanner/analyzer version.
- Mapping registry version.
- Quality gate version.

Một analysis cần ghi nhận bộ version đã dùng. Khi finding hoặc metric thay đổi, nhóm có thể xác định nguyên nhân từ source, policy, adapter hay scanner.

### 11.3. Phân quyền

Policy owner quyết định mục tiêu và ngưỡng. Tool/platform owner quản lý adapter, runner và tích hợp. Module owner chịu trách nhiệm xử lý finding trong phạm vi. Security hoặc risk owner phê duyệt ngoại lệ theo chính sách. Tách vai trò giúp tránh việc thay đổi cấu hình kỹ thuật vô tình làm giảm yêu cầu chất lượng.

### 11.4. Phát hiện configuration drift

Định kỳ đối chiếu policy chuẩn với cấu hình đang hoạt động:

- Control bắt buộc có mapping nào chưa?
- Rule có bị tắt hoặc tham số bị đổi trực tiếp trên server không?
- Profile/gate có lệch version được phê duyệt không?
- Source scope và exclusions có bị mở rộng không?
- Exception hết hạn còn được áp dụng không?
- Scanner upgrade có làm mapping mất hiệu lực không?

Drift cần tạo báo cáo và owner xử lý; không chỉ ghi log mà không có hành động.

## 12. Kiểm thử policy và adapter

Không nên chỉ kiểm tra adapter bằng cách xem file cấu hình được sinh ra. Cần xác minh hành vi trên fixture đại diện.

### 12.1. Fixture cho từng control

Một control có thể có:

- Positive case: mã có vi phạm rõ ràng cần phát hiện.
- Negative case: mã an toàn không nên bị báo.
- Boundary case: tình huống ở ranh giới của rule hoặc threshold.
- Framework case: API/framework đặc thù của dự án.
- Scope case: file thuộc production/test/generated.
- Exception case: finding được miễn có điều kiện phải được xử lý đúng.

Kết quả của mỗi tool được so với expected behavior theo policy, không chỉ so tên rule.

### 12.2. Conformance test

Conformance test xác nhận adapter tuân thủ hợp đồng chung:

1. Đọc policy version hợp lệ.
2. Tạo hoặc kiểm tra cấu hình tool.
3. Chạy scanner trên fixture.
4. Đọc report và chuẩn hóa kết quả.
5. Kiểm tra finding được liên kết với control đúng.
6. Kiểm tra metric, scope, revision và tool version.
7. Đánh giá gate theo expected result.
8. Báo rõ control nào unsupported hoặc partial.

Khi nâng scanner hoặc adapter, chạy lại bộ test này trước khi đưa thay đổi vào pipeline bắt buộc.

### 12.3. Contract cho report

Chuẩn hóa dữ liệu cần có schema contract để bảo đảm các field quan trọng không bị mất. Ví dụ: project, revision, analysis ID, tool version, source rule ID, canonical control ID, native severity, normalized severity, location, status, metric scope và mapping status.

Nếu scanner không cung cấp một field, adapter cần biểu diễn là missing/unknown và nêu giới hạn; không tự điền giá trị giả định.

## 13. Quy trình đổi scanner có kiểm soát

Đổi công cụ là thay đổi cách quan sát và thực thi policy. Cần một giai đoạn migration có so sánh bằng chứng.

### Bước 1: Kiểm kê policy hiện tại

Thu thập control, rule, profile, gate, metric, source scope, exclusions, exceptions và integration. Ghi nhận owner, mục tiêu và mức bắt buộc của từng control.

### Bước 2: Tách ý định khỏi cấu hình vendor

Viết lại từng yêu cầu ở cấp policy. Ví dụ, thay vì “bật rule A-123”, mô tả hành vi cần ngăn chặn, phạm vi, bằng chứng và điều kiện gate.

### Bước 3: Lập mapping cho công cụ mới

Với từng control, ghi rule/metric tương ứng, tham số, tool version, scope, mapping status và gap. Xác định kiểm soát bù trừ cho phần chưa hỗ trợ.

### Bước 4: Chạy song song

Chạy scanner cũ và mới trên cùng revision, build, test evidence và source scope khi có thể. Lưu analysis ID và version để đối chiếu.

### Bước 5: Phân tích chênh lệch

Phân loại:

- Finding chỉ có ở tool cũ.
- Finding chỉ có ở tool mới.
- Finding tương ứng nhưng severity/type khác.
- Metric khác do công thức hoặc denominator.
- Control chưa được tool mới hỗ trợ.
- Scope hoặc cấu hình không tương đương.

Không kết luận tool mới tốt hơn chỉ vì tạo ít finding hơn. Kiểm tra false negative, false positive và độ bao phủ control.

### Bước 6: Điều chỉnh adapter và policy nếu cần

Sửa mapping hoặc bổ sung control/bằng chứng bù trừ. Chỉ thay đổi policy khi mục tiêu hoặc mức chấp nhận thực sự cần đổi và có owner phê duyệt; không hạ policy chỉ để khớp khả năng công cụ mới.

### Bước 7: Chuyển đổi theo giai đoạn

Có thể bắt đầu bằng báo cáo song song, sau đó dùng tool mới làm tín hiệu chính ở một số module hoặc repository. Theo dõi lỗi pipeline, độ đầy đủ dữ liệu, chất lượng finding và phản hồi của developer trước khi mở rộng.

### Bước 8: Chuyển gate và lưu lịch sử

Khi mapping đạt yêu cầu, chuyển required gate sang nguồn mới theo ngày hiệu lực. Lưu report cũ, policy version, mapping và baseline để giữ khả năng truy vết.

### Bước 9: Kết thúc công cụ cũ

Chỉ ngừng công cụ cũ khi control bắt buộc đã có cách thực thi được chấp nhận, exception đã được chuyển, báo cáo lịch sử được lưu và quy trình vận hành mới ổn định.

## 14. Dual-run và so sánh kết quả

Chạy song song hai công cụ là cách hữu ích để đánh giá khả năng thay thế, nhưng chỉ có giá trị khi đầu vào được kiểm soát.

### 14.1. Điều kiện so sánh

- Cùng commit SHA và branch.
- Cùng source/test scope hoặc có khác biệt được ghi nhận.
- Cùng build artifacts và coverage evidence nếu metric cần chúng.
- Policy version và control definitions giống nhau.
- Ghi riêng tool version, adapter version và mapping version.
- Cùng baseline khi phép so sánh phụ thuộc new code.

### 14.2. So sánh theo control, không chỉ theo tổng finding

Một bảng migration nên có:

| Control | Tool cũ | Tool mới | Kết luận |
| --- | --- | --- | --- |
| SEC-INPUT-001 | Exact, phát hiện positive fixture | Partial, thiếu custom framework | Cần bổ sung model hoặc kiểm soát bù trừ. |
| REL-COVERAGE-001 | 82%, denominator A | 79%, denominator B | Chưa so trực tiếp; chuẩn hóa scope và công thức. |
| MAINT-COMPLEXITY-001 | Có metric cognitive | Chỉ có cyclomatic | Không tương đương; giữ hai metric riêng hoặc bổ sung công cụ. |

Các số trong bảng chỉ minh họa. Kết luận cần dựa trên fixture, report và định nghĩa metric thực tế.

### 14.3. Tiêu chí chấp nhận chuyển đổi

Trước khi chuyển gate, nhóm nên xác nhận:

- Tất cả control bắt buộc có mapping đã được kiểm chứng hoặc gap được phê duyệt.
- Không mất source scope quan trọng.
- Positive/negative fixtures cho kết quả phù hợp.
- Metric quan trọng có định nghĩa và denominator rõ.
- Finding có thể truy ngược tới tool, rule và revision.
- Exception và suppression được chuyển an toàn.
- Pipeline có thể xử lý missing report, timeout và scanner failure.
- Owner biết cách triage trên công cụ mới.
- Rollback path và thời điểm chuyển đổi được ghi lại.

## 15. Khi công cụ không có tính năng tương đương

Không phải control nào cũng có thể chuyển một-một. Khi thiếu tính năng, có một số lựa chọn:

1. Dùng rule gần nhất nhưng đánh dấu partial/approximate và ghi rõ giới hạn.
2. Kết hợp nhiều scanner hoặc một bước kiểm tra chuyên biệt.
3. Bổ sung test, review hoặc kiểm soát vận hành để bù phần thiếu.
4. Giữ một công cụ chuyên biệt cho control mà nền tảng chính không hỗ trợ.
5. Đề xuất thay đổi policy nếu mục tiêu đã lỗi thời, có đánh giá rủi ro và phê duyệt.

Không nên:

- Gán một rule không liên quan thành exact mapping.
- Xóa control vì tool mới không hỗ trợ.
- Hạ threshold chỉ để gate pass.
- Coi report rỗng là bằng chứng không có issue.
- Ẩn gap khỏi dashboard.

### 15.1. Lowest common denominator

Nếu policy chỉ giữ những gì mọi công cụ đều hỗ trợ, tổ chức có thể mất các kiểm soát quan trọng mà một scanner chuyên sâu từng cung cấp. Độc lập với vendor không có nghĩa làm nghèo policy xuống mức tối thiểu chung.

Hãy giữ requirement theo mức rủi ro và mục tiêu thực tế. Công cụ không hỗ trợ cần được đánh dấu gap và có biện pháp bù trừ hoặc quyết định chấp nhận rõ ràng.

### 15.2. Native capabilities có giá trị riêng

Một scanner có thể có rule chuyên sâu cho framework hoặc ngôn ngữ cụ thể. Có thể tiếp tục dùng native capability đó như phần mở rộng của adapter, miễn là nó liên kết với policy và được quản lý version. Không cần loại bỏ tính năng tốt chỉ để mọi thứ có vẻ vendor-neutral.

## 16. Ví dụ: đổi scanner nhưng giữ nguyên yêu cầu coverage

Policy yêu cầu line coverage của production new code đạt ít nhất 80%. Tool A và Tool B đều xuất report XML nhưng có khác biệt về cách xác định executable lines và xử lý generated source.

Quy trình:

1. Ghi canonical metric line-coverage-new-code với công thức và source scope.
2. Xác định rõ production source, test source và generated production source.
3. Cấu hình adapter Tool A và Tool B để dùng cùng phạm vi khi có thể.
4. Chạy cùng test suite trên cùng commit.
5. So sánh denominator, covered lines và danh sách exclusions.
6. Nếu công thức khác, xác định phần chênh lệch và đánh dấu mapping partial.
7. Chỉ chuyển gate khi metric mới được chấp nhận hoặc có điều kiện chuyển đổi đã phê duyệt.

Nếu Tool B cho 76% còn Tool A cho 82%, không thể kết luận code coverage giảm 6 điểm nếu denominator khác nhau. Hãy so số dòng executable và covered lines trước khi diễn giải.

## 17. Ví dụ: đổi scanner nhưng giữ nguyên yêu cầu security

Policy yêu cầu dữ liệu không tin cậy không được tới SQL sink nếu thiếu parameterization hoặc biện pháp phù hợp. Tool A có taint analysis model cho framework hiện tại; Tool B chỉ có rule nhận diện một số API chuẩn.

Mapping của Tool B được đánh dấu partial vì chưa hiểu custom repository abstraction. Nhóm có thể:

- Bổ sung model hoặc rule tùy chỉnh nếu công cụ hỗ trợ.
- Thêm fixture cho custom abstraction.
- Dùng review hoặc test bảo mật có mục tiêu cho các đường gọi chưa được scanner bao phủ.
- Giữ lại tool chuyên biệt nếu control có rủi ro cao và không có biện pháp bù trừ đủ tin cậy.

Không nên đánh dấu control exact chỉ vì Tool B không phát hiện finding trên repository. Không có cảnh báo không đồng nghĩa mọi đường dữ liệu đã được phân tích.

## 18. Những sai lầm thường gặp

**Lấy quality profile làm policy duy nhất:** profile chứa rule và cấu hình của một sản phẩm, không mô tả đầy đủ mục tiêu và quy trình của tổ chức. Lưu control ở một policy registry độc lập.

**Chỉ đổi rule ID trong file cấu hình:** hai rule có tên gần nhau có thể khác logic và phạm vi. Kiểm tra semantics bằng fixture.

**Ép mọi metric về cùng tên:** coverage, duplication và complexity có thể có công thức khác. Giữ định nghĩa, denominator và native value.

**Dùng lowest common denominator:** có thể bỏ mất kiểm soát quan trọng. Giữ policy theo rủi ro và quản lý gap.

**Ghi đè native finding data:** làm mất khả năng truy ngược. Lưu cả canonical fields và source fields.

**Chuyển suppression mà không review:** ngoại lệ cũ có thể rộng hoặc không còn đúng với code mới. Đối chiếu finding identity, scope và expiry.

**Để gate nằm rải rác trong nhiều pipeline:** ngưỡng và cách xử lý có thể lệch nhau. Quản lý gate condition như policy và kiểm tra drift.

**Thay scanner mà không chạy song song:** nhóm không biết finding hoặc metric nào bị mất. Dual-run trên cùng revision và evidence.

**Coi tool mới ít finding hơn là tốt hơn:** có thể do scope hẹp hoặc rule coverage yếu. Kiểm tra positive/negative fixtures và control mapping.

**Không lưu version:** khó giải thích kết quả lịch sử. Gắn policy, adapter, scanner, profile và mapping version vào mỗi analysis.

**Không có owner cho gap:** control unsupported tồn tại nhưng không ai xử lý. Gán owner, deadline và biện pháp bù trừ.

## 19. Checklist giữ chính sách độc lập với công cụ

- [ ] Có policy source of truth được quản lý bằng version control.
- [ ] Mỗi yêu cầu quan trọng có control ID ổn định, không dùng vendor rule ID làm định danh.
- [ ] Control mô tả mục tiêu, rationale, scope, acceptance criteria và evidence.
- [ ] Policy tách khỏi adapter, scanner configuration và API details.
- [ ] Mỗi mapping ghi tool/version, rule ID, tham số, scope và trạng thái exact/partial/approximate/no equivalent.
- [ ] Không đánh dấu control đã đáp ứng khi mapping chưa được kiểm chứng.
- [ ] Metric có công thức, đơn vị, denominator, scope và xử lý exclusions.
- [ ] Giữ native findings/metrics cùng canonical fields để truy vết.
- [ ] Severity, priority và risk được phân biệt.
- [ ] Quality gate có định nghĩa độc lập và quy tắc khi thiếu evidence.
- [ ] Exception registry giữ owner, approver, mitigation, review date và expiry.
- [ ] Source scope và branch scope được định nghĩa trong policy.
- [ ] Adapter có conformance tests và fixture positive/negative/boundary.
- [ ] Policy, control, adapter, mapping, scanner và profile có version.
- [ ] Có kiểm tra configuration drift giữa policy và công cụ đang chạy.
- [ ] Migration chạy song song trên cùng revision và evidence khi có thể.
- [ ] Chênh lệch được phân loại theo control, finding, metric và scope.
- [ ] Gap được gán owner và có kiểm soát bù trừ hoặc quyết định phê duyệt.
- [ ] Có tiêu chí chấp nhận, rollback path và kế hoạch ngừng công cụ cũ.

Giữ chính sách chất lượng độc lập với công cụ giúp tổ chức thay scanner mà không đánh mất mục tiêu kiểm soát, lịch sử quyết định và trách nhiệm xử lý. Policy định nghĩa điều cần bảo đảm; adapter chuyển policy thành cách thực thi của từng công cụ; mô hình bằng chứng chung giúp so sánh và báo cáo. Khi mapping, metric, ngoại lệ và gap đều có version cùng owner, việc đổi công cụ trở thành một thay đổi kỹ thuật có thể kiểm chứng thay vì phải xây lại chính sách từ đầu.
