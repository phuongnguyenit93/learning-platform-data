# Label accuracy: đo độ chính xác của nhãn phân loại và chất lượng kiểm soát dữ liệu

## 1. Label accuracy là gì và vì sao quan trọng?

**Label accuracy** là mức độ **nhãn phân loại dữ liệu được gán khớp với nhãn tham chiếu đã được thẩm định**, theo một taxonomy, mục đích đánh giá, đơn vị quan sát và thời điểm cụ thể. Nhãn có thể thể hiện **độ nhạy bảo mật** (Public, Internal, Confidential, Restricted), **loại dữ liệu** (thông tin liên hệ, tài chính, bí mật xác thực, sức khỏe), **ràng buộc xử lý** (giữ lại theo lịch, hạn chế chia sẻ, cần redaction) hoặc một bộ nhãn kết hợp. Độ chính xác không có nghĩa chỉ là “hệ thống đã gắn nhãn” mà là **nhãn gắn đúng đối tượng, đúng ý nghĩa và đủ cập nhật để dẫn tới kiểm soát phù hợp**.

Trong chương **Metrics** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, label accuracy là thước đo nối **kiểm kê, phân loại, nhãn nhạy cảm, giới hạn thu thập và chia sẻ, masking, retention, deletion, log/copy/test-data protection**. Một nhãn sai có thể khiến **dữ liệu Restricted bị chuyển ra ngoài**, nhưng cũng có thể khiến **tài liệu Public bị chặn không cần thiết**, tạo nhiều manual exceptions và làm yếu lòng tin vào hệ thống. Mục tiêu học tập là biết **đo đúng chất lượng nhãn, xác định loại sai lầm và dùng kết quả để cải thiện data controls**.

**Ví dụ:** một cột customer_note chứa số điện thoại, email, nội dung khiếu nại và đôi khi có secret. Hệ thống tự động gắn nhãn Internal dựa trên schema name; reviewer xác định nhiều giá trị đáng được phân loại Confidential hoặc Restricted theo chính sách. Độ bao phủ gắn nhãn vẫn có thể **100%**, nhưng **độ chính xác đối với dữ liệu nhạy cảm thấp**. Ngược lại, nếu mọi file đều bị gắn Restricted để “an toàn”, kiểm soát có thể quá nghiêm và làm người dùng tìm cách bypass. Cả hai đều là vấn đề về label quality.

> **Nguyên tắc:** Một con số “Accuracy = 98%” chưa đủ đánh giá bảo vệ dữ liệu nếu **mẫu có rất ít dữ liệu Restricted, ground truth không đáng tin, số lượng chưa được gắn nhãn bị loại khỏi mẫu hoặc những lỗi hạ nhãn gây hậu quả lớn bị che trong trung bình**. Phải đo **coverage, per-class precision/recall, underclassification, overclassification, uncertainty và downstream control effectiveness** bên cạnh accuracy.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định **đơn vị gắn nhãn, taxonomy, policy version và evaluation scope**.
2. Phân biệt **label coverage, label accuracy, label confidence, label completeness và business impact**.
3. Xây **ground truth/annotation guideline, reviewer adjudication và lịch đánh giá**.
4. Tính **confusion matrix, precision, recall, F1, sensitivity, specificity, macro/micro metrics**.
5. Phân tích **underclassification, overclassification, hierarchical/multi-label disagreements** và trọng số rủi ro.
6. Thiết kế **sampling, confidence interval, sample-size threshold và calibration** không gây lệch kết luận.
7. Đánh giá nhãn ở **field, record, document, file đính kèm, log, bản sao, dataset test và AI-derived output**.
8. Theo dõi **model/policy drift, reviewer disagreement, inheritance/propagation và downstream policy failures**.
9. Xây **SQL, Java/Spring Boot, YAML, JSON, Mermaid, Gherkin và dashboard metrics** minh họa.
10. Thực hành **case study, test matrix, incident runbook, bài tập và checklist**.

## 2. Các loại nhãn phải phân biệt

Một hệ có thể lưu nhiều lớp nhãn. Sai lầm phổ biến là xem chúng như một scalar duy nhất hoặc trộn hai taxonomy khác ý nghĩa.

| Nhóm nhãn | Ví dụ | Ý nghĩa | Cách đánh giá |
| --- | --- | --- | --- |
| **Mức độ nhạy cảm** | Public, Internal, Confidential, Restricted. | Tầng bảo vệ hoặc risk tier theo policy. | Exact match, under-/overclassification, per-tier recall. |
| **Loại dữ liệu** | EMAIL, PHONE, FINANCIAL, CREDENTIAL, HEALTH. | Content classes có thể đồng tồn tại. | Multilabel precision/recall, missing sensitive categories. |
| **Phạm vi sử dụng** | Support-only, Billing-only, Approved research. | Mục đích và điều kiện xử lý. | Purpose alignment/verified contract, không chỉ semantic content. |
| **Quy định chia sẻ** | Internal-only, Approved vendor, No external export. | Quyền recipient và egress. | Policy decision/conformance tests theo workflow. |
| **Retention/hold** | 30-day operational, case hold, archive restricted. | Lịch giữ và hạn dùng. | Correct policy association và state/expiry validation. |
| **Nguồn gốc/chất lượng** | Human-reviewed, auto-inferred, inherited, unknown. | Nguồn suy ra nhãn và confidence. | Label provenance, review currency và consistency. |
| **Dữ liệu dẫn xuất** | Anonymized-reviewed, pseudonymous, synthetic-test. | Phương pháp biến đổi và rủi ro còn lại. | Linkability/transform evidence, không chỉ text classification. |

**Confidential** không đồng nghĩa **PII**: có thể là thuật toán bí mật, còn một email công khai theo ngữ cảnh vẫn có thể cần kiểm soát truy cập. **PII** không đồng nghĩa **được phép chia sẻ tới vendor cụ thể**: chính sách còn xét purpose, authorization và recipient. Label accuracy là một thành phần quan trọng, **không thay policy decision**.

### Cùng một object có nhiều nhãn

Ví dụ một support ticket có:

~~~text
sensitivity_tier = Confidential
data_categories = [CONTACT_EMAIL, SUPPORT_NOTE]
purpose_scope = CUSTOMER_SUPPORT
sharing_constraint = APPROVED_SUPPORT_PROCESSOR_ONLY
retention_policy_ref = SUPPORT_CASE_SCHEDULE
label_provenance = HUMAN_REVIEWED_WITH_MODEL_ASSIST
~~~

Nếu xuất hiện API key trong note thì **data_categories** phải thêm SECRET và sensitivity có thể cần tăng theo policy. Không đánh giá toàn bộ vector nhãn bằng phép **string equality** duy nhất; mỗi dimension có rubric riêng.

## 3. Đơn vị đánh giá: cột, giá trị, record, file hay dataset?

Label accuracy chỉ có nghĩa khi biết đối tượng được gắn nhãn. Một **field schema** có thể mang nhãn **Confidential**, trong khi một số giá trị cụ thể thuộc lớp Restricted. Một file tổng hợp có thể mang nhãn theo nội dung, bao gồm cả **hidden sheet, image metadata hoặc nested attachment**.

| Granularity | Ví dụ đối tượng | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Source/asset** | customer_database, support_bucket. | Dễ inventory và owner routing. | Không thấy cột/giá trị nhạy cảm khác nhau. |
| **Dataset/table** | orders, tickets. | Hữu ích cho policy tài sản. | Một table chứa nhiều sensitivity levels. |
| **Field/column/path** | customer.email, ticket.metadata.note. | Gắn field-level sharing/masking. | Free text có giá trị biến thiên theo record. |
| **Cell/value instance** | Một giá trị ticket_note. | Đánh giá content classifier chính xác. | Chi phí sample lớn, privacy khi review cao. |
| **Record/entity** | Một booking với các fields. | Đánh giá policy xử lý cả entity. | Cần quy tắc tổng hợp các field labels. |
| **Document/file** | PDF, spreadsheet, image, audio. | Đúng đối tượng của DLP/sharing. | Hidden/OCR/metadata và attachments cần inspection. |
| **Message/event/log entry** | API payload, queue message, diagnostic line. | Đúng boundary egress/retention. | Có thể bị truncate/encoded và chứa nested objects. |
| **Derived artifact** | AI summary, embedding, aggregate. | Kiểm soát onward processing. | Nhãn source không tự cho biết output còn nhạy cảm thế nào. |

### Không chọn sample chỉ ở nơi đã có label

Nếu data catalog liệt kê 100.000 columns, chỉ 40.000 columns có nhãn, đo accuracy trên 40.000 rồi báo “97% fields correctly labeled” dễ làm người đọc tưởng toàn bộ dữ liệu đã được bảo vệ. Phải báo **label coverage** trên 100.000, còn **accuracy** chỉ trên subset có ground truth và nói rõ sampling frame.

### Schema-level và value-level accuracy khác nhau

Một cột có tên **free_text_note** có thể được gắn Confidential ở schema; model nhận biết SECRET trong 0,5% các giá trị. **Schema accuracy** phản ánh default tier/constraints; **value-level sensitive-content recall** phản ánh detector phát hiện bất thường. Chúng không thay thế nhau, cần giữ cả hai.

## 4. Label coverage khác label accuracy và label quality

| Metric | Câu hỏi | Không chứng minh |
| --- | --- | --- |
| **Label coverage** | Bao nhiêu đối tượng trong scope có nhãn hợp lệ? | Nhãn đó đúng. |
| **Exact-match accuracy** | Trong các ví dụ có ground truth, bao nhiêu nhãn khớp? | Error severity hoặc recall hiếm Restricted. |
| **Per-class precision** | Trong các dự đoán lớp X, bao nhiêu đúng? | Có bỏ sót bao nhiêu X thật. |
| **Per-class recall** | Trong các trường hợp thật thuộc X, hệ bắt được bao nhiêu? | Dự đoán X có gây nhiều false alarms không. |
| **F1** | Cân bằng harmonic precision và recall cho lớp. | Hậu quả của FN/FP bằng nhau hoặc confidence. |
| **Underclassification rate** | Bao nhiêu đối tượng cần nhãn cao hơn nhưng bị hạ? | Mọi downstream transfer bị lộ. |
| **Overclassification rate** | Bao nhiêu đối tượng bị gắn nhãn cao quá mức? | Mọi business workflow bị block. |
| **Label freshness** | Bao nhiêu nhãn còn hợp lệ theo version/review window? | Nội dung không đổi, policy cũ vẫn đúng. |
| **Provenance assurance** | Nhãn có nguồn/evidence/reviewer? | Nhãn đúng 100% nếu người review sai. |
| **Control conformance** | Nhãn dẫn đến access/masking/DLP/retention đúng? | Nhãn content đúng nếu PEP sai. |

### Các mẫu số điển hình

~~~text
label_coverage =
  eligible_objects_with_current_valid_label
  / discovered_eligible_objects

exact_match_accuracy_on_labeled_reference_sample =
  sampled_items_with_prediction_equal_adjudicated_reference
  / sampled_items_with_conclusive_reference_and_prediction

underclassification_rate_on_reference_sample =
  items_with_predicted_tier_lower_than_reference_tier
  / items_with_conclusive_reference_and_prediction

reference_sensitive_recall =
  sampled_sensitive_items_correctly_detected_by_selected_binary_rule
  / sampled_sensitive_items_under_the_rule_reference

label_freshness =
  current_assigned_labels_within_approved_review_window
  / current_assigned_labels_in_scope
~~~

**Không có mẫu số** hoặc ground truth không đủ thì báo **NO_DATA/INSUFFICIENT_REFERENCE**, không ép 0% hoặc 100%. Mẫu số có thể khác theo metric; không cộng “count missing labels” vào denominator accuracy mà không nêu convention.

## 5. Taxonomy nhạy cảm và thứ tự mức độ

Một taxonomy minh họa có bốn tầng:

| Tier | Ví dụ | Kiểm soát điển hình |
| --- | --- | --- |
| **Public (0)** | Nội dung đã được phê duyệt công khai. | Integrity, publication approval và purpose thích hợp. |
| **Internal (1)** | Tài liệu tác nghiệp không dành công chúng. | Corporate access, restricted sharing. |
| **Confidential (2)** | Customer contact, employee information, hợp đồng nhạy cảm. | Least privilege, encryption, field sharing/masking, retention. |
| **Restricted (3)** | Active credentials, bí mật ký, hồ sơ định danh đặc biệt hoặc dữ liệu có risk cao theo policy. | Tight controls, avoid egress, JIT, secrets-vault, high-impact approval. |

Các ví dụ **không phải phân loại pháp lý toàn cầu**; mỗi tổ chức phải có taxonomy/chính sách phù hợp dữ liệu và hoạt động thực. **Ordinal levels** phục vụ đánh giá under-/overclassification theo mức, nhưng các trường hợp khác nhau trong một tier vẫn có blast radius khác nhau.

### Quy tắc nhãn cao nhất theo nội dung

Một document chứa 99 trang Public và 1 trang Restricted có thể cần **document-level Restricted** nếu sharing control áp toàn file. Tuy nhiên cách này không nói rằng mọi đoạn trong tài liệu là Restricted; giữ **fine-grained content labels** để redaction/phân tách giảm chia sẻ thừa. Cần có **explicit policy for aggregation and inheritance** theo asset type.

### Kiểm soát không chỉ nhìn tier

Một record Confidential thuộc tenant B không được cho tenant A đọc dù tier giống nhau. Một PDF Public chưa được publish theo điều kiện cũng không tự được gửi cho mọi external recipient. Authorization phải kết hợp **tier, ownership, purpose, field, tenant, time, recipient và action**.

## 6. Ground truth: nhãn tham chiếu là quyết định có bằng chứng

**Ground truth** trong label accuracy thường là **nhãn tham chiếu đã được thẩm định bởi chuyên gia/owner theo một rubric cụ thể**, không phải “chân lý tuyệt đối”. Người đánh giá có thể không đủ thông tin pháp lý, business purpose hoặc file hidden content; một classification label cũng có thể thay đổi hợp lý khi policy/version hoặc dữ liệu thay đổi.

### Quy trình tạo reference set

1. **Định nghĩa taxonomy và evaluation question:** tier, data category, purpose constraint, hay propagation?
2. **Xác định đơn vị/nguồn** và giới hạn quyền lấy mẫu.
3. **Viết annotation guideline** với ví dụ positive, negative, edge, unknown và precedence rules.
4. **Chọn mẫu có phân tầng** từ inventory, kể cả unlabeled, high-risk, free text, outputs và new sources.
5. **Giới hạn dữ liệu hiển thị** cho reviewer; ưu tiên sanitized context và restricted workspace.
6. **Two independent reviewers** khi rủi ro cao, giữ disagreement trước adjudication.
7. **Adjudicator/data owner** xử lý mâu thuẫn và ghi rationale/evidence ref.
8. **Khóa reference version** theo policy, timestamp/source snapshot và reviewer permissions.
9. **Tách reference set đánh giá khỏi dữ liệu tuning/training** để tránh leakage.
10. **Lập kế hoạch refresh/relabel** khi taxonomy/business fields/source thay đổi.

### Rubric không được chỉ dùng tên cột

Tên **customer_note** không bảo đảm mọi value là Restricted hay chỉ Internal. Một **employee_id** có thể có impact khác **social security ID**; **API_KEY_SAMPLE** trong test fixture khác active production key. Reviewer cần xem **source, business process, content characteristics, context, transformations, identity linkage, risk** theo quyền phù hợp.

### Mức bất định của reference

Nếu reviewer không thấy attachment vì định dạng không hỗ trợ, record phải là **REFERENCE_UNKNOWN/UNREVIEWABLE** hoặc có confidence và limitation, không bị ép Public. Khi governance chưa quyết định một policy edge, trạng thái **POLICY_REVIEW_REQUIRED** là dữ liệu quản trị thực, không nên giấu vào false positive.

## 7. Label state, policy version và reference validity

Mọi kết quả accuracy phải gắn **effective label state** và **reference applicability**. Dữ liệu có thể được scan ngày 1, reviewer kiểm ngày 10 và dashboard tổng kết ngày 30, trong khi source text hoặc policy đã thay đổi giữa các mốc.

| Trạng thái | Ý nghĩa | Cách xử lý evaluation |
| --- | --- | --- |
| **PREDICTED** | Model/rule tạo candidate label. | So prediction với reference cùng version; chưa mặc định effective policy label. |
| **ASSIGNED** | Label được gán chính thức, có thể từ manual, auto, inheritance. | Đánh giá effective assigned label và provenance. |
| **REVIEW_PENDING** | Có yêu cầu kiểm tra nhãn. | Báo pending riêng, không giả đúng/sai. |
| **CONTESTED** | Reviewers hoặc data owner bất đồng. | Không ép vào conclusive reference. |
| **CONFIRMED** | Nhãn được duyệt theo policy/version. | Reference có thể dùng trong đúng snapshot/scope. |
| **OVERRIDDEN** | Người có quyền thay label gốc. | Giữ original prediction, override reason và thời hạn review. |
| **EXPIRED/STALE** | Nội dung hoặc taxonomy đã đổi, nhãn chưa đánh giá lại. | Freshness gap và reclassification workflow. |
| **UNKNOWN/UNSUPPORTED** | Không có label đáng tin hoặc không inspect được. | Coverage/unknown report, có thể fail-closed ở egress. |
| **RETIRED** | Data object đã hết lifecycle hoặc không còn current scope. | Giữ lịch sử theo policy, không tính current snapshot. |

### Chọn thời điểm thống nhất

Một đối tượng có **document version V3** và **policy taxonomy V5** phải được đối chiếu với **reference cho V3/V5** hoặc có mapping migration đã duyệt. Nếu dùng ground truth V1 để đánh giá prediction trên nội dung V3, chênh lệch có thể do dữ liệu thay đổi chứ không phải model. Lưu **content_hash/content_version** theo dạng an toàn, **label_model_version, taxonomy_version, reference_version, evaluated_at** và **review status**.

### Nhãn kế thừa không tự được thẩm định

Nếu bucket Confidential, object trong bucket có thể được gắn default Confidential; nhưng một secret Restricted trong JSON vẫn có thể cần higher tier. Báo riêng **inherited label coverage**, **verified content accuracy**, và **exceptions requiring stronger controls**; không tính inheritance là ground truth chỉ vì mapping tồn tại.

## 8. Confusion matrix: tính accuracy, precision và recall

Xét bài toán nhị phân: cần phát hiện **Restricted** hay **không Restricted** trên 1.000 object mẫu đã có reference đáng tin:

| Reference / predicted | Predicted Restricted | Predicted non-Restricted | Tổng |
| --- | ---: | ---: | ---: |
| **Actually Restricted** | TP = 20 | FN = 20 | 40 |
| **Actually non-Restricted** | FP = 10 | TN = 950 | 960 |
| **Tổng** | 30 | 970 | 1.000 |

Công thức:

~~~text
accuracy = (TP + TN) / (TP + FP + FN + TN)
         = (20 + 950) / 1000
         = 97%

precision_for_restricted = TP / (TP + FP)
                         = 20 / 30
                         = 66.67%

recall_for_restricted = TP / (TP + FN)
                      = 20 / 40
                      = 50%

specificity_for_non_restricted = TN / (TN + FP)
                               = 950 / 960
                               = 98.96%

F1_for_restricted = 2 * precision * recall / (precision + recall)
                  = 2 * TP / (2 * TP + FP + FN)
                  = 40 / 70
                  = 57.14%

false_negative_rate = FN / (TP + FN)
                    = 20 / 40 = 50%
~~~

### Bài học từ 97% accuracy

Nghe rất cao nhưng hệ bỏ sót **một nửa dữ liệu Restricted**. Nếu predicted non-Restricted khiến file được gửi ra recipient cấp thấp, hậu quả có thể nghiêm trọng dù accuracy tổng cao. Chính vì class imbalance, một báo cáo phải có **per-class recall, confusion matrix, underclassification severity và label coverage** thay vì chỉ accuracy.

### Phép đo không bằng business impact

**FN** ở đây là sai nhãn, không tự chứng minh 20 files đã bị lộ. Impact phụ thuộc **mỗi file có được chia sẻ không, ai nhận, policy enforcement, retention, downstream copies**. Accuracy đánh giá label; DLP/control incident đánh giá **hành động, kiểm soát và actual exposure**.

## 9. Multi-class confusion matrix theo bốn tier

Trong phân loại độ nhạy bốn mức, cần nhìn hướng sai chứ không chỉ đúng/sai. Ví dụ 1.000 items synthetic có nhãn tham chiếu, hàng là **reference**, cột là **prediction**:

| Reference \\ Prediction | Public | Internal | Confidential | Restricted | Tổng hàng |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Public** | 170 | 20 | 5 | 5 | 200 |
| **Internal** | 10 | 180 | 25 | 5 | 220 |
| **Confidential** | 5 | 40 | 250 | 15 | 310 |
| **Restricted** | 2 | 8 | 40 | 220 | 270 |
| **Tổng cột** | 187 | 248 | 320 | 245 | 1.000 |

Trong ví dụ, **820 items đúng tier**, nên exact accuracy = **82%**. Với tier ordinal Public=0, Internal=1, Confidential=2, Restricted=3:

- **Underclassified = 105 items**: predicted tier thấp hơn reference, gồm 10 Internal→Public, 45 Confidential→Public/Internal và 50 Restricted→Public/Internal/Confidential.
- **Overclassified = 75 items**: predicted tier cao hơn reference, gồm 30 Public, 30 Internal và 15 Confidential.
- **Restricted recall = 220/270 ≈ 81,48%**.
- **Restricted precision = 220/245 ≈ 89,80%**.

Một hệ khác có accuracy 85% nhưng 90 records Restricted bị gắn Public có thể **tệ hơn về bảo vệ** hệ accuracy 82% với các sai lệch kề tier. Bởi vậy cần phân tích **severity-weighted error, critical underclassification và affected policy decisions**, không chỉ xếp hạng theo exact accuracy.

### Macro, weighted và micro averaging

**Macro** lấy trung bình các per-class metrics, cho các lớp trọng số ngang nhau (hữu ích phát hiện lớp hiếm bị bỏ). **Weighted** dùng số lượng reference của từng lớp làm trọng số, có thể bị lớp phổ biến chi phối. **Micro** gộp TP/FP/FN across classes; trong bài toán **single-label multiclass, mỗi item có đúng một nhãn và tập classes đầy đủ**, micro-precision, micro-recall và micro-F1 bằng **accuracy**. Khi đánh giá theo stratified sample hoặc multi-label, cần nói rõ sample weights và unit; không áp đồng nhất kết luận này tùy tiện.

### Hướng sai và distance

Có thể định nghĩa **tier_distance = reference_tier − predicted_tier**: số dương = hạ nhãn, số âm = nâng nhãn. Nhưng ordinal distance 2 không tự có chi phí gấp đôi distance 1. Hậu quả của **Restricted→Public** có thể rất lớn so với Internal→Public; risk-weight phải dựa **threat model và control impact**, không chỉ phép trừ.

## 10. Multi-label classification: một object có nhiều loại dữ liệu

Một log event có thể chứa **EMAIL, PHONE, SESSION_TOKEN** cùng lúc. Với multi-label, reference là tập nhãn thay vì đúng một tier, ví dụ:

~~~text
reference_categories = {EMAIL, PHONE, SECRET}
predicted_categories = {EMAIL, FINANCIAL}

correctly_detected = {EMAIL}
missing_labels = {PHONE, SECRET}
extra_labels = {FINANCIAL}
~~~

Trong ví dụ:

- **Micro/sample precision trên item**: 1 đúng / 2 predicted = 50%.
- **Recall trên item**: 1 đúng / 3 reference = 33,33%.
- **F1 trên item**: 2 / (2 + 1 + 2) = 40%.
- **Exact-set/subset accuracy trên item**: 0, vì tập predicted không khớp toàn bộ reference.
- **Hamming loss trên item** với universe 4 nhãn {EMAIL, PHONE, SECRET, FINANCIAL} = 3 mismatches / 4 = 75%; kết quả phụ thuộc **label universe**.

### Không đánh giá bằng một accuracy cho mọi taxonomy

Nếu có 1.000 label categories nhưng mỗi object chỉ có 2 positives, Hamming accuracy có thể cao vì đa số nhãn đều absent. Đặc biệt cần **per-label recall** cho SECRET, HEALTH, PAYMENT; macro/micro precision/recall/F1 và **missing sensitive label rate** có thông tin hơn exact-set accuracy đơn độc.

### Quan hệ giữa categories và tier

Một tài liệu có category SECRET nhưng tier chỉ Internal là **policy inconsistency** cần xử lý, dù category classifier đã dự đoán SECRET chính xác. Tách **content-category accuracy** khỏi **sensitivity-tier decision consistency**; một layer đánh giá rule mapping **categories + context → minimum tier** riêng.

### Hierarchy

Các labels có thể theo cây:

~~~text
PERSONAL_DATA
  CONTACT
    EMAIL
    PHONE
  FINANCIAL
    BANK_ACCOUNT
    PAYMENT_TOKEN
SENSITIVE_TECHNICAL
  AUTHENTICATION
    PASSWORD
    ACTIVE_SECRET
~~~

Nếu reference là BANK_ACCOUNT nhưng predicted là FINANCIAL, model nhận biết parent category nhưng chưa đạt child label cần cho masking. Có thể báo **hierarchy-aware partial credit** như metric phụ, nhưng **không dùng partial credit để cho phép egress** nếu policy yêu cầu chặn chính xác bank/account identifiers.

## 11. Cost-sensitive label accuracy và mức độ nghiêm trọng của sai nhãn

Trong bảo vệ dữ liệu, **false negative** của label Restricted có thể khiến thông tin đi qua low-control path, còn **false positive** khiến data được bảo vệ quá mức và ảnh hưởng business. Chi phí không đối xứng và không nhất thiết đo được bằng tiền.

| Reference → predicted | Vấn đề | Hướng ưu tiên |
| --- | --- | --- |
| **Restricted → Public** | Sai lầm nghiêm trọng, có thể bypass almost all protection. | Critical underclassification, rapid review, policy guardrail. |
| **Restricted → Confidential** | Vẫn là underclassification, có thể làm yếu egress/JIT/secret handling. | High-priority review tùy data category. |
| **Confidential → Internal** | Có thể mở nhầm sharing/export. | Reclassification và downstream access review. |
| **Internal → Public** | Có thể publication exposure ngoài intent. | Review public release/recipient context. |
| **Public → Restricted** | Overclassification, cản sản phẩm/workflow. | Correct tier, xem FP và exception pressure. |
| **Internal → Confidential** | Tăng friction/retention controls, thường ít rủi ro disclosure hơn. | Business workflow calibration. |

### Ma trận chi phí minh họa

~~~text
Reference \\ Prediction   Public  Internal  Confidential  Restricted
Public                      0       1           2            3
Internal                    5       0           1            2
Confidential               15       6           0            1
Restricted                 50      25          10            0
~~~

Các trọng số chỉ **minh họa ưu tiên risk**, không phải tiêu chuẩn hay cost thực. Risk owner cần xét **data class, volume, access and egress controls, subject impact, business context**, tránh áp một bảng cố định cho mọi loại dữ liệu và đối tượng. Đừng để **weighted average score** che critical errors: phải có **hard gate cho Restricted→Public hoặc active secret missed**.

### Metric gợi ý

~~~text
weighted_label_error =
  sum(evaluation_weight_i * risk_cost(reference_i, predicted_i))
  / sum(evaluation_weight_i)

critical_underclassification_count =
  count(items with reference = Restricted
        and predicted tier below approved critical boundary)

high_impact_missed_sensitive_count =
  count(adjudicated sensitive items whose required control label was absent)
~~~

Không coi weighted error thấp là bảo đảm không có underclassification nghiêm trọng. Nếu mẫu chỉ 10.000 trong triệu items, vẫn cần **confidence, sampling plan, production detection controls và unknown coverage**.

## 12. Sampling: làm sao chọn mẫu đại diện và bắt lớp hiếm?

Nếu chỉ random lấy 1.000 records từ một data warehouse, lớp Restricted chiếm 0,1% có thể gần như không xuất hiện. Nếu chỉ lấy alerts từ DLP, mẫu lại giàu positives và thiếu false negatives. Do đó cần **mẫu đại diện để ước lượng prevalence** và **mẫu stress/high-risk để phát hiện lỗi**.

### Thiết kế hai tầng

| Sampling stream | Mục tiêu | Cách báo cáo |
| --- | --- | --- |
| **Representative probability sample** | Ước lượng overall accuracy/rates cho population xác định. | Sampling frame, inclusion probabilities/weights, CI, nonresponse. |
| **Risk-enriched sample** | Stress test Restricted, new schemas, hidden files, logs/AI outputs. | Per-cohort/high-risk test metrics, không giả đại diện population. |
| **Detector-negative sample** | Đo missed labels khi detector im lặng. | Independent content review trong phạm vi được duyệt. |
| **Recent drift sample** | Tìm thay đổi sau release/feature/new vendor. | Comparability/baseline với versions/conditions. |
| **Reviewer challenge corpus** | Thử edge cases định danh và policy conflict. | Regression accuracy, không suy production prevalence. |

### Stratification

Có thể phân tầng theo **data class, service, region, tenant class, label provenance, model confidence, text/image/PDF/JSON, channel, age/version và presence of manual override**. Muốn ước lượng population metric, sử dụng **design weights** theo xác suất chọn mẫu. Không lấy trung bình thô từ mẫu 50% Restricted (cố tình oversample) rồi tuyên bố 50% production cũng Restricted.

### Population và sampling frame

Viết rõ **all discovered production fields at a given inventory snapshot** hay **all inspected document files in an agreed window**. Những files không đọc được, unlabeled, third-party copies, test environments có thể nằm trong mục tiêu nhưng bị bỏ khỏi frame; phải báo **discovery/inspection coverage** riêng.

### Kiểm soát quyền review

Không xuất toàn bộ customer data sang spreadsheet để gắn nhãn. Sử dụng **limited approved samples trong protected workspace**, blind reviewers khi phù hợp, masking không làm mất yếu tố cần phân loại, và **case-scoped evidence** cho các mẫu nhạy cảm. Random sampling không phải quyền truy cập vô hạn vào raw records.

## 13. Độ tin cậy thống kê, confidence interval và sample size

Một kết quả **Restricted recall = 9/10 = 90%** khác xa độ chắc chắn của **900/1.000 = 90%**, dù tỷ lệ như nhau. Khi mẫu ít hoặc lớp hiếm, báo một con số hai chữ số thập phân có thể gây cảm giác chính xác giả.

### Báo luôn tử số và mẫu số

Thay vì chỉ nói “precision 95%”, viết:

~~~text
Label: RESTRICTED
Reference scope: reviewed production document sample V7
Recall: 18 / 20 = 90%
Reference-positive sample size: 20
Sampling method: risk-enriched, not representative
Confidence claim: NOT_ESTIMATED_FOR_PRODUCTION_PREVALENCE
Known gaps: scanned media, newly added archive formats
~~~

### Khoảng tin cậy cho proportion

Trong **simple random sampling với các quan sát độc lập và giả định phù hợp**, một khoảng tham khảo cho tỷ lệ p là **Wilson score interval**. Với **n** quan sát, **x** successes, p̂ = x/n và z≈1,96 cho mức nominal 95%:

\[
\mathrm{center}=\frac{\hat p + z^2/(2n)}{1+z^2/n},\quad
\mathrm{halfwidth}=
\frac{z}{1+z^2/n}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Khoảng xấp xỉ là **center ± halfwidth**. Đây **không phải** bảo đảm tuyệt đối rằng tỷ lệ thật nằm trong khoảng; nếu lấy mẫu không đại diện, phụ thuộc theo files/tenants, review labels chưa đáng tin hoặc có clustered data, Wilson iid có thể sai. Với **stratified/cluster samples**, cân nhắc **design-based variance/bootstrap theo clusters** và công bố trọng số/phương pháp.

### Quy mô mẫu phụ thuộc mục tiêu

Một công thức sơ bộ để ước lượng tỷ lệ với sai số biên **e** trong giả định SRS là \(n\approx z^2p(1-p)/e^2\); p=0,5 là lựa chọn bảo thủ cho variance. Nhưng label accuracy cần nhiều hơn **overall error margin**: muốn ước lượng recall Restricted, mẫu phải có **đủ reference-positive Restricted**; nếu prevalence hiếm, phải oversample và báo riêng. Chi phí review, nhóm phụ thuộc, confidence và nonresponse làm sample size thực tế khác công thức đơn giản.

### Không suy “zero missed labels” từ vài tests

Nếu 0 failures trong 20 positive examples, sample recall quan sát = 100% nhưng chưa chứng minh production recall = 100%. Báo **number of tested cases, interval/limitation**, tăng thử nghiệm ở hard cases, drift/unknown formats và giữ preventive controls. Tương tự “không thấy PII” qua detector không chứng minh không có PII.

### Weighted estimation và nonresponse

Nếu mỗi nhóm \(h\) có population size \(N_h\), đánh giá \(n_h\) items và tỷ lệ đúng \(p_h\), ước lượng overall theo strata là:

\[
\widehat{P}=\sum_h\frac{N_h}{\sum_j N_j}p_h.
\]

Điều này cần sampling frame đủ chính xác, labels conclusive và phù hợp thiết kế. Những items **UNREVIEWABLE**, encrypted, expired, missing không được lặng lẽ loại mà không báo **nonresponse/coverage** và ảnh hưởng của selection. Dùng sensitivity analysis cho unknown group khi cần.

## 14. Agreement giữa reviewers và chất lượng hướng dẫn gán nhãn

Nếu hai chuyên gia áp cùng guideline nhưng liên tục bất đồng, label accuracy của model chưa có reference ổn định. Reviewer disagreement có thể do **taxonomy mơ hồ, ngữ cảnh thiếu, policy xung đột, tài liệu không đọc được hoặc thiếu kiến thức về mục đích xử lý**, không chỉ do reviewer “sai”.

### Quy trình kiểm soát annotation

1. Reviewer A và B đánh giá **độc lập**, thấy cùng source snapshot/context được phép.
2. Ghi **raw reviewer decisions**, không ép đồng thuận trước khi đo.
3. Tính **raw agreement** và kiểm tra **confusion giữa các tier**.
4. Phân tích disagreement theo **field, category, hidden content, tier, business purpose**.
5. Adjudicator hoặc data owner ban hành **conclusive reference** và lý do.
6. Cập nhật **guidelines/examples**, rồi làm calibration exercise.
7. Kiểm tra lại một tập **holdout** để thấy guideline mới có nhất quán hơn không.
8. Version annotation policy và giữ audit history có quyền.

### Agreement không giống accuracy

**Percent agreement** = số items hai reviewers gán giống nhau / số items cả hai đã gán. Có thể dùng **Cohen’s kappa** cho hai raters trong single-label task khi assumptions phù hợp; kappa điều chỉnh agreement kỳ vọng do phân bố nhãn nhưng nhạy với prevalence và marginal distributions. Weighted kappa đôi khi hữu ích cho ordinal tiers; multi-label và nhiều raters cần phương pháp phù hợp khác.

Không gọi kappa là “tỷ lệ nhãn đúng”. Hai reviewers có thể **cùng sai** vì guideline hiểu sai, nên vẫn cần **policy owner validation, edge case challenge set và incident feedback**.

### Reference adjudication có thể sai

Ví dụ reviewer thấy “test_api_key” và gắn Restricted, nhưng secure test harness cho biết đây là token vô hiệu có namespace synthetic. Ngược lại, reviewer bỏ qua một **real credential trong hidden spreadsheet** vì chỉ thấy visible cells. Cần **verified context, file completeness, classification authority** và trạng thái UNKNOWN khi không đủ thông tin.

## 15. Accuracy theo nguồn gán nhãn: human, rule, model và inherited

Không có một cách gắn nhãn nào tự đúng 100%. Monitoring phải biết nhãn sinh ra từ **manual review, deterministic rules, ML classifier, inherited parent label, DLP content detection, policy mapping hoặc human override**.

| Provenance | Strength | Failure modes |
| --- | --- | --- |
| **Manual owner label** | Có business/purpose context. | Subjective, stale, thiếu file hidden content. |
| **Rule/schema-based** | Lặp lại được, dễ audit. | Unknown columns, naming conventions sai, regex FN. |
| **ML content classifier** | Bắt mẫu text/format đa dạng. | Distribution drift, confidence calibration, label leakage. |
| **Inherited label** | Bao phủ new objects nhanh. | Parent too broad hoặc thiếu high-risk child override. |
| **DLP detector** | Phát hiện sensitive content tại egress. | Scan gaps, archive/OCR coverage, FP/FN. |
| **Human override** | Sửa edge case theo bối cảnh. | Unjustified downgrade, expiry thiếu, privileged bypass. |
| **Aggregation inference** | Gợi ý tier từ các field/records. | Small-group/linkability và semantics không tuyến tính. |

### Kết quả nên phân tách

Một dashboard có thể báo **manual-reviewed exact accuracy, auto-classifier per-label recall, inherited label disagreement, label confidence calibration và override error trend** thay vì gộp tất cả. Nếu phần lớn items high-risk do reviewer xác nhận, còn phần lớn low-risk do inherited rule, accuracy chung có thể bị **review allocation bias**.

### Không dùng cùng annotation cho cả tuning và báo cáo

Nếu mô hình/regex được chỉnh trực tiếp theo 200 edge cases và sau đó được “đánh giá” trên chính 200 cases, kết quả quá lạc quan. Tách **development, validation, locked evaluation/holdout**, version corpus và quản lý inadvertent leakage qua sample IDs hoặc training content.

## 16. Prediction confidence và calibration

Một model có thể xuất **confidence_score=0,98**, nhưng nếu trong 100 trường hợp độ tin cậy khoảng 0,98 mà chỉ 70 đúng, confidence **không calibrated**. Phải kiểm tra **reliability across score bins**, theo lớp/nguồn/format, và cách làm tròn/smoothing ở mẫu nhỏ.

| Confidence band (giả lập) | Items reviewed | Correct predictions | Observed accuracy |
| --- | ---: | ---: | ---: |
| 0,50–0,69 | 100 | 62 | 62% |
| 0,70–0,89 | 100 | 78 | 78% |
| 0,90–1,00 | 100 | 83 | 83% |

Nhóm confidence cao nhất vẫn sai **17%**; không thể tự skip review chỉ vì model trả >0,9. Những số này minh họa cách đọc calibration, không phải performance của model cụ thể.

### Confidence không phải authority

Ngay cả khi một rule rất tự tin dữ liệu Public, **field contract/tenant authorization** có thể cấm publish. Với high-risk assets, xét **critical FN rate, out-of-distribution flags, policy conflicts và manual approval**, không lấy threshold như permission token.

### Selective classification

Hệ có thể quyết định **AUTO_ASSIGN** trong phạm vi đã thử nghiệm và **ESCALATE_REVIEW** khi confidence thấp, rule conflict hoặc content unsupported. Đo:

~~~text
auto_assignment_coverage =
  items_assigned_automatically_without_human_review
  / all_eligible_items

accuracy_of_auto_assigned_subset =
  reference-verified_correct_auto_assigned_items
  / reference-verified_auto_assigned_items

manual_review_workload =
  items_routed_for_review_per_window

unknown_or_abstention_rate =
  items_with_no_safe_conclusive_label
  / eligible_items
~~~

Đừng báo accuracy cao trên auto-assigned subset mà quên rằng hệ abstain 70% items và backlog review ngày càng lớn. **Coverage × accuracy × latency × critical errors** là một phần của chất lượng end-to-end.

## 17. Label drift: thay đổi dữ liệu, taxonomy và quy trình

Một nhãn từng đúng có thể thành sai khi **nội dung thay đổi, business use case đổi, retention condition cập nhật, vendor mới tham gia, file xuất sang format khác hoặc taxonomy được sửa**.

| Drift trigger | Tín hiệu | Action |
| --- | --- | --- |
| **New source field** | schema added customer_private_note. | Default unknown/deny sensitive sharing, review label. |
| **Changed value distribution** | support note chứa nhiều secret patterns hơn. | Value-level reclassification sample, DLP tests. |
| **New file types** | PDF OCR, image, audio, encrypted archive. | Format coverage review and specialist scans. |
| **ML model update** | confidence/label proportions đổi. | Versioned holdout evaluation và rollback criteria. |
| **Taxonomy revision** | Internal label tách hai subclasses. | Reference migration mapping/owner approval. |
| **Purpose or partner change** | dataset được dùng cho AI/external analytics. | Review sharing constraints, not just content tier. |
| **Retention change** | new statutory/contract retention schedule. | Label-to-retention rule mapping review. |
| **New derived artifact** | AI summary, vector index, test export. | Classify derivative and propagation. |
| **Owner/tenant change** | Merged accounts, cross-tenant access rules. | Recompute scope/authorization, not infer from old labels. |
| **Expired review** | Old manual confirmation no longer current. | Review refresh, unknown status where necessary. |

### Monitoring phải có cả dữ liệu không được quan sát

Label distribution chuyển 80% Confidential sang 5% sau một service release có thể là **minimization thành công**, hoặc **classifier stopped scanning JSON nested fields**. Theo dõi **label counts, discovered asset count, inspected formats, source/schema versions, unknown-label coverage và synthetic canaries**. Không giải thích một drift bằng chỉ một histogram.

### Change-point ≠ root cause

Phát hiện một mốc chuyển distribution chỉ là bắt đầu điều tra. Cần đối chiếu **data change, policy version, model rollout, source onboarding, manual overrides, incidents, retention/deletion** để xác định nguyên nhân và actions.

## 18. Versioning, lineage và nhãn dẫn xuất

Label không nên tồn tại dưới dạng một string bất biến, tách khỏi object. Một tài sản có **source field V2**, **document copy V4**, **search index V1** và **AI output V3** cần có **label lineage**, cùng sự phân biệt **copy vs derived**.

~~~mermaid
flowchart TD
    SRC[("Source assets / fields / classifications")] --> EX["Purpose-scoped projection and masking"]
    EX --> MSG[("API / event payload with approved fields")]
    MSG --> V["Vendor processor / subprocessor"]
    V --> DOC[("Stored document and preview")]
    V --> IDX[("Search / OCR / vector index")]
    V --> LOG[("Diagnostic safe metadata")]
    V --> AI[("AI summary / derived output")]
    DOC --> L["Label lineage and classification review"]
    IDX --> L
    LOG --> L
    AI --> L
    SRC -. "Source label and policy version" .-> L
    L --> POL["Action-specific authorization and DLP / retention"]
    POL --> MON["Label accuracy, coverage, drift and control metrics"]
~~~

### Label propagation cần kiểm tra semantic

Nếu source là Restricted, một **full raw copy** thường phải giữ bảo vệ tương xứng. Nếu output đã được **redacted, aggregated, synthesized hoặc appropriately de-identified**, risk có thể khác, nhưng không được tự hạ nhãn chỉ vì transform_name chứa “mask”. Review **actual content, residual linkability, join keys, small groups, recipients và keys**, cập nhật lineage và data use.

### Bản copy trong log/backup

Label accuracy của source table không tự bảo đảm **APM log, CI artifact hoặc immutable backup** có classification/retention phù hợp. Monitoring cần sample **copies/derived assets** và review **effective labels trên mỗi recipient/location**, cùng metadata về **owner, TTL, deletion route**. Không lấy label chính xác của record làm chứng minh mọi bản sao đã xóa.

## 19. Kết nối label accuracy với DLP và field-level sharing

Nhãn đúng giúp **DLP, access controls, encryption, masking và sharing rules** áp đúng, nhưng một policy enforcement point có thể lỗi ngay cả khi label đúng. Ngược lại, detector DLP có thể tìm ra secret trong tài liệu mang nhãn Public và trở thành feedback cho classifier.

| Control | Hậu quả khi label sai | Metric cần đo chung |
| --- | --- | --- |
| **DLP egress** | Restricted bị nhận Public, không bị inspect/block đúng rule. | Critical FN rate + inspection coverage + blocked/delivered outcomes. |
| **Field-level sharing** | Confidential phone đi theo API full DTO. | Label accuracy + purpose-to-field violations. |
| **Masking/redaction** | Source field thiếu nhãn, masking không áp. | Sensitivity recall + transform coverage + residual data detection. |
| **Encryption/key policy** | Data có tier thấp bị lưu/decrypt rộng. | Tier underclassification + key/IAM control checks. |
| **Retention/deletion** | Incorrect category dẫn tới wrong schedule. | Label-policy mapping accuracy + copy expiry dispositions. |
| **Data minimization** | Không nhận diện sensitive fields không cần thu thập. | Unknown-label rate + unnecessary field collection. |
| **Dev/test fixtures** | Real personal data bị gắn synthetic. | Source provenance review + nonprod sensitive findings. |
| **Logging/audit** | Raw secret rơi vào general logs do nhãn sai. | Logging contract + label recall + safe-event tests. |
| **Subprocessor copy** | Vendor lưu derived PII nhưng gắn Internal. | Copy-level label accuracy + recipient/retention mapping. |

### Không đồng nhất detection quality với prevention quality

Một detector có **Restricted recall 99%** không chứng minh egress chặn 99% rò rỉ, vì có thể **uninspected channels, rules monitor-only, recipient authorization bugs hoặc downstream copies**. Đánh giá theo chuỗi:

~~~text
Source discovery and label coverage
   -> content classification correctness
   -> current policy decision
   -> enforcement action
   -> transfer/copy outcome
   -> retention/revocation/deletion outcome
~~~

Mỗi giai đoạn cần **mẫu số, evidence và unknowns** riêng. Nếu chưa biết delivery, không gán confirmed leak; nếu source label sai nhưng PEP blocked bằng control khác, không tuyên bố đã lộ dữ liệu.

## 20. Khi label accuracy cao nhưng data privacy vẫn kém

Có các tình huống accuracy đúng nhưng kiểm soát không đáp ứng:

1. **Nhãn đúng nhưng không có purpose-to-field check:** API gửi cả profile cho vendor.
2. **Nhãn đúng nhưng principal sai quyền tenant:** cross-tenant read không bị chặn.
3. **Nhãn đúng nhưng DLP agent offline:** gắn nhãn không ngăn actual upload.
4. **Nhãn đúng nhưng exporter mất metadata:** CSV không mang label sang downstream.
5. **Nhãn đúng nhưng masking chỉ che bằng CSS/preview:** raw value còn trong HTML/DOM/PDF text layer.
6. **Nhãn đúng nhưng log debug lưu raw request:** monitoring thành secondary PII copy.
7. **Nhãn đúng nhưng retention schedule không thực thi:** active copies hết hạn chưa xóa.
8. **Nhãn đúng nhưng backup restore bỏ qua current deletion ledger:** dữ liệu đã xóa bị phục hồi.
9. **Nhãn đúng nhưng AI output tái suy ra sensitive inference:** derivative cần review riêng.
10. **Nhãn đúng nhưng approved recipient tiếp tục onward sharing ngoài purpose:** contract/account/vendor controls thiếu.

Vì vậy không dùng label accuracy làm **compliance score tổng hợp**. Kết hợp **classification metrics, policy conformance, data minimization, DLP trend, incident evidence, copy inventory và lifecycle assurance**, nêu rõ giới hạn từng KPI.

## 21. Kiến trúc đánh giá và monitoring Label accuracy

~~~mermaid
flowchart TD
    SRC["Data inventory: fields, records, documents, logs, copies, AI outputs"] --> POP["Versioned population and sample frame"]
    POP --> SAM["Representative and risk-enriched sample selection"]
    SAM --> REV["Restricted annotation workbench"]
    REV --> RA["Independent reviewers and adjudication"]
    RA --> REF[("Protected conclusive reference set")]
    SRC --> CL["Rule/model/human/inherited label assignment"]
    CL --> PRED[("Versioned effective label snapshots")]
    REF --> JOIN["Join exact unit, content, taxonomy and snapshot versions"]
    PRED --> JOIN
    JOIN --> QC["Quality checks, unknown/ambiguous counts, weights"]
    QC --> MET["Confusion matrices, accuracy, recall, risk errors, CI"]
    SRC --> COV["Inventory / inspection coverage and label freshness"]
    COV --> MET
    MET --> DB["Scoped metrics and evidence dashboard"]
    DB --> REM["Remediation: rule, rubric, source, label, access, DLP"]
    REM -. "Controlled change and holdout regression" .-> CL
    REM -. "Guideline/version update" .-> REV
~~~

### Ranh giới tin cậy

**Annotation workbench** có thể cần quan sát nội dung nhạy cảm để phân loại, nhưng **analytics dashboard** không cần raw payload. **Reference label** không được lấy bằng cách copy model prediction, vì sẽ tạo vòng xác nhận tự thân. Data owner/reviewer quyết định **conclusive labels** theo đúng policy, trong khi system owner vận hành **sampling, metric computation và access controls**.

### Giám sát pipeline gắn nhãn không chỉ output

Phải theo dõi **discovered population → eligible items → successfully inspected → predicted labels → assigned effective labels → reviewed reference → conclusive comparisons → remediation applied**. Mỗi tầng có thể bỏ sót đối tượng, tạo selection bias. Không tự cho rằng 100% evaluation coverage chỉ vì 100% của sample đã được đối chiếu.

### Hidden content và unsupported formats

Nếu scan không đọc được **password-protected archive, PDF text layer/OCR, audio, spreadsheet hidden sheets hoặc encoded JSON**, object cần đánh dấu **UNSUPPORTED/INSPECTION_GAP**. Không gán Public mặc định, và không rút kết luận “accuracy cao” trên những đối tượng không bao giờ vào mẫu.

## 22. Metric dictionary cho chương Metrics

Metric dictionary phải có **công thức, nguồn, mẫu số, đơn vị, sampling scheme, time window, version và trạng thái**. Một ví dụ:

| Metric ref | Numerator | Denominator | Đơn vị | Trạng thái khi thiếu dữ liệu |
| --- | --- | --- | --- | --- |
| **asset_label_coverage** | Assets có effective current label. | Discovered eligible assets. | % | NO_DATA khi inventory thiếu. |
| **field_label_coverage** | Fields có verified current label. | Discovered in-scope fields. | % | UNKNOWN nếu schema scanning chưa đủ. |
| **exact_tier_accuracy** | Conclusive reference/prediction tier match. | Comparable conclusive reviewed pairs. | % | INSUFFICIENT_REFERENCE. |
| **restricted_recall** | True Restricted predicted Restricted. | Reference Restricted in evaluated cohort. | % | NO_POSITIVE_REFERENCE. |
| **restricted_precision** | Predicted Restricted that are reference Restricted. | Conclusive predicted Restricted. | % | NO_PREDICTED_POSITIVE. |
| **critical_underclassification** | Restricted predicted lower than critical boundary. | Reference Restricted in same cohort. | Count and % | INSUFFICIENT_REFERENCE. |
| **high_impact_error_cost** | Weighted reference/prediction loss. | Sum of evaluation weights. | Risk index | NO_DATA/WEIGHT_REVIEW. |
| **multilabel_micro_f1** | Aggregated TP/FP/FN across categories. | Formula from same label universe. | Score | UNDEFINED if no relevant positives. |
| **unknown_label_rate** | Eligible items without safe label. | All eligible discovered items. | % | UNKNOWN frame size. |
| **label_freshness** | Assigned labels within effective review window. | Current assigned labels. | % | Version/time unknown. |
| **review_disagreement_rate** | Double-reviewed items with different judgments. | Double-reviewed comparable items. | % | NO_DOUBLE_REVIEW. |
| **override_rate** | Current labels overridden by authorized reviewer. | Current labels in scope. | % | Scope/version missing. |
| **accuracy_of_auto_subset** | Reviewed correct auto-assigned items. | Reviewed auto-assigned items. | % | Sample bias annotated. |
| **label_propagation_consistency** | Derived copies with correct reviewed effective labels. | Sampled derived copies with conclusive reference. | % | No reviewed downstream sample. |
| **critical_label_to_control_gap** | Critical cases where label correct but PEP fails. | Evaluated critical control test cases. | Count/rate | NOT_TESTED, never assumed zero. |

### Label coverage không được trộn với reviewed accuracy

Nếu 50% fields có nhãn và trong 20 conclusive sample 19 đúng, có thể báo **coverage=50%; accuracy in reviewed sample=95% (19/20)**. Không nhân **0,5 × 0,95 = 47,5%** rồi gọi đó là overall “true correctly classified percentage” nếu sample/label coverage không cùng population/design và missingness không ngẫu nhiên. Có thể xây composite **effective correctness coverage** khi định nghĩa và kiểm chứng đầy đủ frame/weights, nhưng phải gắn assumptions.

### Chính sách quality gates

Tùy risk appetite, có thể đặt **minimum Restricted recall, maximum critical underclassification, freshness review SLA, minimum category coverage và no unknown sharing**. Gắn **sample size/CI, supported formats và reviewer confidence**; không dùng một ngưỡng bất biến cho mọi sources.

## 23. YAML: Label accuracy evaluation policy

Đây là **policy-as-data minh họa** cho một module học tập. Các refs, threshold và taxonomy cần được chủ dữ liệu/pháp chế/bảo mật duyệt theo thực tế; YAML không tự tạo enforcement hoặc ground truth.

~~~yaml
policy_ref: label_accuracy_governance_demo
policy_version: 5
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Label accuracy
scope:
  module_purpose:
    - inventory_classification
    - data_minimization
    - label_driven_control_assurance
  included_granularity:
    - field_path
    - document_version
    - log_event_class
    - derived_output
  environments:
    - approved_production_metadata
    - approved_test_synthetic
  exclude_unverified_or_stale_reference_from_accuracy: true
  include_unknown_items_in_coverage_report: true
taxonomy:
  taxonomy_ref: data_sensitivity_tier_demo
  taxonomy_version: 5
  ordered_tiers:
    - Public
    - Internal
    - Confidential
    - Restricted
  content_categories:
    - CONTACT_EMAIL
    - CONTACT_PHONE
    - FINANCIAL
    - ACTIVE_SECRET
    - SENSITIVE_FREE_TEXT
    - UNKNOWN
  require_contextual_business_policy_review: true
population:
  inventory_snapshot_ref: verified_asset_inventory
  require_discovery_scope_and_counts: true
  unsupported_formats: report_as_unknown
  never_assume_unlabeled_public: true
sampling:
  design_ref: risk_stratified_and_probability_sample
  cohorts:
    - representative_random
    - critical_restricted_oversample
    - detector_negative_review
    - new_schema_and_derived_copy
  require_inclusion_probabilities_for_population_estimates: true
  no_population_claim_from_risk_enriched_sample: true
  minimum_reference_positive_for_restricted_recall_report: 30
  low_sample_report_state: INSUFFICIENT_REFERENCE
reference:
  annotation_guideline_ref: approved_classification_guideline_v5
  source_snapshot_binding_required: true
  independent_review_for_high_impact: true
  adjudicator_role_ref: trusted_data_owner_reviewer
  allow_reference_states:
    - CONCLUSIVE
    - REVIEW_PENDING
    - CONTESTED
    - UNREVIEWABLE
  use_conclusive_only_for_standard_accuracy: true
  preserve_disagreement_and_review_reason: true
  separate_holdout_from_model_tuning: true
prediction:
  required_metadata:
    - object_ref
    - object_version
    - taxonomy_version
    - assigned_label
    - label_source
    - policy_version
    - effective_at
  require_current_effective_label: true
  unknown_or_conflict_state: REVIEW_REQUIRED
  review_downgrades_from_restricted: true
metrics:
  - exact_tier_accuracy
  - per_tier_precision
  - per_tier_recall
  - macro_and_micro_f1
  - restricted_critical_underclassification
  - ordinal_under_and_overclassification
  - risk_weighted_error
  - label_coverage
  - unknown_and_unsupported_rate
  - label_freshness
  - review_disagreement
  - propagation_consistency
  - downstream_label_control_gap
reporting:
  metric_definition_version: 5
  confidence_interval_method: per_sample_design_review
  report_numerator_denominator_and_sample_size: true
  include_source_and_policy_version: true
  suppress_small_sensitive_cohorts: true
  unknown_and_no_data_are_not_zero: true
  separate_accuracy_coverage_and_control_conformance: true
guards:
  high_impact_underclassification_requires_review: true
  do_not_release_unknown_sensitive_field_by_default: true
  test_label_to_dlp_and_access_policy_mapping: true
  validate_content_and_derived_copy_labels: true
  do_not_use_accuracy_as_authorization_token: true
  sample_critical_secret_categories_independently: true
change_triggers:
  - new_source_field_or_document_type
  - taxonomy_or_business_purpose_change
  - new_rule_or_classifier_version
  - new_external_recipient_or_subprocessor
  - new_logging_or_ai_derived_output
  - retention_or_deletion_rule_change
  - coverage_or_annotation_disagreement_regression
privacy:
  reviewer_access_scope: approved_minimum_necessary
  log_only_safe_annotation_metadata: true
  keep_raw_source_content_out_of_dashboards: true
  protect_evidence_and_identity_mapping: true
  audit_reviewer_overrides_and_exports: true
  retention_schedule_ref: approved_label_evaluation_schedule
owners:
  data_owner_ref: inventory_data_owner
  security_ref: data_security_policy_owner
  privacy_ref: data_protection_governance
  evaluation_ref: classification_quality_owner
~~~

### Các threshold cần được giải thích

Ví dụ **minimum_reference_positive=30** là lựa chọn minh họa cho trạng thái báo cáo, **không đủ đảm bảo một CI hẹp hoặc chứng minh recall cao**. Nếu có 0/30 missed Restricted, vẫn cần CI/coverage/hidden formats. Chủ kiểm soát có thể yêu cầu sample lớn hơn hoặc **zero observed critical misses in release holdout**, nhưng không được biến điều đó thành bảo đảm 100% population safety.

### Policy metric phải có implementation

Một rule YAML **do_not_release_unknown_sensitive_field_by_default** chỉ có tác dụng khi **source API/ETL/export/DLP PEP** kiểm tra thực, chứ không nhờ dashboard hiển thị một threshold. Đánh dấu **ENFORCED/TESTED/DECLARED/UNKNOWN** cho từng control và không tính label policy text như bằng chứng thực thi.

## 24. JSON: annotation, prediction và evaluation report

### Item metadata và reference đã thẩm định

~~~json
{
  "schema": "LabelAccuracyEvaluationItem:v3",
  "evaluation_item_ref": "eval-item-demo-042",
  "object_ref": "synthetic-asset-ref-042",
  "object_version": "v7",
  "granularity": "FIELD_PATH",
  "field_path_ref": "support_note",
  "taxonomy_ref": "data_sensitivity_tier_demo",
  "taxonomy_version": 5,
  "prediction": {
    "tier": "Internal",
    "categories": ["SENSITIVE_FREE_TEXT"],
    "source": "RULE_ASSIGNED",
    "classifier_version": "rule-engine-demo-v4",
    "effective_at": "2026-11-30T09:00:00Z"
  },
  "reference": {
    "tier": "Confidential",
    "categories": ["CONTACT_EMAIL", "SENSITIVE_FREE_TEXT"],
    "state": "CONCLUSIVE",
    "reference_version": "reviewed-ref-v5",
    "reviewer_evidence_ref": "protected-review-demo-042",
    "adjudicated_at": "2026-11-30T09:30:00Z"
  },
  "evaluation": {
    "exact_tier_match": false,
    "underclassified": true,
    "tier_distance": 1,
    "missing_categories": ["CONTACT_EMAIL"],
    "new_sensitive_data_copied": false,
    "business_control_outcome": "NOT_EVALUATED",
    "sample_stream": "RISK_ENRICHED",
    "population_weight": null
  },
  "raw_field_value_included": false
}
~~~

### Evaluation summary có đủ mẫu số và giới hạn

~~~json
{
  "schema": "LabelAccuracyReport:v3",
  "report_ref": "label-eval-report-demo-2026w48",
  "taxonomy_version": 5,
  "evaluation_policy_ref": "label_accuracy_governance_demo",
  "metric_definition_version": 5,
  "reference_snapshot_ref": "reviewed-ref-v5",
  "population_snapshot_ref": "asset-inventory-demo-v8",
  "scope": "REVIEWED_DOCUMENTS_AND_FIELDS_DEMO",
  "sampling": {
    "method": "RISK_ENRICHED",
    "population_prevalence_estimation_supported": false,
    "reference_conclusive_items": 1000,
    "reference_unknown_items": 25,
    "unsupported_items": 15
  },
  "single_label_tier_metrics": {
    "correct": 820,
    "comparable_items": 1000,
    "exact_accuracy": 0.82,
    "underclassified": 105,
    "overclassified": 75,
    "restricted_reference_count": 270,
    "restricted_true_positive": 220,
    "restricted_recall": 0.8148148148,
    "restricted_precision": 0.8979591837
  },
  "quality": {
    "reviewer_disagreement_count": 18,
    "reviewer_double_review_count": 200,
    "policy_change_points": [],
    "status": "SAMPLE_SCOPED_RESULT",
    "limitations": [
      "risk_enriched_sample_not_population_representative",
      "unreviewable_content_excluded_from_exact_accuracy",
      "control_effectiveness_not_inferred_from_label_accuracy"
    ]
  },
  "review_owner_ref": "label_quality_owner",
  "evidence_ref": "protected-report-evidence-demo"
}
~~~

**Các số JSON là ví dụ synthetic** khớp confusion matrix ở mục 9. Con số **18/200 disagreement** là ví dụ độc lập và không tự phát sinh từ confusion matrix. Các trường **reviewer_double_review_count, sample_method, reference_unknown, limitations** giúp tránh báo một accuracy không có bối cảnh.

### Không lưu nội dung nhạy cảm trong report

Không thêm **raw_value, matched_secret, full_prompt, contact_email, salary, attachment_bytes** vào JSON report; nếu reviewer cần mở một case, dùng **protected evidence_ref** và access audit. Các object_ref vẫn có thể liên kết tới cá nhân/tenant, cần permission/schedule tương ứng.

## 25. PostgreSQL: lưu metadata cho evaluation có version

Ví dụ dưới dùng cú pháp **PostgreSQL** để mô tả registry; không phải migration production hoàn chỉnh. Cần IAM/RLS, partition/retention, source authenticity, event audit và schema migrations riêng.

~~~sql
CREATE SCHEMA IF NOT EXISTS label_quality;

CREATE TABLE label_quality.evaluation_runs (
    run_ref VARCHAR(120) PRIMARY KEY,
    taxonomy_ref VARCHAR(120) NOT NULL,
    taxonomy_version INTEGER NOT NULL,
    population_snapshot_ref VARCHAR(160) NOT NULL,
    reference_version VARCHAR(120) NOT NULL,
    prediction_snapshot_ref VARCHAR(160) NOT NULL,
    metric_definition_version INTEGER NOT NULL,
    sampling_method VARCHAR(60) NOT NULL,
    coverage_scope_ref VARCHAR(160) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    run_state VARCHAR(40) NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    CHECK (run_state IN (
      'PREPARING', 'EVALUATING', 'READY_FOR_REVIEW',
      'REVIEWED', 'INVALIDATED'
    )),
    CHECK (sampling_method IN (
      'PROBABILITY', 'STRATIFIED_PROBABILITY',
      'RISK_ENRICHED', 'CHALLENGE_CORPUS'
    ))
);

CREATE TABLE label_quality.sampled_items (
    run_ref VARCHAR(120) NOT NULL
      REFERENCES label_quality.evaluation_runs(run_ref),
    evaluation_item_ref VARCHAR(160) NOT NULL,
    object_ref VARCHAR(160) NOT NULL,
    object_version VARCHAR(80) NOT NULL,
    granularity VARCHAR(60) NOT NULL,
    source_asset_ref VARCHAR(120) NOT NULL,
    sample_stratum_ref VARCHAR(100) NOT NULL,
    inclusion_probability DOUBLE PRECISION,
    sample_weight DOUBLE PRECISION,
    inspection_state VARCHAR(40) NOT NULL,
    PRIMARY KEY (run_ref, evaluation_item_ref),
    CHECK (inclusion_probability IS NULL OR (
      inclusion_probability > 0 AND inclusion_probability <= 1
    )),
    CHECK (sample_weight IS NULL OR sample_weight > 0),
    CHECK (inspection_state IN (
      'INSPECTED', 'UNSUPPORTED', 'UNREVIEWABLE', 'UNKNOWN'
    ))
);

CREATE TABLE label_quality.evaluation_pairs (
    run_ref VARCHAR(120) NOT NULL,
    evaluation_item_ref VARCHAR(160) NOT NULL,
    predicted_tier SMALLINT,
    reference_tier SMALLINT,
    prediction_state VARCHAR(40) NOT NULL,
    reference_state VARCHAR(40) NOT NULL,
    label_provenance_ref VARCHAR(80) NOT NULL,
    prediction_policy_version VARCHAR(80),
    adjudication_evidence_ref VARCHAR(160),
    PRIMARY KEY (run_ref, evaluation_item_ref),
    FOREIGN KEY (run_ref, evaluation_item_ref)
      REFERENCES label_quality.sampled_items(
        run_ref, evaluation_item_ref
      ),
    CHECK (predicted_tier IS NULL OR predicted_tier BETWEEN 0 AND 3),
    CHECK (reference_tier IS NULL OR reference_tier BETWEEN 0 AND 3),
    CHECK (prediction_state IN (
      'ASSIGNED', 'UNKNOWN', 'STALE', 'REVIEW_PENDING'
    )),
    CHECK (reference_state IN (
      'CONCLUSIVE', 'CONTESTED', 'UNREVIEWABLE', 'REVIEW_PENDING'
    ))
);

CREATE TABLE label_quality.reviewer_annotations (
    run_ref VARCHAR(120) NOT NULL,
    evaluation_item_ref VARCHAR(160) NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    tier SMALLINT,
    guideline_version VARCHAR(80) NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    safe_reason_ref VARCHAR(160),
    PRIMARY KEY (run_ref, evaluation_item_ref, reviewer_ref),
    FOREIGN KEY (run_ref, evaluation_item_ref)
      REFERENCES label_quality.sampled_items(
        run_ref, evaluation_item_ref
      ),
    CHECK (tier IS NULL OR tier BETWEEN 0 AND 3)
);

CREATE TABLE label_quality.coverage_snapshots (
    snapshot_ref VARCHAR(160) PRIMARY KEY,
    population_scope_ref VARCHAR(160) NOT NULL,
    discovered_eligible_items BIGINT,
    current_labeled_items BIGINT,
    unknown_items BIGINT,
    unsupported_items BIGINT,
    inventory_evidence_ref VARCHAR(160),
    observed_at TIMESTAMPTZ NOT NULL,
    CHECK (discovered_eligible_items IS NULL OR
      discovered_eligible_items >= 0),
    CHECK (current_labeled_items IS NULL OR
      current_labeled_items >= 0)
);
~~~

### Vì sao nhiều bảng?

**evaluation_runs** cố định snapshot/version và phương pháp. **sampled_items** có cả những đối tượng unsupported/unreviewable để không mất visibility. **evaluation_pairs** chỉ chứa tier numeric và trạng thái, không raw value; **reviewer_annotations** giữ lựa chọn độc lập phục vụ disagreement; **coverage_snapshots** đo đối tượng được khám phá, không chỉ những items đã review.

### Nhiều category labels cần bảng khác

Schema trên minh họa **single-label ordinal tier**. Một classifier phát hiện đa nhãn cần **predicted_categories** và **reference_categories** (run_ref, item_ref, category_ref, version/state) và query micro/macro metrics theo label universe. Không nhét multi-label result thành một string tier hoặc tự dùng confusion matrix 4×4 cho multi-label categories.

### Những invariant production cần enforce

- **Object version and reference binding:** prediction của V2 không được so với reference V1 nếu chưa có approved mapping.
- **Evaluation immutable after review:** corrections tạo revision/new run, không overwrite không audit.
- **Reviewer authorization:** reviewer không tự đọc data ngoài tenant/purpose; adjudicator không phải mọi analyst.
- **State consistency:** reference_state CONCLUSIVE cần reference_tier hợp lệ; ngược lại reject/invalid.
- **Sample weights:** chỉ dùng weights có nguồn từ probability sample/design; không cho client nộp tùy ý.
- **Audit/privacy:** safe evidence refs, log exports của registry và retention.

## 26. SQL: confusion matrix, accuracy và underclassification

### 26.1. Tập conclusive comparable pairs

~~~sql
WITH comparable AS (
  SELECT p.predicted_tier, p.reference_tier
  FROM label_quality.evaluation_pairs AS p
  JOIN label_quality.evaluation_runs AS r
    ON r.run_ref = p.run_ref
  JOIN label_quality.sampled_items AS i
    ON i.run_ref = p.run_ref
   AND i.evaluation_item_ref = p.evaluation_item_ref
  WHERE p.run_ref = :approved_run_ref
    AND r.run_state IN ('READY_FOR_REVIEW', 'REVIEWED')
    AND p.reference_state = 'CONCLUSIVE'
    AND p.prediction_state = 'ASSIGNED'
    AND p.reference_tier IS NOT NULL
    AND p.predicted_tier IS NOT NULL
    AND i.inspection_state = 'INSPECTED'
)
SELECT
    reference_tier, predicted_tier, COUNT(*) AS item_count
FROM comparable
GROUP BY reference_tier, predicted_tier
ORDER BY reference_tier, predicted_tier;
~~~

Chỉ báo confusion matrix trên **sample conclusive/inspected**. Những items UNKNOWN, PENDING và UNSUPPORTED phải có **sample coverage report riêng**, không bị xóa khỏi dashboard vì accuracy đẹp hơn.

### 26.2. Tổng hợp ordinal errors

~~~sql
WITH comparable AS (
  SELECT p.predicted_tier, p.reference_tier
  FROM label_quality.evaluation_pairs AS p
  JOIN label_quality.sampled_items AS i
    ON i.run_ref = p.run_ref
   AND i.evaluation_item_ref = p.evaluation_item_ref
  WHERE p.run_ref = :approved_run_ref
    AND p.reference_state = 'CONCLUSIVE'
    AND p.prediction_state = 'ASSIGNED'
    AND i.inspection_state = 'INSPECTED'
    AND p.predicted_tier IS NOT NULL
    AND p.reference_tier IS NOT NULL
)
SELECT
    COUNT(*) AS comparable_items,
    COUNT(*) FILTER (
        WHERE predicted_tier = reference_tier
    ) AS exact_matches,
    COUNT(*) FILTER (
        WHERE predicted_tier < reference_tier
    ) AS underclassified,
    COUNT(*) FILTER (
        WHERE predicted_tier > reference_tier
    ) AS overclassified,
    COUNT(*) FILTER (
        WHERE reference_tier = 3 AND predicted_tier < 3
    ) AS restricted_misses,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE predicted_tier = reference_tier
      ) / NULLIF(COUNT(*), 0), 2
    ) AS accuracy_percent,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE predicted_tier < reference_tier
      ) / NULLIF(COUNT(*), 0), 2
    ) AS underclassified_percent
FROM comparable;
~~~

Nếu run sampling_method=RISK_ENRICHED, accuracy_percent chỉ đúng **trên mẫu giàu rủi ro**. Cần probability sampling/design weights và confidence để báo population accuracy. Nếu sample frame không bao phủ AI outputs/archives, còn blind spots dù SQL đúng.

## 27. SQL: per-class precision/recall, coverage và disagreement

### 27.1. One-vs-rest metrics cho bốn tier

~~~sql
WITH tiers(tier) AS (
    VALUES (0), (1), (2), (3)
),
pairs AS (
    SELECT p.predicted_tier, p.reference_tier
    FROM label_quality.evaluation_pairs AS p
    JOIN label_quality.sampled_items AS i
      ON i.run_ref = p.run_ref
     AND i.evaluation_item_ref = p.evaluation_item_ref
    WHERE p.run_ref = :approved_run_ref
      AND p.reference_state = 'CONCLUSIVE'
      AND p.prediction_state = 'ASSIGNED'
      AND i.inspection_state = 'INSPECTED'
      AND p.predicted_tier IS NOT NULL
      AND p.reference_tier IS NOT NULL
),
counts AS (
    SELECT
        t.tier,
        COUNT(*) FILTER (
          WHERE p.reference_tier = t.tier
            AND p.predicted_tier = t.tier
        ) AS tp,
        COUNT(*) FILTER (
          WHERE p.reference_tier <> t.tier
            AND p.predicted_tier = t.tier
        ) AS fp,
        COUNT(*) FILTER (
          WHERE p.reference_tier = t.tier
            AND p.predicted_tier <> t.tier
        ) AS fn
    FROM tiers AS t
    CROSS JOIN pairs AS p
    GROUP BY t.tier
)
SELECT tier, tp, fp, fn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)
      AS precision_percent,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)
      AS recall_percent,
    ROUND(100.0 * 2 * tp / NULLIF(2 * tp + fp + fn, 0), 2)
      AS f1_percent
FROM counts
ORDER BY tier;
~~~

**CROSS JOIN** ở đây có chủ đích: mỗi pair được xét trong one-vs-rest table của mỗi tier. Không lấy COUNT(*) của toàn CROSS JOIN làm tổng items. Nếu không có comparable pairs, counts và rates có thể không có dữ liệu; metric pipeline phải báo **NO_DATA**, không tự cho rằng recall 100%.

### 27.2. Coverage của population

~~~sql
SELECT
    population_scope_ref,
    discovered_eligible_items,
    current_labeled_items,
    unknown_items,
    unsupported_items,
    ROUND(
      100.0 * current_labeled_items
      / NULLIF(discovered_eligible_items, 0), 2
    ) AS labeled_coverage_percent
FROM label_quality.coverage_snapshots
WHERE snapshot_ref = :approved_population_snapshot_ref;
~~~

Trong cùng scope phải kiểm tra **current_labeled_items không double-count và không lớn hơn discovered_eligible_items**. Nếu counts NULL do discovery incomplete thì metric không hợp lệ để công bố; ghi **NO_DATA/UNKNOWN**, không điền 0.

### 27.3. Tìm reviewer disagreement

~~~sql
SELECT
    run_ref,
    evaluation_item_ref,
    COUNT(*) FILTER (WHERE tier IS NOT NULL)
      AS reviewer_count_with_tier,
    COUNT(DISTINCT tier) FILTER (WHERE tier IS NOT NULL)
      AS distinct_reviewed_tiers
FROM label_quality.reviewer_annotations
WHERE run_ref = :approved_run_ref
GROUP BY run_ref, evaluation_item_ref
HAVING COUNT(*) FILTER (WHERE tier IS NOT NULL) >= 2
   AND COUNT(DISTINCT tier) FILTER (WHERE tier IS NOT NULL) > 1;
~~~

Query này chỉ trả **disagreement cases**, không phải denominator cho disagreement rate. Muốn tính rate, phải lấy **toàn bộ double-reviewed comparable items**, kể cả đồng thuận. Phân tầng theo guideline version và giữ reference metadata của điều kiện review.

## 28. Java/Spring Boot: service tính quality metrics có kiểm tra phiên bản

Backend có thể đọc **evaluation pairs đã thẩm định** từ restricted registry và tính aggregate counts. Không đưa raw customer records vào analytics. Đoạn Java chỉ minh họa kiến trúc, **không biên dịch độc lập**.

### DTO không chứa field value

~~~java
package com.example.labelquality;

public enum SensitivityTier {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

public record ConclusiveTierPair(
    String itemRef,
    SensitivityTier referenceTier,
    SensitivityTier predictedTier,
    String taxonomyVersion,
    String sourceSnapshotRef,
    String referenceVersion
) {}

public record TierQualityCounts(
    long comparableItems,
    long correct,
    long underclassified,
    long overclassified,
    long restrictedTruePositive,
    long restrictedFalseNegative,
    long restrictedFalsePositive,
    String evaluationRunRef
) {}
~~~

### Service aggregation minh họa

~~~java
package com.example.labelquality;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class LabelAccuracyEvaluationService {

    private final ApprovedEvaluationRegistry runs;
    private final ConclusiveLabelPairRepository pairs;
    private final ProtectedQualityMetricWriter metrics;

    public LabelAccuracyEvaluationService(
        ApprovedEvaluationRegistry runs,
        ConclusiveLabelPairRepository pairs,
        ProtectedQualityMetricWriter metrics
    ) {
        this.runs = runs;
        this.pairs = pairs;
        this.metrics = metrics;
    }

    public TierQualityCounts evaluate(
        TrustedEvaluationActor actor,
        String approvedRunRef
    ) {
        VerifiedEvaluationScope scope =
            runs.requireApprovedCurrentScope(actor, approvedRunRef);

        List<ConclusiveTierPair> reviewed =
            pairs.readOnlyComparablePairs(scope);

        long correct = 0;
        long under = 0;
        long over = 0;
        long tp = 0;
        long fn = 0;
        long fp = 0;

        for (ConclusiveTierPair pair : reviewed) {
            runs.requirePairMatchesApprovedVersions(scope, pair);
            int reference = pair.referenceTier().ordinal();
            int predicted = pair.predictedTier().ordinal();

            if (reference == predicted) correct++;
            if (predicted < reference) under++;
            if (predicted > reference) over++;

            boolean realRestricted =
                pair.referenceTier() == SensitivityTier.RESTRICTED;
            boolean assignedRestricted =
                pair.predictedTier() == SensitivityTier.RESTRICTED;

            if (realRestricted && assignedRestricted) tp++;
            if (realRestricted && !assignedRestricted) fn++;
            if (!realRestricted && assignedRestricted) fp++;
        }

        TierQualityCounts report = new TierQualityCounts(
            reviewed.size(), correct, under, over, tp, fn, fp, approvedRunRef
        );

        // Publish safe counts, not raw field content or sample IDs.
        metrics.storeScopedCountsAndSampleMetadata(scope, report);
        return report;
    }
}
~~~

### Implementation và giới hạn

Các lớp **ApprovedEvaluationRegistry, ConclusiveLabelPairRepository, ProtectedQualityMetricWriter, TrustedEvaluationActor và VerifiedEvaluationScope** là abstractions cần triển khai. Production cần **authentication, RLS/tenant/record permissions, sampling weights và confidence intervals, source version locks, multi-label support, idempotency, distributed consistency, safe audit và error handling**.

### Enum ordinal không nên thành contract lâu dài

Ví dụ dùng ordinal để minh họa tier order. Trong production, không serialize ordinal của enum hoặc giả thứ tự enum mãi mãi ổn định. Sử dụng **policy-controlled explicit tier ranks** theo taxonomy version; nếu bổ sung một tier ở giữa, historical metrics và control mappings phải được migrate/review.

### Không biến prediction thành quyền truy cập

Service metric chỉ đánh giá **nhãn đã gắn**, không cấp phép egress. Authorization phải do **PDP/PEP** kiểm tra với verified source/tenant/purpose/recipient, kể cả model confidence rất cao. Nếu reviewer cần raw context, mở qua **protected annotation workflow**, không log raw object khi service tính toán gặp exception.

## 29. Label accuracy trong CI/CD và release gate

Khi deploy rule engine, classifier, taxonomy mapping, policy-as-code hoặc data connector, một thay đổi nhỏ có thể khiến **Restricted bị gắn Internal**, làm giảm DLP enforcement dù hệ vẫn hoạt động bình thường. Label accuracy cần vào **release validation**, với acceptance criteria dựa trên risk, không chỉ training score.

### Pipeline đề xuất

~~~mermaid
flowchart TD
    PR["Classifier/rule/taxonomy change"] --> T["Static policy and schema validation"]
    T --> S["Synthetic & locked sensitive challenge tests"]
    S --> HOLD["Holdout reference evaluation"]
    HOLD --> MET["Accuracy, critical underclass, per-tier recall, coverage"]
    MET --> G{"Meets versioned approval gates?"}
    G -- "No" --> STOP["Block release / review / revert candidate"]
    G -- "Yes" --> CAN["Canary deployment on approved low-risk scope"]
    CAN --> OBS["Monitor label drift, unknowns and downstream controls"]
    OBS --> REVIEW{"High-impact regressions?"}
    REVIEW -- "Yes" --> STOP
    REVIEW -- "No" --> DEP["Review staged wider rollout"]
    DEP --> AUD["Record versions, evidence and owner"]
~~~

### Nhóm gate nên tách độc lập

| Gate | Điều kiện | Fail behavior |
| --- | --- | --- |
| **Schema/taxonomy compatibility** | Nhãn và version hợp lệ, không mapping nhầm tier. | Reject invalid rule/migration. |
| **Locked holdout correctness** | So sánh prediction/reference trên đúng data version. | Release block hoặc expert review. |
| **Critical sensitive recall** | Không bỏ qua Restricted/active secrets theo target và confidence thích hợp. | Escalate high-risk regression, no silent allow. |
| **Unknown/unscannable coverage** | New formats, nested fields được nhận biết/flag. | Quarantine/review và no false Public. |
| **Manual override governance** | Downgrade có lý do, authority, expiry. | Deny unsupported label downgrade. |
| **Propagation tests** | Export/copy/AI-derived labels và policy controls. | Stop unsafe onward sharing. |
| **No raw training/evaluation spill** | Logs/artifacts không mang raw customer values. | Quarantine artifacts, incident response. |
| **Monitoring comparability** | Version, sampling/baseline và metric definitions rõ. | Không gắn improvement claim thiếu evidence. |

### Không coi zero critical FN trong test là tuyệt đối an toàn

Một synthetic corpus 50 cases có thể không bắt trường hợp mới/rarer production patterns. Gate có thể đòi **zero observed critical underclassification in locked regression corpus** và **minimum restricted recall lower-confidence bound** trên reference sample đủ lớn; đồng thời cần **runtime DLP, unknown-label default safeguards, drift monitoring và incident feedback**. Không phát biểu “classifier không thể miss secret”.

### Shadow evaluation và canary

Trước thay model, chạy **old và new classifier** trên cùng **approved test/locked reference scope**, so **per-class confusion và changed assignments**. Nếu mới label ít Restricted hơn đáng kể, không suy automatically đó là giảm false positives; review **new Restricted misses**. Trong canary release, theo dõi **unknown source objects, field contract mismatches, DLP prevention decisions, label override spikes**.

### Quy tắc rollback

Rollback classifier không được **xóa lịch sử các labels đã ghi/nhãn ở derived copies**. Nếu phiên bản lỗi từng mở quyền chia sẻ, cần **downstream impact review**; rollback code không thu hồi CSV, email hoặc vendor copies đã phát sinh. Giữ **label assignment version lineage** và phối hợp copy/deletion/incident workflows.

## 30. Dashboard Label accuracy theo vai trò và mục tiêu

Một dashboard cho data governance nên hiển thị **overall accuracy trong sample đúng scope + per-class recall/precision + coverage + drift + critical errors + downstream control outcomes**, kèm **sampling validity và known gaps**.

| Người dùng | Điều cần quyết định | Ưu tiên hiển thị |
| --- | --- | --- |
| **Data owner** | Những fields/datasets cần review, label-to-purpose mapping? | Per-source misclassifications, unknowns, overdue reviews. |
| **Security/privacy** | Có bỏ sót Restricted/secret và mở nhầm sharing? | Critical underclassification, current controls/incident impact. |
| **ML/classification engineers** | Rule/model mới có tốt hơn trên holdout? | Confusion matrices, per-category F1, calibration, drift, confidence. |
| **Data governance** | Taxonomy và owners hoạt động đều? | Label coverage, freshness, inter-reviewer agreement, policy exceptions. |
| **SRE/platform** | Scanner/ingestion có bị mất nguồn? | Discovery/inspection coverage, job failures, latency, unsupported formats. |
| **Audit/compliance** | Kết quả có evidence, reviewer, versions và hạn chế rõ? | Reference provenance, sample design, approvals và change history. |
| **Executive risk** | Rủi ro có giảm thật, đầu tư vào đâu? | Risk-tier trend, critical gaps, cleanup owners, method confidence. |

### Trang tổng quan đề xuất

1. **Phạm vi:** source inventory snapshot, evaluation window, taxonomy/model versions, metric-definition version.
2. **Coverage:** discovered items, labeled, unknown, unsupported, stale, unreviewable.
3. **Accuracy on reviewed sample:** numerator/denominator, confidence/sampling method, compare-only cohorts.
4. **Per-tier results:** especially Restricted recall/precision and severity of underclassification.
5. **Category metrics:** secret, identity, financial, contact, free-text, media/OCR, derived AI outputs.
6. **Ordinal confusion matrix:** Public/Internal/Confidential/Restricted; highlight underclassification direction.
7. **Reviewer quality:** disagreement, adjudication backlog, overrides, policy ambiguity.
8. **Drift/timeline:** schema/model/policy rollout, source change, label downgrade, new recipients.
9. **Downstream impact:** DLP/field-sharing failures, masking misses, retention and copy control gaps.
10. **Remediation:** owners, due dates, verified fixes, residual risk và open UNKNOWN.

### Bảng scorecard minh họa

| Metric | Giá trị synthetic | Diễn giải |
| --- | --- | --- |
| **Discovered eligible fields** | 10.000 | Frame đã kiểm kê trong scope. |
| **Currently labeled fields** | 8.000 | Coverage 80%; 2.000 chưa có nhãn current. |
| **Conclusive evaluated items** | 1.000 | Mẫu risk-enriched, không đại diện production. |
| **Exact tier matches** | 820 | Sample accuracy 82%. |
| **Underclassified** | 105 | Cần review policy/impact theo tier. |
| **Overclassified** | 75 | Cần đánh giá operational friction. |
| **Restricted recall** | 220/270 ≈ 81,48% | Có 50 Restricted bị bỏ lỡ trên sample. |
| **Reference unknown** | 25 | Không đưa vào conclusive accuracy. |
| **Unsupported** | 15 | Scan/review coverage cần cải thiện. |
| **Critical downstream control failures** | Chưa đánh giá | Không suy bằng zero từ label metrics. |

**Không nhân 80% coverage với 82% sample accuracy để báo 65,6% mọi fields đã đúng.** Hai tập này khác định nghĩa và sampling design. Muốn suy toàn population phải đảm bảo comparable units, representative estimates và xử lý missing/unknown bias.

### Biểu đồ không được lộ identity

Một dashboard phân nhóm theo 1 người, một khách hoặc một tenant nhỏ có thể tiết lộ data sensitivity. Dùng **aggregation, suppression, k-anonymity-like minimum group sizes như một control trình bày nếu phù hợp, restricted drill-down và safe evidence refs**; không tuyên bố một threshold nhóm tự biến personal data thành anonymous.

## 31. Giám sát xu hướng Label accuracy và metric integrity

Label accuracy cũng có thể bị **cải thiện giả** do thay đổi sample, label policy, reviewer, đơn vị hoặc việc loại các items khó khỏi evaluation. Monitoring phải chống **gaming và accidental bias**.

| Hiện tượng | Kết luận sai dễ gặp | Kiểm tra |
| --- | --- | --- |
| **Mẫu chỉ chứa documents dễ đọc** | “Accuracy tăng 90→99%”. | Unsupported/OCR/hidden content frame có bị loại không? |
| **Rà soát ít Restricted hơn** | FN count giảm. | Reference Restricted denominator có giảm không? |
| **Reviewer đổi guideline** | Model improved. | Reference/taxonomy version comparability. |
| **Model abstains nhiều hơn** | Wrong predictions giảm. | Auto-assignment coverage, unknown/review backlog. |
| **Inheritance default gắn mọi asset** | Coverage 100%. | Content-level correctness và unexpected Restricted. |
| **Giảm sensitivity detector** | FP rate giảm. | Critical recall/canary FN, unknown coverage. |
| **Manual overrides tăng** | Model accuracy cao hơn sau corrections. | Raw prediction vs effective assigned label và override burden. |
| **Missing source/connector** | Fewer mislabeled objects. | Inventory/telemetry coverage and source heartbeat. |
| **New vendor copy not included** | All current labels good. | Copy lineage, derived output labeling and recipient coverage. |
| **Re-evaluation on tuning set** | Held-out accuracy tốt giả. | Locked evaluation partition and leakage checks. |
| **Scope shifts between weeks** | Aggregate trend đảo chiều. | Segmented and cohort-fixed rates, documented population changes. |

### Phân tích trước–sau phải có cohort ổn định

Khi rollout model V6, nên có **frozen evaluation set** (đánh giá thay đổi thuật toán), **fresh probability sample** (đánh giá production hiện tại) và **high-risk challenge corpus** (regression). Chúng trả lời câu hỏi khác nhau. Mỗi chart phải nêu tập dữ liệu, policy/version, cohort và confidence; không vẽ 3 nguồn khác nhau trên một đường có tên “accuracy trend” mà không phân biệt.

### KPI có thể bị tối ưu sai

Nếu chỉ thưởng “accuracy 99%”, team có thể **gắn nhãn lớp phổ biến**, bỏ high-risk cases hoặc không nhận unsupported content. Balanced scorecard nên gồm **coverage, critical recall/underclassification, review backlog, downstream control tests, reviewer reliability và cost of overclassification**. Mục tiêu là bảo vệ dữ liệu và tạo kiểm soát đúng, không phải đẹp chart.

### Đặt ngưỡng theo rủi ro

Threshold **exact accuracy ≥ X** chỉ là một kiểm tra. Với secret/identity document, cần **critical no-release when unknown/missed** theo policy; với low-risk internal documentation, có thể ưu tiên giảm overclassification và review workload. Các ngưỡng phải đi kèm **sample size, CI, data format/channel và owner approval**.

## 32. Ma trận kiểm thử Label accuracy từ annotation đến policy

Bộ test này phải được thực hiện trên **synthetic/approved reference fixtures**; các tình huống high-risk nên có **restricted reviewer workbench** hoặc fabricated content mang đặc điểm cần kiểm tra, không gửi real credential hay hồ sơ khách hàng tới môi trường test. Kiểm thử phân biệt **kết quả tính metric, chất lượng nhãn, kiểm soát downstream và những nơi không quan sát được**.

| Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Empty sample** | Evaluation run không có comparable reference pairs. | Accuracy NO_DATA, không mặc định 100%. |
| **No positive Restricted** | Reference sample không chứa Restricted. | Restricted recall NO_POSITIVE_REFERENCE, không 0/100 bịa. |
| **No predicted Restricted** | Không prediction nào là Restricted. | Restricted precision undefined nếu TP+FP=0, recall theo reference nếu có. |
| **One-class dominance** | 99% Public, bỏ sót đa số Restricted. | Accuracy cao nhưng per-tier recall/critical FN báo rõ. |
| **Perfect small sample** | 10/10 labels đúng. | 100% observed sample; n và CI/limitation hiển thị. |
| **Multiclass matrix** | 1.000 items với 4-tier matrix mục 9. | 820 correct, 105 under, 75 over, Restricted recall 220/270. |
| **Restricted-to-Public** | Model gắn Public cho active synthetic-secret case. | Critical FN, no unsafe release và policy review. |
| **Restricted-to-Confidential** | Sai một tier. | Underclassified và impact review, không tính correct. |
| **Public-to-Restricted** | Non-sensitive document bị nâng tier. | Overclassification, false-positive/business impact metrics. |
| **Tier ordinal migration** | Taxonomy thêm mức giữa Confidential và Restricted. | Versioned order mapping, no implicit enum ordinal reuse. |
| **Label renamed** | CONFIDENTIAL đổi display text nhưng semantic không đổi. | Canonical ID/version mapping, không báo model drift giả. |
| **Same item different versions** | Prediction file V2, reference file V1. | Incomparable/hold, không join tùy tiện qua ID. |
| **Same object ID across tenants** | Tenant A/B cùng object_ref. | Trusted tenant/source/version scope, no cross-tenant mix. |
| **Reference contested** | Hai reviewers bất đồng, chưa adjudicate. | Reference CONTESTED, exclude exact accuracy và count review gap. |
| **Reference unreadable** | Password-encrypted PDF. | UNREVIEWABLE/UNSUPPORTED, không ép Public. |
| **Reviewer sees only preview** | PDF visible không chứa text ẩn có PII. | Reference quality limitation/extra inspection, no unsafe clean. |
| **Two reviewers agree but wrong** | Cùng bỏ qua business purpose Restricted. | Guideline owner challenge review; agreement không đồng nghĩa correct. |
| **Different guideline versions** | Reviewer A dùng v3, B dùng v5. | Explicit version conflict, no unqualified disagreement rate. |
| **Risk-enriched sample** | 80% Restricted synthetic fixtures. | Sample-scoped accuracy, không suy prevalence production. |
| **Probability sample weights** | Strata có inclusion probabilities khác nhau. | Population metric theo design weights, unweighted sample riêng. |
| **Unknown sampling frame** | Data inventory không thấy unstructured files. | Coverage gap, no enterprise accuracy claim. |
| **Nonresponse selection** | Chỉ files dễ đọc được đánh giá. | Unreviewable counts/limitations và bias review. |
| **Confidence calibration** | Model confidence 0,95 nhưng 20% sai. | Reliability calibration warning, no auto-pass. |
| **Selective classifier** | Model auto-assign chỉ 30%, abstain 70%. | Report selective accuracy + auto coverage + review backlog. |
| **Manual override** | Owner hạ Restricted xuống Public không lý do. | Deny/require reviewed authority, audit override. |
| **Override expiry** | Exception hết hạn nhưng label vẫn giữ thấp. | Drift/re-review, fail-closed per policy. |
| **Model drift** | New source text distribution after release. | Review new cohort, compare versions, canary regression. |
| **Policy drift** | New purpose requires Confidential protection. | Policy-to-label mapping review, not unchanged label assumption. |
| **New JSON path** | Metadata có nested phone mới. | Unknown field detection, no auto sharing, label review. |
| **CSV export** | Original DB field label không đi theo CSV. | Propagation failure, export/download controls. |
| **Hidden spreadsheet** | Hidden sheet có synthetic identity data. | File-level classification includes hidden content. |
| **PDF visual overlay** | Black rectangle che chữ nhưng text layer còn. | Actual content scan, Restricted label and redaction failure. |
| **Image EXIF** | Image đã crop nhưng GPS tag còn. | Metadata-sensitive label/risk review. |
| **Audio transcript** | Transcript redacted, raw audio vẫn chứa fake name. | Independent modality label, not safe by transcript alone. |
| **AI output** | Summary suy ra sensitive financial state. | Classify derived output, lineage and recipient policy. |
| **Vector index** | Embedding/index có retrieval link tới contact. | Reidentification/access/risk review, no blind declassification. |
| **Source deletion** | Business record đã hết hạn nhưng label audit còn. | Evaluate retention/purpose of metadata; no raw shadow copy. |
| **Backup restore** | Old copy có nhãn đã lỗi thời. | Reconcile current policy/deletion before serving. |
| **Subprocessor copy** | SaaS search index gắn Internal trong khi content Confidential. | Copy-level label propagation review and remediation. |
| **DLP monitor-only** | Label đúng Restricted nhưng rule không enforce. | Classification accuracy vs control gap independent. |
| **DLP agent offline** | Không alert trên channel không inspect. | Coverage GAP, không suy labels an toàn. |
| **Wrong field contract** | Label đúng Confidential nhưng 30 fields gửi thay 5. | Purpose-to-field violation dù classifier đúng. |
| **Cross-tenant policy** | Customer A đọc Confidential của tenant B. | Authorization fail dù nhãn đúng. |
| **Multi-label partial** | Reference {EMAIL,PHONE,SECRET}, prediction {EMAIL,FINANCIAL}. | TP=1, FP=1, FN=2, exact set mismatch, proper F1. |
| **Multi-label label universe** | Một category mới thêm vào taxonomy. | Versioned universe, avoid incomparable Hamming scores. |
| **Hierarchy partial match** | Reference BANK_ACCOUNT, prediction FINANCIAL. | Hierarchy-aware metric partial, child-label control still fail. |
| **Severe rare miss** | 1 real sensitive class missed trong 10.000 easy items. | Hard critical gate and separate FN evidence. |
| **Labels incorrectly inherited** | Bucket Internal chứa secret token trong file. | Content override/Restricted review, no inherited pass. |
| **Repeated items** | Same document appears as file, preview and backup. | Unit/snapshot/dedup semantics explicit, no hidden double count. |
| **Ground truth leaked to training** | Classifier memorizes exact holdout. | Lock/test separation, report invalidation. |
| **Metric window shift** | Yesterday's reference applied after source edit. | Snapshot/time compatibility validation. |
| **Backfilled correction** | Reviewer changes label after incident review. | Versioned correction and reported metric revision. |
| **Small protected cohort** | A sensitive tenant contains 1 relevant document. | Safe aggregation/suppression và role-limited drill-down. |
| **Unknown field count** | Label inventory reports 0 unknown because discovery broke. | Inventory/inspection health gate, no false 100% coverage. |
| **New detector rollout** | Restricted predictions increase suddenly. | Version annotations and sample/precision/recall checks. |
| **Label policy disabled** | Content classifier runs but downstream policy ignores label. | Label-to-control integration test fails. |
| **Log raw evidence** | Review error in full sensitive value. | No raw value in general logs/artifacts. |
| **Unsafe test corpus** | Production customer dump used to test classifier. | Reject unapproved fixtures, use synthetic/protected review. |
| **QA fixture provenance** | Synthetic string mistakenly labeled real PII incident. | Provenance-aware review, not blanket suppress. |
| **Over-retention of references** | Annotation store keeps raw evidence forever. | TTL/hold/backup lifecycle validation. |
| **Aggregate impact** | Tiny cohort with exact salary/address crosses vendor. | Disclosure/linkability review separate from exact tier accuracy. |
| **Critical incident found** | Confirmed sharing caused by earlier label downgrade. | Label revision, copy impact, IAM/DLP/retention remediation. |
| **Performance regression** | More detailed classifier causes timeout and scan bypass. | Throughput/failure-mode tests, no silent Public fallback. |
| **Source unreachable** | Classification job cannot query required source. | UNKNOWN/RETRY as authorized, not empty dataset=perfect. |
| **Reviewer privilege abuse** | Analyst opens unrelated source sample via evaluation tool. | Case-scoped IAM and audit-of-audit. |
| **Inconsistent policy scope** | One jurisdiction/business unit uses different taxonomy. | Explicit policy scope/version, no global assumption. |

### Kiểm tra cả số liệu lẫn hậu quả

Một test underclassification phải xác nhận **(a) reference/prediction mismatch**, **(b) metric/risk finding và version đúng**, **(c) rule của hệ downstream không vô tình cho phép egress**. Lỗi metric có thể khiến dashboard bỏ qua một misclassification, còn lỗi PEP có thể khiến data bị chia sẻ dù metrics đúng.

### Những tests không chạy trực tiếp trên production

Dùng **synthetic canaries, sanitized fixtures hoặc restricted approved sample workspace**; không tung active API tokens, identity documents hoặc sensitive customer data vào external DLP/SaaS chỉ để tạo điều kiện TP/FN. Với những vùng cần quan sát production thật, dùng **minimal access và metadata-only report**, không tạo bản copy ngoài mục đích.

## 33. Gherkin: acceptance criteria cho Label accuracy

~~~gherkin
Feature: Accurate, current and risk-aware data classification labels

  Scenario: Label coverage is reported independently from accuracy
    Given the discovered inventory contains one thousand eligible fields
    And six hundred fields have current effective labels
    And a reviewed sample of labeled fields contains ninety correct out of one hundred
    When the classification quality dashboard is generated
    Then field label coverage is reported as sixty percent
    And reviewed sample accuracy is reported as ninety percent
    And no unsupported whole-population correctness claim is made

  Scenario: High overall accuracy cannot hide critical Restricted misses
    Given a trusted reference sample has forty Restricted objects
    And the classifier correctly assigns Restricted to twenty of them
    And the sample includes many correctly classified non-Restricted objects
    When the evaluation report is produced
    Then Restricted recall is fifty percent
    And the high overall accuracy does not satisfy the critical recall gate

  Scenario: An object with no supported label is not assumed Public
    Given an encrypted file cannot be inspected
    And no conclusive human reference is available
    When the classification service evaluates sharing
    Then its label is marked unknown or unreviewable
    And the approved unknown-data handling policy is applied

  Scenario: Predictions and references use the same content version
    Given a document has been modified from version three to four
    And the reference label applies only to version three
    When an evaluator compares version four predictions
    Then the pair is marked incomparable until reviewed
    And the old reference is not silently reused

  Scenario: Review disagreement is preserved before adjudication
    Given two authorized reviewers independently assign different tiers
    When the annotation set is summarized
    Then reviewer disagreement is recorded
    And no conclusive reference label is invented before adjudication

  Scenario: Two reviewers agreeing does not prove the policy is correct
    Given both reviewers miss a hidden synthetic credential
    When a specialist discovers the concealed content
    Then the guideline and references are reassessed
    And prior agreement is not equated with classification correctness

  Scenario: A risk-enriched sample does not claim production prevalence
    Given a sample intentionally oversamples sensitive categories
    When macro and exact sample accuracy metrics are published
    Then the report identifies the sampling method and cohort
    And it does not infer overall population prevalence without valid weights

  Scenario: A zero denominator does not create an invented precision
    Given no conclusive sample item is predicted Restricted
    When Restricted precision is calculated
    Then the precision status is NO_PREDICTED_POSITIVE
    And no zero or perfect precision is silently assigned

  Scenario: Multi-label evaluation retains missing sensitive categories
    Given a reference item has email, phone and active secret categories
    And a prediction includes email and financial categories
    When multi-label metrics are computed
    Then email is true positive, phone and active secret are false negatives
    And financial is a false positive
    And exact-set accuracy is false for that item

  Scenario: A parent category match does not satisfy child control
    Given a value contains a synthetic bank account identifier
    And the model only predicts the parent financial category
    When the classification is used for field masking
    Then partial hierarchy credit may be recorded in evaluation
    And the bank-account-specific masking requirement is not bypassed

  Scenario: A stale manual downgrade requires reauthorization
    Given an owner previously downgraded an asset from Restricted to Internal
    And the downgrade's approved review period has expired
    When a new sharing request is evaluated
    Then the effective tier is revalidated under current policy
    And a stale override is not treated as permanent authority

  Scenario: Inherited labels do not hide a stronger child label
    Given an Internal storage bucket contains a synthetic secret canary
    When the content classifier inspects that object
    Then the object is flagged for stronger protection or review
    And bucket inheritance alone does not mark it safe

  Scenario: New schema fields trigger classification review
    Given an approved export contract covers five classified fields
    And the source schema adds a sensitive free-text field
    When the export integration prepares an updated payload
    Then the unknown field is excluded or the request is blocked
    And classification and purpose review is required

  Scenario: AI-derived text receives its own risk classification
    Given a support summarizer produces text with a sensitive inference
    When the derived output is stored or shared
    Then it is evaluated under current classification policy
    And it is not automatically declassified because the source was redacted

  Scenario: A correct label does not override tenant authorization
    Given a document has a correctly assigned Confidential label
    But a user belongs to a different tenant
    When the user requests that document
    Then tenant authorization denies the request
    And label accuracy is not treated as a permission grant

  Scenario: A label mistake has a separate downstream incident review
    Given a data field was underclassified before an external export
    When the field label is corrected
    Then the label quality metrics record the error and fix
    And possible recipient copies and actual exposure are assessed separately

  Scenario: Classifier confidence does not replace evaluation
    Given a model declares high confidence for a sample cohort
    But reference review finds errors in the cohort
    When a release gate evaluates that model version
    Then confidence calibration and critical underclassification are considered
    And high confidence alone does not automatically approve the release

  Scenario: Review-only accuracy includes its coverage limitations
    Given a classifier abstains on most objects
    And the few auto-assigned objects match their references
    When auto-assignment accuracy is reported
    Then auto-assignment coverage and manual review backlog are also reported
    And the report does not imply all objects were classified correctly

  Scenario: Classification evaluation does not leak the source sample
    Given a reviewed object contains a synthetic credential-like marker
    When the quality metrics are stored and dashboards produced
    Then only safe label, category, count and evidence references are stored generally
    And raw values are not echoed into ordinary logs, exports or reports

  Scenario: A policy version change is visible on trend charts
    Given the sensitivity taxonomy changes between two evaluations
    When weekly accuracy reports are compared
    Then the taxonomy and metric-definition versions are displayed
    And incompatible rates are not combined as one continuous trend

  Scenario: Rare sensitive errors cannot disappear into an average
    Given a candidate model improves Public accuracy
    But misses a newly discovered Restricted category
    When the deployment gate evaluates the model
    Then high-impact underclassification is reviewed independently
    And a better weighted overall score does not waive the failure

  Scenario: Backup restore does not re-enable obsolete label permissions
    Given an older backup contains a document with a stale Internal label
    And current rules require Restricted protection or deletion
    When the backup is restored into an isolated environment
    Then current classification, access and deletion decisions are reconciled
    And old permissions are not automatically reactivated

  Scenario: Vendor copy classification is checked independently
    Given a vendor search index retains a derived copy of a sensitive document
    When the source label is corrected or the source is deleted
    Then downstream copy labels and lifecycle actions are reviewed
    And source label correctness is not treated as proof that copies were deleted

  Scenario: One metric calculation does not alter source business data
    Given an authorized quality evaluator reads approved conclusive label pairs
    When confusion metrics are calculated
    Then source customer records and effective business permissions remain unchanged
    And only safe versioned evaluation results are recorded
~~~

Các scenario là **tiêu chí nghiệm thu mẫu**, không phải kiểm thử đã chạy. Cần gắn từng scenario với **synthetic fixture, reference rubric, trusted identities, expected metrics, control outcomes, evidence, run/version và negative side effects**. Không phải mọi dòng test đều chỉ cần unit test; source/tenant authorization, DLP và backup restore thường cần integration/system tests riêng trong môi trường cô lập.

## 34. Tình huống xuyên suốt: nhãn sai trên ticket và field trong nền tảng đa tenant

### 34.1. Bối cảnh

Một nền tảng quản lý đặt lịch và hỗ trợ khách hàng có các dữ liệu:

~~~text
customers:
  tenant_ref, customer_ref, full_name, email,
  phone, address, date_of_birth

bookings:
  booking_ref, customer_ref, tenant_ref,
  appointment_time, service_type, status

support_tickets:
  ticket_ref, customer_ref, tenant_ref,
  issue_category, internal_note, attachment_ref

audit_events:
  event_ref, tenant_ref, actor_ref,
  event_type, event_time, safe_resource_ref

downstream:
  support_processor, email_provider,
  analytics_warehouse, AI_summary_service,
  log_aggregator, test_data_environment
~~~

Data catalog đang áp **field-level labels** qua schema rules. Những field email/phone có nhãn Confidential; field internal_note do tên chứa “internal” nên model gán Internal. Nhưng trong thực tế, internal_note có thể chứa **số điện thoại, tình trạng sức khỏe, giấy tờ, token hoặc lời phàn nàn nhạy cảm**. File đính kèm có thể có **text layer, EXIF, OCR và nested content**.

### 34.2. Báo cáo đầu tiên gây hiểu lầm

Team trình bày:

~~~text
Assets with a label: 96%
Classifier accuracy: 97%
Conclusion: All customer information is appropriately protected.
~~~

Câu kết luận không hợp lệ. **Label coverage** không chứng minh correctness. **Accuracy** cần biết sample, ground truth và per-tier errors. Một mô hình có accuracy 97% vẫn có thể bỏ lỡ **50% Restricted** như mục 8. Nếu các fields nhạy cảm thường rơi vào 3% sai còn lại, mức rủi ro có thể lớn.

### 34.3. Audit data và annotation

Data owner lập một **reference run** trên hai nguồn:

1. **Representative sample** từ fields/documents có verified inventory snapshot, dùng tính overall confidence khi assumptions hợp lệ.
2. **Risk-enriched sample** gồm free text, AI summaries, OCR/PDF, secrets synthetic, newly added JSON paths và unlabeled documents.

Reference do **hai reviewers độc lập, adjudicator trong case cần thiết**; mọi items gắn source/taxonomy/content version, unknown/unreviewable được báo riêng. Không lấy prediction làm ground truth.

### 34.4. Kết quả mẫu rủi ro

Mô hình ban đầu tạo confusion matrix minh họa của mục 9:

| Chỉ số | Kết quả |
| --- | --- |
| Conclusive comparable items | 1.000 |
| Exact tier matches | 820 (82%) |
| Underclassified | 105 (10,5%) |
| Overclassified | 75 (7,5%) |
| Reference Restricted | 270 |
| Predicted Restricted correctly | 220 |
| Restricted recall | 220/270 ≈ 81,48% |
| Restricted missed | 50 |
| Sample method | Risk-enriched, không đại diện toàn population |

**Không suy 10,5% toàn production bị underclassified** từ mẫu này. Trong số 50 Restricted misses cần xem **misclassification direction**: nếu 2 Restricted bị gán Public và 8 Internal, đây là nhóm cần ưu tiên hơn nhiều lỗi Confidential→Restricted (overclassification).

### 34.5. Root cause

Điều tra phát hiện:

- Schema rule gắn **internal_note=Internal** dựa trên tên cột, không inspect content.
- Một **new nested field** được thêm vào metadata nhưng không được inventory/catalog scan.
- CSV export mất field-level label metadata nên downstream dùng default Internal.
- AI summary generator tạo **derived notes** nhưng classification không chạy lại trên output.
- Một số **PDF attachments** chỉ được scan preview, không có text-layer/metadata detection.
- Reviewers từng tranh cãi về cách xử lý support note chứa synthetic token; guideline chưa có example.
- Một **staging test dataset** giữ email thật nhưng field được ghi synthetic do process documentation sai.

Đây không phải một bug của “accuracy formula”; đó là **source discovery, content classification, propagation, policy mapping, test data provenance và review guidance** cùng có vấn đề.

### 34.6. Tác động đến một luồng chia sẻ

Giả sử Support AI connector được quyền nhận **issue_category, scoped_ticket_ref và redacted_issue_text**, nhưng một lần release gửi cả **internal_note, customer_email và attachment metadata**. Dù internal_note đã được gắn Restricted đúng đi nữa, **full DTO** vẫn vượt contract. Vì vậy remediation phải sửa **source projection và recipient permissions**, không chỉ tăng classifier sensitivity.

~~~mermaid
sequenceDiagram
    participant INV as Data inventory and labels
    participant REV as Restricted label review
    participant APP as Support service
    participant PDP as Purpose and field policy
    participant AI as Approved downstream processor
    participant IMP as Copy and incident reviewer
    INV->>REV: Sample stale Internal note label
    REV->>REV: Reference says Confidential/Restricted
    REV-->>INV: Corrected label with version and rationale
    APP->>PDP: Request support summary for one case
    PDP->>PDP: Verify tenant, purpose, fields and source label
    PDP-->>APP: Only approved redacted projection
    APP->>AI: Send minimized task-specific content if approved
    IMP->>AI: Reconcile older exports and derived copies when needed
    AI-->>IMP: Scoped receipt or declared/unknown lifecycle facts
    IMP->>INV: Update risk findings and verification status
~~~

### 34.7. Remediation theo nhiều tầng

1. **Sửa taxonomy/rubric**: Internal field name không phải content proof; ghi rule minimum tier theo category/context.
2. **Bổ sung field discovery**: nested JSON paths, attachments, OCR/text layer, new data sources.
3. **Reclassify impacted assets** bằng restricted reviewer workflow, không default Public/over-restrict mọi thứ vô hạn.
4. **Source-side projection**: export/AI chỉ nhận approved fields, unknown fields bị exclude.
5. **Classification propagation**: file/CSV/index/derived summary mang đúng effective label hoặc được review lại.
6. **DLP/control regression**: synthetic sensitive canaries, tenant isolation, JIT, field masking và no raw logs.
7. **Downstream impact**: những exports trước fix có thể tạo copies; xác minh observed/potential/unknown theo evidence, không giả đã xóa.
8. **Quản lý staging/test**: rebuild synthetic-only dataset hoặc approved masked dataset, cleanup raw copies.
9. **Versioned evaluation**: locked holdout, risk-enriched corpus, probability sample và confidence.
10. **Theo dõi drift**: source schema, business purposes, AI feature/settings, reviewer override và quarterly/triggered reviews theo risk.

### 34.8. Báo cáo sau sửa không được overclaim

Một báo cáo đúng có thể nói: **“Trong mẫu risk-enriched 1.000 items, accuracy ban đầu 82%, Restricted recall 81,48%; đã phát hiện nhiều trường hợp hạ nhãn ảnh hưởng chính sách chia sẻ. Đã sửa rule, thêm source-side projection và kiểm thử propagation. Các external copies cũ đang được đối soát; chúng tôi chưa thể xác nhận physical deletion cho những backups/offline exports chưa quan sát.”**

Không nên báo **“mọi data đã an toàn”** chỉ vì accuracy trên holdout tăng. Cần so **coverage, per-class recall, confirmed downstream violations, label-to-control integration và copy disposition**.

### 34.9. Khi nào cần mở incident?

Nếu nhãn bị hạ đã dẫn đến **unauthorized transfer, public link, active-secret exposure, cross-tenant disclosure hoặc processing ngoài mục đích**, cần dùng security/privacy incident process với owner có quyền. Một underclassified item chưa từng được gửi đi vẫn là **label control gap**, nhưng **không tự là confirmed exfiltration**. Tách **misclassification occurrence, exposure observed/potential, remediation and incident decision**.

## 35. Incident runbook cho critical label underclassification

Một detector mới báo **Restricted content bị gắn Public** trong các files đã chia sẻ. Cần xử lý cả **nhãn lẫn các hệ nhận** thay vì chỉ chạy lại classifier.

### Phase 1: xác minh và containment

1. Xác minh alert **source/taxonomy/model/label effective version**, không tin text do client tự khai.
2. Kiểm tra reference bằng **authorized specialist/owner**; nếu dữ liệu chưa inspect được, đánh dấu UNKNOWN thay vì “false alarm”.
3. Xác định scope **asset/version, owner, tenant, field paths, data categories và lineage**.
4. Nếu risk critical, tạm **restrict unsafe sharing/reveal/export** ở các PEP có thẩm quyền, chặn new duplicate copies.
5. Giữ **protected forensic evidence** vừa đủ, không copy raw customer files vào public incident ticket.
6. Kiểm tra **active credentials/secrets** và rotate/revoke khi có evidence cần thiết, không dùng raw token làm test.

### Phase 2: impact investigation

7. So sánh **label assignment/override history** và xác định khi nào nhãn sai bắt đầu có hiệu lực.
8. Tra **recent object access, export/share logs, DLP egress, API/ETL and partner receipts** theo phạm vi hỗ trợ.
9. Tìm **derived/subprocessor copies**: search/index, cache, AI outputs, logs, CI artifacts, backups, exports.
10. Phân biệt **observed reading/delivery**, **potential access** và **unknown coverage**.
11. Xác định **data subjects/tenants** bị ảnh hưởng bằng protected identity mapping; không kết luận từ aliases/fuzzy match.
12. Kiểm tra **valid retention/hold/purpose** trước deletion/restriction; một hold không cho phép reuse cho mục đích khác.

### Phase 3: sửa lỗi và kiểm chứng

13. Sửa **classification rule/model/policy**, đồng bộ field/derived labels và approvals.
14. Sửa **source DTO/field contract, authorization, masking/redaction, PEP configuration** nếu có lỗi downstream.
15. Gửi **scoped copy deletion/restriction/vendor follow-up**, theo dõi active/backup/external outcomes riêng.
16. Chạy **synthetic canary regression**, held-out evaluation, negative tests và coverage check.
17. Không phục hồi backup nhãn cũ mà chưa áp **current classification/deletion/purpose state**.
18. Ghi **root-cause, impacted versions, owners, severity, evidence, pending/unknowns và reassessment date**.

### Phase 4: báo cáo chính xác

Một incident report nên gồm **reviewed label error type, first-known bad version, affected logical objects, observed/potential transfers, recipients, policy guardrails, remediation, open evidence gaps**. Nếu vendor chỉ xác nhận DELETE accepted, không ghi “mọi bản copy physically purged”. Nếu chỉ có một lỗi trong sample, không suy tổng số lỗi population mà không có sampling inference.

### Audit-of-audit và quyền xem dữ liệu

Reviewer của incident có thể cần raw evidence, nhưng business dashboard chỉ cần **safe findings và evidence_ref**. Ghi ai xem, xuất, copy hoặc đổi policy trong incident; forensic artifact có **owner, TTL/hold, restricted access, immutable/protected evidence** theo mức cần thiết. Khi kết thúc, reconcile **quarantine, temp, logs và backup lifecycle**.

## 36. Bài tập thực hành: đánh giá nhãn dữ liệu trong hệ HR và thương mại

### 36.1. Đề bài

Một doanh nghiệp đa tenant có **HRIS, recruitment ATS, CRM, order service, support SaaS, data warehouse, AI summarizer, cloud storage, CI/CD và log platform**. Data inventory có các field:

~~~text
employees:
  employee_ref, legal_name, personal_email,
  salary, bank_account_reference, contract_file_ref

candidates:
  candidate_ref, phone, resume_text,
  interview_audio_ref, recruiter_notes

customers:
  tenant_ref, customer_ref, email, phone, address

orders:
  order_ref, customer_ref, amount, status

support_tickets:
  ticket_ref, customer_ref, message_body,
  attachment_ref, ai_summary_ref

audit_logs:
  event_ref, actor_ref, safe_resource_ref,
  event_type, event_time, error_message

development:
  test_dataset_ref, ci_artifact_ref, schema_version
~~~

Tổ chức dùng taxonomy **Public, Internal, Confidential, Restricted** và content categories **PERSONAL_CONTACT, FINANCIAL, AUTH_SECRET, SENSITIVE_FREE_TEXT, HEALTH, CONTRACT, OTHER**. Một số nhãn do owner gán, nhiều nhãn kế thừa từ table, AI model phân loại free text, DLP scanner bắt secrets khi egress, còn các subprocessor có search indexes và backups.

Ban quản lý nhận báo cáo **label coverage 100% và accuracy 96%**. Tuy nhiên, nhóm privacy phát hiện 30 records Restricted bị classifier gắn Internal trong tập review; reviewer agreement cũng thấp ở files có OCR. Một external AI connector gửi thêm fields ngoài approved purpose, và CI job có artifact từ production snapshot trước đây.

### 36.2. Dữ liệu đánh giá mẫu

Một bộ 1.000 synthetic items được reviewer thẩm định theo taxonomy V5:

| Reference \\ Predicted | Public | Internal | Confidential | Restricted |
| --- | ---: | ---: | ---: | ---: |
| **Public** | 170 | 20 | 5 | 5 |
| **Internal** | 10 | 180 | 25 | 5 |
| **Confidential** | 5 | 40 | 250 | 15 |
| **Restricted** | 2 | 8 | 40 | 220 |

Các số này dùng để thực hành **theo đúng mẫu**, không phải production measurements. Học viên cần tính:

~~~text
total = 1000
exact_matches = 170 + 180 + 250 + 220 = 820
accuracy = 820 / 1000 = 82%

underclassified =
  (10) +
  (5 + 40) +
  (2 + 8 + 40)
  = 105

overclassified =
  (20 + 5 + 5) +
  (25 + 5) +
  (15)
  = 75

restricted_true_positive = 220
restricted_false_negative = 2 + 8 + 40 = 50
restricted_false_positive = 5 + 5 + 15 = 25
restricted_recall = 220 / 270 = 81.48%
restricted_precision = 220 / 245 = 89.80%
~~~

**Chú ý:** Số **96%** trong báo cáo cũ có thể khác **82%** ở mẫu mới do **scope, sampling design, taxonomy, model/reviewer versions hoặc source drift**. Không tự kết luận một số là gian lận hoặc model xuống cấp trước khi kiểm tra điều kiện so sánh.

### 36.3. Nhiệm vụ bắt buộc

1. Mô tả **định nghĩa Label accuracy** và phân biệt accuracy, coverage, confidence, correctness của policy control.
2. Xây **taxonomy/version registry** cho 4 tiers và multi-label categories.
3. Viết **annotation guideline** cho email, bank account, active secret, free text, synthetic fixtures và derived output.
4. Lập **data inventory/sampling frame** gồm field, document, nested JSON, file, log, AI summary và copies.
5. Tách **representative probability** và **risk-enriched** sampling, chỉ rõ mục tiêu mỗi stream.
6. Thiết kế **protected reviewer workbench**, two independent reviews và adjudication.
7. Tính **accuracy, under-/overclassification, Restricted precision/recall/F1**, macro/micro metrics khi phù hợp.
8. Vẽ confusion matrix và highlight **Restricted→Public/Restricted→Internal**.
9. Tính **label coverage** từ 10.000 discovered fields với 8.000 current labeled, nêu 80% coverage.
10. Giải thích vì sao không thể suy **population accuracy** từ mẫu risk-enriched.
11. Minh họa CI/small-sample limitations cho ví dụ 9/10 Restricted correctly classified.
12. Thiết kế **risk-weighted error matrix** với rationale, không bỏ hard critical failures.
13. Đánh giá **multi-label** trên {EMAIL, PHONE, SECRET} và predicted {EMAIL, FINANCIAL}.
14. Giải thích **partial hierarchy match** không tự đáp ứng BANK_ACCOUNT-specific masking.
15. Đánh giá **inter-reviewer agreement**, guideline changes và reviewer bias.
16. Thử **model confidence calibration** và abstention/coverage tradeoff.
17. Lập **drift triggers** từ schema, model, policy, owners, new vendor/AI outputs.
18. Thiết kế **source/derived copy label propagation tests** qua CSV, API, AI summary, search index và logs.
19. Viết **YAML evaluation policy** có ground truth, metrics, gates, safe logging và owners.
20. Viết **JSON annotation/evaluation report** có versions, sample method, unknowns, evidence refs.
21. Thiết kế **PostgreSQL tables** cho runs, reference/prediction pairs, annotations và population coverage.
22. Viết **SQL confusion/per-tier/coverage queries**, xử lý NULL/zero denominator.
23. Dựng **Java/Spring Boot evaluator pseudocode** với trusted run ref và no raw payload.
24. Thiết kế **CI/release gate** cho critical Restricted misses, unknown-label source fields, classifier upgrade.
25. Đề xuất **dashboard executive vs reviewer vs SRE** có coverage và sample credibility.
26. Xây **test matrix ít nhất 20 cases**, gồm hidden PDF, OCR, encoded secrets, unknown JSON, stale reference, duplicate item IDs.
27. Viết **Gherkin** cho high-impact miss và downstream egress safeguard.
28. Thiết kế **incident impact assessment** nếu một field underclassified đã được external partner nhận.
29. Lập **retention/DSAR/copied-data workflow** cho evaluation logs, forensic evidence và source records.
30. Xác định **remaining unknowns, false negative limits và next-review owners**.

### 36.4. Sản phẩm nộp và rubric

| Hạng mục | Kỳ vọng |
| --- | --- |
| **Metric correctness** | Đúng tử/mẫu, per-tier metrics, unknown denominator và assumptions. |
| **Ground truth integrity** | Version, reviewer independence, adjudication và evidence refs. |
| **Sampling/statistics** | Representative vs risk-enriched, weighted/CI caveats. |
| **Security effect** | Label-driven DLP/masking/IAM/retention được test độc lập. |
| **Operationalization** | SQL/Java/YAML/JSON, CI gate, ownership, drift và triage. |
| **Privacy and lifecycle** | Không làm lộ raw PII trong evaluation, review permissions/TTL. |
| **Transparency** | No whole-population or incident claims from biased sample alone. |

Người học nộp **metric dictionary, annotation guideline, sampling plan, confusion/calculation sheet, SQL design, YAML/JSON examples, code pseudocode, test matrix, Gherkin, dashboard mockups và incident runbook**. Bài chưa đạt nếu chỉ báo “accuracy = 82%” mà không có **50 Restricted misses, 105 underclassification, label coverage, sample design và downstream safeguards**.

## 37. Anti-pattern thường gặp khi đo Label accuracy

| Anti-pattern | Vì sao sai/rủi ro | Hướng khắc phục |
| --- | --- | --- |
| **Label coverage = accuracy.** | Có nhãn không nghĩa là đúng. | Báo coverage/accuracy riêng và cùng scope. |
| **Accuracy 99% = Restricted an toàn.** | Lớp hiếm có thể bị miss gần hết. | Per-class recall, critical FN, confusion matrix. |
| **Chỉ tính micro-F1 cho 4-tier single label.** | Có thể bằng accuracy, che lớp hiếm. | Macro/per-tier và severity metrics. |
| **Không phân biệt under và over.** | Không thấy chiều lỗi làm yếu bảo vệ. | Ordinal error direction và impact. |
| **Coi mọi error cost ngang nhau.** | Restricted→Public khác Internal→Confidential. | Risk-weighted review và hard gates. |
| **Dùng cost score để bỏ qua critical FN.** | Trung bình tốt che lỗi nghiêm trọng. | Separate prohibited critical misses. |
| **Một nhãn cho mọi loại dữ liệu.** | Tier, category, purpose và retention khác semantics. | Separate label dimensions/rubrics. |
| **Chỉ đánh giá classification ở table level.** | Free text và cell values có sensitive exceptions. | Field/value/document/derived review phù hợp. |
| **Gán Public cho unknown.** | Unscannable/unlabeled data bị mở chia sẻ. | REVIEW_REQUIRED/UNKNOWN và safe fail policy. |
| **Lấy tên cột làm ground truth.** | internal_note có thể chứa secret/PII. | Content/context annotation và owner review. |
| **Model prediction là reference label.** | Self-confirming evaluation. | Independent reviewers/adjudication. |
| **Reviewer đồng thuận = chắc chắn đúng.** | Cùng có thể hiểu sai guideline/bỏ hidden content. | Policy owner validation, challenge cases. |
| **Không ghi reviewer disagreement.** | Policy ambiguity bị che. | Independent annotation và disagreement metrics. |
| **Reference không có version.** | Prediction V4 bị so reference V1. | Source/taxonomy/reference snapshot bindings. |
| **Thay policy mà giữ nguyên historical accuracy.** | Semantics đổi nên trend không comparable. | Versioned revisions/migration notes. |
| **Chỉ lấy mẫu từ labeled objects.** | Unknown/missing labels biến mất. | Population inventory frame và unknown counts. |
| **Chỉ review detector positives.** | Bỏ false negatives. | Random negatives + independent ground truth. |
| **Oversample Restricted rồi nói prevalence thật.** | Biased class proportions. | Design weights hoặc sample-scoped claims. |
| **Không có mẫu số nhưng báo 100%.** | Không biết có positive/no prediction không. | Explicit NO_DATA/UNDEFINED. |
| **0 lỗi trong 10 items = không thể có lỗi.** | CI rộng, test corpus nhỏ. | N, interval/limits, challenge and drift tests. |
| **Bỏ unreviewable khỏi báo cáo.** | Hard files biến mất khỏi denominator nhìn thấy. | Missingness/coverage và risk treatment. |
| **Lấy Wilson CI trên mẫu có bias như ngẫu nhiên.** | Coverage/statistical assumptions sai. | Sampling design-aware CI và method disclosure. |
| **Cộng rates các strata không có weights.** | Oversampling làm overall estimate sai. | Probability weights / cohort-only outputs. |
| **Coi high confidence là quyền bỏ review.** | Model confidence chưa calibrated. | Calibration, critical FN, abstention control. |
| **Report accuracy của auto-assigned subset như toàn bộ.** | Không thấy 70% REVIEW_PENDING. | Coverage và backlog song hành. |
| **Gộp overrides với raw model predictions.** | Không đo được model errors thực. | Raw prediction vs effective assigned label. |
| **Owner hạ nhãn vô thời hạn để tránh DLP.** | Permanent policy bypass. | Time-bound reason/approval/override audit. |
| **Gắn mọi thứ Restricted để tăng recall.** | Overclassification/operational bypass, precision giảm. | Balanced metrics, context-specific policy. |
| **Plain hash/ID giả được gọi anonymous.** | Dictionary/reidentification linkage. | Transformation evidence và linkability review. |
| **Một tier model để quyết định cả sharing policy.** | Purpose/tenant/recipient không trong tier. | Policy PDP/PEP độc lập và verified context. |
| **Nhãn đúng nên không cần DLP.** | Control disabled/gaps vẫn rò. | End-to-end field/egress/recipient tests. |
| **Nhãn đúng nên không cần masking.** | Raw sensitive data vẫn exposed. | Action-specific masking/redaction. |
| **Nhãn đúng nên retention tự đúng.** | TTL/copies/backups không thực thi. | Label-to-schedule mapping và deletion evidence. |
| **Không kiểm tra nhãn trên CSV export.** | Metadata mất khi format đổi. | Propagation/reclassification trước egress. |
| **Nhãn source áp cho mọi AI output y nguyên.** | Derivative có thể nhạy hơn/ít hơn theo context. | Evaluate actual output và residual risk. |
| **AI summary tự không có PII.** | Inferences/join keys vẫn nhạy cảm. | Derived output/category review. |
| **Ảnh đã crop là đủ.** | EXIF/face/background còn. | Metadata/modality risk tests. |
| **PDF black rectangle là redaction.** | Text layer/OCR vẫn đọc được. | Actual redaction verification. |
| **Scanner không hỗ trợ file thì gọi sạch.** | Blind spot biến thành FN bị ẩn. | UNSUPPORTED/QUARANTINE policy. |
| **Không tái đánh giá khi schema mới.** | Sensitive field mới bị bỏ sót. | Change trigger và unknown-field deny. |
| **Không có source discovery thì metric coverage vẫn 100%.** | Sample frame thiếu assets. | Independent inventory/health metric. |
| **CI dùng full production snapshot.** | Evaluation làm lộ raw data. | Synthetic/approved restricted review. |
| **Trộn test fixtures với production incident sample.** | False metrics và privacy risk. | Provenance, evaluation cohort separation. |
| **Đặt locked holdout trong training.** | Data leakage/memorization. | Governance-separated holdout và review. |
| **Không test rollback/historical copies.** | Old labels restore access sai. | Current-state reconciliation on restore. |
| **Nhãn sai = confirmed data breach.** | Misclassification chưa chắc data delivered. | Observed/potential/copy outcome review. |
| **Không tra recipients khi phát hiện mislabel.** | Bỏ qua copies có thể đã được xuất. | Scoped impact, vendor/offline copy register. |
| **Sửa model rồi tự báo xóa mọi dữ liệu.** | Historical exports và backup còn. | Deletion target outcomes riêng. |
| **Log raw sample lên dashboard.** | Classification QA thành kho PII/secret phụ. | Safe metadata, protected evidence refs. |
| **Reviewer có quyền mọi tenant vì cần đánh giá.** | Overprivileged access. | Case-scoped IAM và audit-of-audit. |
| **Cohort một cá nhân được hiển thị công khai.** | Sensitive inference từ metric breakdown. | Small-cell suppression và restricted drill-down. |
| **Không gắn owner/expiry cho reference dataset.** | Evidence/data lưu vô thời hạn. | Retention/hold/copy map. |
| **Một release test pass nghĩa là mọi phiên bản sau an toàn.** | Data/policy drift. | Monitored rollout, scheduled/triggered re-evaluation. |
| **Accuracy cải thiện vì giảm số cases khó.** | Selection bias/game metric. | Sample counts, segment continuity và audit. |
| **Một metric label accuracy được dùng làm compliance score.** | Không đo authorization, minimization, deletion. | Balanced control scorecard. |
| **Không thử multi-label categories.** | Tier đúng nhưng secret/financial mask thiếu. | Content-category metrics và policy consistency tests. |
| **Hierarchy partial credit cho phép bỏ child security controls.** | Parent match không đủ redact bank account. | Required child-category hard policy. |
| **Một bảng risk-cost là pháp lý tuyệt đối.** | Risk khác source/recipient/subject. | Context-based approved matrix và evidence. |
| **Metric source không có audit/denominator.** | Không phát hiện sai counts/double joins. | Versioned evaluation runs và query tests. |

## 38. Checklist chất lượng Label accuracy

### A. Phạm vi và taxonomy

1. **Đã xác định mục tiêu đánh giá nhãn tier, category, purpose hay retention chưa?**
2. **Đã ghi taxonomy và policy version, ordered tiers, allowed categories chưa?**
3. **Có tiêu chí phân biệt Public/Internal/Confidential/Restricted theo data type/context không?**
4. **Có phân biệt label content với quyền tenant, purpose và recipient không?**
5. **Đã định nghĩa đơn vị field/value/record/document/log/copy/AI output chưa?**
6. **Có source inventory và sampling frame theo snapshot, với owner/last discovery không?**
7. **Có cách xử lý UNKNOWN/UNSUPPORTED/UNLABELED mà không tự coi Public không?**
8. **Có ghi effective assignment và provenance (auto/manual/inherited/override) không?**
9. **Có tách structured, unstructured, media, nested JSON và derived outputs không?**
10. **Có mapping label → required controls riêng theo action không?**

### B. Ground truth và review

11. **Annotation guideline có examples, edge cases, precedence, business contexts không?**
12. **Reference được binding với content version/source snapshot/taxonomy version chưa?**
13. **Ground truth độc lập với model prediction và tuning set chưa?**
14. **Có independent review/adjudication cho high-risk cases không?**
15. **Có lưu raw reviewer agreement/disagreement với version và rationale không?**
16. **Có trạng thái CONCLUSIVE/CONTESTED/UNREVIEWABLE/REVIEW_PENDING không?**
17. **Có owner cho policy ambiguity và drift resolution không?**
18. **Có audit của reviewer override/downgrade và validity window không?**
19. **Reviewer access có giới hạn theo tenant, purpose, sample size và case không?**
20. **Có protected evidence/workbench thay raw exports và general dashboard không?**

### C. Sampling và thống kê

21. **Representative probability sample và risk-enriched sample được tách chưa?**
22. **Có sampling frame, inclusion probabilities/weights cho population estimates không?**
23. **Có negative samples để phát hiện FN, không chỉ samples detector positives không?**
24. **Có stratification cho Restricted, secret, media, new schema và source changes không?**
25. **Metric có công bố numerator/denominator và reference-positive count không?**
26. **Có xử lý no-positive/no-predicted-positive/zero denominator thành NO_DATA/UNDEFINED không?**
27. **Có CI hoặc statement limitations phù hợp sampling design không?**
28. **Có xử lý nonresponse/unsupported/unknown items công khai không?**
29. **Có minimum N/CI và high-risk policy gates riêng không?**
30. **Không suy production prevalence từ risk-enriched sample chứ?**

### D. Metrics và lỗi quan trọng

31. **Có confusion matrix multi-class với reference rows/prediction columns không?**
32. **Có exact accuracy, per-tier precision/recall/F1 và sample counts không?**
33. **Có macro/weighted/micro distinction và label-universe assumptions không?**
34. **Có separate under-/overclassification và critical tier-distance findings không?**
35. **Có risk-weighted error với policy rationale, nhưng không che hard critical misses không?**
36. **Có multi-label category F1/exact-set metrics khi object chứa nhiều loại dữ liệu không?**
37. **Có hierarchy-aware partial credit chỉ là metric phụ, không thay child controls không?**
38. **Có label coverage/freshness/unknown rate và auto-coverage/abstention backlog không?**
39. **Có reviewer agreement, model confidence calibration và drift indicators không?**
40. **Có explicit sample/metric/taxonomy version và comparable cohort trend không?**

### E. Downstream controls và lifecycle

41. **Có test label-driven DLP, masking, IAM, field sharing và recipients không?**
42. **Có kiểm tra source-side purpose-to-field contracts và unknown-field reject không?**
43. **Có lineage từ source tới CSV/API/AI summary/search/log/backup copies không?**
44. **Có reclassification/review derived outputs, không tự hạ nhãn theo tên transform không?**
45. **Có đánh giá label error impact đến actual exposure vs potential access không?**
46. **Có deletion/restriction per-target cho copies phát sinh do misclassification không?**
47. **Có current-state restore/replay guard để không mở lại dữ liệu hết điều kiện không?**
48. **Có retention/hold/reviewer access riêng cho reference và forensic content không?**
49. **DLP/analytics logs có tránh raw PII, secrets, attachments và prompts không?**
50. **Có audit-of-audit đối với evaluation, override và evidence access không?**

### F. Triển khai và cải tiến

51. **Classifier/rule CI có locked holdout và synthetic adversarial tests không?**
52. **Có hard release gates cho critical Restricted/active-secret miss không?**
53. **Có test new schema, hidden PDF/sheet, OCR/audio, JSON và unsupported formats không?**
54. **Có theo dõi label-to-policy failure sau model rollout không?**
55. **Có versioned baseline, canary, rollback và impact review cho historical copies không?**
56. **Có dashboard role-based với known gaps, coverage và sampling confidence không?**
57. **Có tránh tối ưu KPI bằng cách bỏ difficult records, skip review hoặc hạ detector sensitivity không?**
58. **Có runbook triage/reclassification/incident khi phát hiện mislabel nghiêm trọng không?**
59. **Có owner, due date, remediation/evidence state cho mỗi open misclassification gap không?**
60. **Có ghi rõ những kết luận không thể chứng minh từ label accuracy hoặc missing ground truth không?**

## 39. Tổng kết

**Label accuracy** đo mức độ nhãn phân loại khớp với **reference có bằng chứng và đúng phiên bản**, không chỉ đo bao nhiêu đối tượng được gắn nhãn. Với tài sản số có **Public, Internal, Confidential, Restricted**, accuracy tổng cần đi cùng **per-class precision, recall, F1, confusion matrix, under-/overclassification và severity of critical misses**. Trong bài toán multi-label, phải xem **missing categories, label universe, hierarchy và policy-to-content consistency**, không chỉ một nhãn đơn.

Muốn kết luận đáng tin, phải có **population/sampling frame, conclusive ground truth, reviewer agreement, version/timestamp bindings, representative vs risk-enriched samples, CI/limitations, unknown/unsupported coverage và drift monitoring**. Một hệ có **97% accuracy nhưng 50% Restricted recall** chưa đáp ứng mục tiêu bảo vệ dữ liệu nhạy cảm. Ngược lại, gắn tất cả Restricted để tránh FN cũng có thể gây overclassification nghiêm trọng và tạo bypass behavior.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nhãn là **đầu vào cho các quyết định kiểm soát**: field-level sharing, masking/redaction, DLP, key/IAM policy, retention/deletion, bảo vệ log, bản sao, dữ liệu kiểm thử và subprocessor flows. Vì thế **nhãn đúng chưa chứng minh kiểm soát chạy đúng**, và nhãn sai chưa tự chứng minh actual leak. Phải kiểm tra **source-to-recipient purpose, transfer/copy outcomes, unauthorized access, data minimization, deletion/restore safeguards**, cùng việc reviewer/metric store không giữ raw customer data vượt nhu cầu.

Một báo cáo chất lượng tốt trả lời **nhãn nào sai, sai theo hướng nào, lớp nhạy cảm hiếm nào bị bỏ sót, sample/ground truth có đáng tin không, bao nhiêu assets chưa được inspect, changes nào làm metric drift, control downstream nào bị tác động và remediation nào đã xác minh**. Khi thiếu sampling hoặc evidence, ghi **NO_DATA/INSUFFICIENT_REFERENCE/UNKNOWN** với owner và kế hoạch đánh giá, không biến một số accuracy đẹp thành bảo đảm tuyệt đối rằng dữ liệu đã được phân loại và bảo vệ đúng.
