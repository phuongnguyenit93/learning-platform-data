# Test false positive: kiểm thử cảnh báo nhầm trong phân loại và tối thiểu hóa dữ liệu

## Mục tiêu học tập

Sau bài học **Test false positive**, người học có thể:

1. Định nghĩa chính xác **false positive (FP)** theo từng bài toán phát hiện dữ liệu nhạy cảm, DLP, masking/redaction và kiểm soát truy cập; phân biệt FP với false negative (FN), true positive (TP), true negative (TN).
2. Xây dựng **ground truth độc lập** về loại dữ liệu, phạm vi được phép sử dụng và kết quả mong đợi trước khi kiểm thử detector/policy.
3. Thiết kế bộ dữ liệu **synthetic, phân tầng theo ngữ cảnh**, bao phủ các ví dụ gây nhầm như mã đơn hàng dạng số, email giả, nội dung mẫu, mã định danh nội bộ, test credentials và các chuỗi có hình thức giống PII.
4. Tính và giải thích **false-positive rate, precision, false discovery rate, recall, specificity** và các mẫu số tương ứng, không nhầm “tỷ lệ cảnh báo sai” với tỷ lệ trên toàn bộ trường hợp âm.
5. Kiểm thử tác động của FP lên **data classification, DLP blocking/quarantine, masking, data export, access policy, data retention, support, logs, backups, test data và third-party sharing**.
6. Phân biệt lỗi detector với **lỗi gán nhãn, lỗi policy mapping, lỗi enforcement, lỗi test oracle và lỗi môi trường/collector**, tránh sửa threshold sai chỗ.
7. Thực hiện **precision-oriented regression, hard-negative testing, boundary testing, stratified sampling, calibration và threshold comparison** mà không làm tăng false negatives thiếu kiểm soát.
8. Thiết kế quy trình **triage, reviewer override, exception có hạn, deduplication, root-cause remediation, CI/CD quality gates và safe evidence**.
9. Đọc/thiết kế ví dụ **SQL, YAML, Java/Spring Boot-style pseudocode, JUnit, Gherkin và Mermaid** mô tả một bộ test FP có thể mở rộng.
10. Xây dashboard thể hiện **FP theo rule, nguồn dữ liệu, class, field, action, recipient và mức tác động**, kèm denominator, confidence/uncertainty, checker health và các điểm chưa kiểm chứng.

> **Nguyên tắc:** Giảm cảnh báo nhầm không được thực hiện bằng cách vô hiệu hóa mọi detector, tự gắn nhãn PUBLIC hoặc cho phép dữ liệu chưa rõ chảy ra ngoài. Kiểm thử tốt vừa chứng minh **dữ liệu an toàn không bị chặn hoặc mask không cần thiết**, vừa xác nhận **dữ liệu nhạy cảm thực sự vẫn được phát hiện và bảo vệ**.

Bài thuộc chương **Testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng/phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ logs, copies và test data trong suốt vòng đời.

**Phạm vi:** Bài trình bày quy trình và ví dụ kỹ thuật tổng quát. Nhãn RESTRICTED/PUBLIC, ngưỡng chất lượng, hành vi DLP, thời hạn lưu hoặc legal/privacy obligations là minh họa, không phải chuẩn áp dụng chung. Trong hệ thống thật, phải lấy policy đã phê duyệt, product/provider capability, business purpose, dữ liệu và threat model làm chuẩn. Không cần dùng PII thật hoặc secret hoạt động để kiểm thử false positives.

## 1. False positive là gì?

Trong một **bài toán phát hiện**, ta quy ước:

- **Positive:** Bộ phát hiện kết luận một đối tượng **có thuộc tính cần cảnh báo** (ví dụ chứa PII, có secret, vượt chính sách DLP hoặc cần nhãn RESTRICTED).
- **Negative:** Bộ phát hiện kết luận đối tượng **không có thuộc tính đó** trong phạm vi đã định nghĩa.
- **False positive:** Bộ phát hiện trả positive, nhưng ground truth xác nhận đối tượng **không thỏa điều kiện positive**.
- **False negative:** Bộ phát hiện trả negative, nhưng ground truth xác nhận đối tượng **thỏa điều kiện positive**.

Ví dụ một rule dò số định danh nhạy cảm bắt tất cả chuỗi 12 chữ số. Một mã đơn hàng tổng hợp 12 số trong tài liệu hướng dẫn bị báo là định danh nhạy cảm, dù data owner đã xác nhận mã đó chỉ là random order reference không có semantics cá nhân: đây là **candidate FP của rule định danh**, cần đối chiếu scope và ground truth.

### 1.1. FP không phải đồng nghĩa “cảnh báo gây phiền”

Một alert đúng có thể gây bất tiện hoặc nhiều lần lặp; đó chưa chắc là FP. Một nhân viên gửi raw email tới recipient trái purpose, DLP chặn hợp lý dù công việc bị chậm. Không tự coi FP vì người dùng phàn nàn.

### 1.2. FP luôn tương đối với định nghĩa positive

Một chuỗi email ví dụ thuộc miền .invalid có thể là **đúng positive cho detector nhận dạng cú pháp email**, nhưng **false positive nếu hệ thống khẳng định đây là email cá nhân thực trong production và tự động lập incident nghiêm trọng**. Cần nói detector đang trả kết luận nào.

### 1.3. FP không có nghĩa dữ liệu hoàn toàn vô hại

Mã đơn hàng không phải national ID nhưng vẫn có thể linkable với khách hàng. Nếu rule national-ID báo nhầm, classification tổng của mã đơn hàng vẫn có thể INTERNAL/RESTRICTED theo policy. Không dùng nhãn “false positive” để gỡ tất cả access controls.

### 1.4. Hệ quả chính của FP

- DLP chặn giao dịch được phép và gây gián đoạn.
- Tài liệu bị quarantine hoặc chuyển điều tra không cần thiết.
- Masking che quá nhiều trường, làm dữ liệu không còn hữu ích.
- Support/engineering phải xử lý alert noise.
- Nhân viên tìm cách né control vì không tin cảnh báo.
- Automation có thể kích hoạt cleanup hoặc access restriction sai.
- Metrics chất lượng data và detection bị bóp méo.

FP cần đo để điều chỉnh công cụ, nhưng phải cân bằng với rủi ro **FN gây lọt dữ liệu nhạy cảm**.

## 2. Không nhầm các chiều “positive” của classification và access policy

Một chương trình bảo vệ dữ liệu có nhiều engine đưa ra quyết định khác nhau:

| Bài toán | “Positive” được định nghĩa là | Ví dụ FP |
|---|---|---|
| PII detector | Có dữ liệu cá nhân thuộc rule | Mã lô hàng bị hiểu là giấy tờ định danh |
| Secret scanner | Có secret có giá trị bảo vệ | Placeholder FAKE_TOKEN bị coi active secret |
| DLP violation detector | Có transfer trái policy | Export synthetic dataset đã được phép bị block |
| Public exposure scanner | Asset bị public trái phép | Private object có shared read đúng hạn bị report public |
| Classification anomaly | Có nhãn thiếu/sai | Nhãn hợp lệ tại catalog khác bị hiểu là NULL |
| Masking-rule selector | Field phải được che trong view này | Non-sensitive field bị che theo pattern chung |
| Access-denial anomaly | Quyền được phép đang bị từ chối | Approved support case bị policy false-deny |

### 2.1. Boolean ALLOW/DENY không xác định FP chung

Trong testing authorization, nếu ta định nghĩa **positive = DENY vì vi phạm**, một legitimate request bị deny có thể coi là false-positive **violation detection**. Nếu định nghĩa **positive = PERMIT**, cùng tình huống lại là **false negative của permission decision**. Luôn ghi explicit target condition trong test manifest.

### 2.2. Data classification có nhiều nhãn, không chỉ hai

PUBLIC, INTERNAL, CONFIDENTIAL và RESTRICTED tạo bài toán multiclass hoặc ordered-sensitivity. Một field thuộc INTERNAL bị gắn RESTRICTED không nên tự gộp với field RESTRICTED bị gắn PUBLIC: tác động khác nhau.

### 2.3. Detection khác enforcement

Detector báo “email-like” đúng, nhưng policy engine quyết định BLOCK sai vì email thuộc synthetic approved test dataset: **sai ở rule hành động**, không nhất thiết sai detector. Test phân tách phát hiện pattern, ngữ nghĩa data class, purpose authorization và actual egress decision.

### 2.4. Sai nhãn và sai purpose cùng tồn tại

Một field không phải government ID nhưng vẫn chứa contact PII; rule ID có thể FP, trong khi việc chặn external export vẫn đúng vì contact class. Không được kết luận “quarantine sai” chỉ từ một candidate rule FP.

### 2.5. Test oracle phải đủ đặc trưng

Với mỗi fixture, ghi: actual content type, subject-linkability, source/environment, approved label, business purpose, recipient, action và expected detector/policy result.

## 3. Confusion matrix: đặt mẫu số đúng

Một detector nhị phân có bảng:

| | Ground truth positive | Ground truth negative |
|---|---:|---:|
| Detector positive | TP | FP |
| Detector negative | FN | TN |

### 3.1. False positive rate (FPR)

\[
\operatorname{FPR}=\frac{FP}{FP+TN}
\]

FPR là tỷ lệ **ground-truth negative** bị gắn nhầm positive. Không chia FP cho tổng alerts rồi gọi FPR.

### 3.2. Precision và false discovery rate (FDR)

\[
\operatorname{Precision}=\frac{TP}{TP+FP}
\]

\[
\operatorname{FDR}=\frac{FP}{TP+FP}=1-\operatorname{Precision}
\]

FDR là tỷ lệ **cảnh báo positive được phát ra nhưng thực tế sai**. Đây thường gần với câu hỏi vận hành “bao nhiêu alerts làm analyst mất công vô ích?”.

### 3.3. Recall và false negative rate (FNR)

\[
\operatorname{Recall}=\frac{TP}{TP+FN}
\qquad
\operatorname{FNR}=\frac{FN}{TP+FN}
\]

Khi giảm FP bằng cách nâng ngưỡng detector, FN có thể tăng. Vì vậy không tối ưu FPR riêng lẻ mà bỏ kiểm recall.

### 3.4. Specificity và accuracy

\[
\operatorname{Specificity}=\frac{TN}{TN+FP}=1-\operatorname{FPR}
\]

\[
\operatorname{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN}
\]

Trong dataset có tỷ lệ positive rất thấp, accuracy cao có thể là ảo tưởng: detector luôn trả negative vẫn đạt accuracy cao nhưng bỏ sót tất cả sensitive data.

### 3.5. Mẫu số bằng 0

Nếu TP+FP=0, precision/FDR không xác định; nếu FP+TN=0, FPR không xác định. Dashboard phải ghi **N/A và insufficient samples**, không tự ép về 0% hoặc 100%.

### 3.6. Measurement unit

Đếm theo **matches, fields, rows, files, transfers, alerts, tickets hay impacted users** sẽ cho kết quả khác nhau. Một file có mười match sai nhưng chỉ sinh một DLP incident: match-level FPR khác alert-level FDR.

## 4. Ví dụ tính FP và diễn giải

Giả sử một detector quét tập fixture được reviewer xác nhận trước:

| | Positive thật | Negative thật |
|---|---:|---:|
| Report sensitive | 90 | 30 |
| Report not sensitive | 10 | 870 |

Khi đó:

- TP = 90, FP = 30, FN = 10, TN = 870.
- **FPR = 30 / 900 = 3,33%.**
- **FDR = 30 / 120 = 25%.**
- **Precision = 90 / 120 = 75%.**
- **Recall = 90 / 100 = 90%.**
- **Specificity = 870 / 900 = 96,67%.**

### 4.1. Tại sao FPR thấp nhưng đội vận hành vẫn chịu 25% alert nhầm?

Ground-truth negatives chiếm đa số. Một phần nhỏ negatives bị trigger vẫn tạo ra số alerts FP đáng kể. Không thể kết luận quality bằng một metric duy nhất.

### 4.2. Prevalence làm precision thay đổi

Cùng detector có FPR/recall tương đương nhưng trên nguồn chỉ có 1% dữ liệu positive, precision có thể thấp hơn nhiều so với tập 10% positive. Vì vậy benchmark synthetic 50/50 không phản ánh chắc tải triage trên production.

### 4.3. Review labels có sai số

Nếu annotators chưa đồng ý một email-like string có PII theo policy hay không, ground truth phải có ADJUDICATION_PENDING. Không lén chọn nhãn “safe” để làm FP count giảm.

### 4.4. Điểm đếm tác động nghiệp vụ

Một FP chặn production payment event có thể nghiêm trọng hơn mười FP cảnh báo trên synthetic docs. Theo dõi **impact-weighted FP** song song tỷ lệ thống kê, với trọng số được owner duyệt.

### 4.5. Không report unsupported accuracy

Nếu chỉ review alerts mà không lấy mẫu detector negatives, không ước tính chính xác recall/FPR toàn nguồn. Có thể báo reviewed alert FDR, sampling method và unknown FN, không bịa TN.

## 5. Ground truth độc lập và quy trình gán nhãn

### 5.1. Ground truth phải được xây trước hoặc độc lập với kết quả model

Nếu annotator thấy detector báo RESTRICTED rồi gán theo, test result bị bias. Với high-impact cases, review blind hoặc adjudicate bằng independent evidence và approved taxonomy.

### 5.2. Thành phần ground truth

~~~text
fixtureReference
dataSourceType / environment
semanticDataType / sensitivityClass
verifiedSyntheticOrProductionDerivedProvenance
fieldPath / fileType / recordScope
businessPurposeAndAllowedRecipient
expectedDetectorResultForNamedRule
expectedPolicyAction
labelReviewerAndApprovalVersion
adjudicationStatus
effectiveDateOrContext
evidenceReferenceWithLeastPrivilege
~~~

### 5.3. Đội review gồm ai?

Data owner giải thích semantics; security/privacy xác định sensitivity và disclosure risk; application owner hiểu cấu trúc nguồn; detector engineer hiểu rule. Không bắt một developer suy mọi legal/data context từ regex match.

### 5.4. Disagreement handling

Hai reviewer disagree về một field alias chứa location: đánh dấu REVIEW_PENDING, ghi evidence/criteria cần giải quyết, không tính vào TN/FP cho đến khi adjudicate. Với multi-label, có thể có hơn một data category đúng.

### 5.5. Version hóa oracle

Khi policy đổi định nghĩa protected data, ground truth có thể phải được versioned và re-reviewed. Một test FP từng đúng ở v1 có thể trở thành đúng positive ở v2. Không cập nhật expected labels âm thầm trong cùng test run.

### 5.6. Audit ground truth không lưu raw unnecessarily

Sử dụng fake fixtures hoặc controlled references. Nếu phải giữ snippets thật để điều tra một sự kiện, dùng protected evidence store với IAM/retention và chỉ truyền safe finding metadata ra CI.

## 6. Thiết kế test data an toàn và đại diện

### 6.1. Không cần đưa dữ liệu thật vào CI

Một tập synthetic có thể chứa:
- Chuỗi 12–16 chữ số trông giống mã định danh nhưng là orderRef.
- Email giả tại domain example.invalid.
- Phone-like strings trong tài liệu regex.
- Placeholder FAKE_TEST_SECRET_NOT_VALID.
- Timestamp/UUID/hash trùng pattern của detector.
- Source code snippets có chữ password nhưng không secret.
- CSV hàng giả có header customerEmail nhưng giá trị không có real subject.
- Tên địa danh là tên project/test fixtures, không phải location cá nhân.
- Biểu thức financial trong tài liệu đào tạo.
- Data positive giả nhưng có semantics được mô phỏng rõ.

### 6.2. Hard negatives

Một **hard negative** có bề ngoài rất giống sensitive positive nhưng không thỏa điều kiện được kiểm:

| Rule đang kiểm | Hard-negative fixture |
|---|---|
| National ID | Synthetic order ID cùng length/check pattern nhưng thuộc namespace order |
| Email | Chuỗi email giả trong source documentation, khi rule yêu cầu real customer contact |
| Phone | Random numerical catalog code kèm dấu phân cách |
| Secret | Sample key không hoạt động, rõ TEST_ONLY |
| Credit-card-like number | Dãy thử được gắn synthetic context, không liên kết tài khoản thật |
| Location PII | Region code của datacenter, không gắn một subject |
| Personal name | Tên class/biến giả trong code |
| Restricted text | Keyword “confidential” trong glossary học tập |
| PII-heavy CSV | Synthetic fully generated dataset với source proof |

**Lưu ý:** Những mẫu này chỉ âm tính đối với **target rule/condition xác định**. Một orderRef có thể vẫn INTERNAL/linkable và synthetic test token vẫn cần tránh gây side effects.

### 6.3. Positives đối chứng

Không chỉ tạo hard negatives. Cần synthetic positives có semantic property thật trong mô hình thử: customer-like email của fake account, fake personal contact trong ticket, synthetic credential với format production-like nhưng không hoạt động. Positive controls kiểm detector vẫn bắt điều cần bảo vệ.

### 6.4. Synthetic phải có provenance

Một file gắn TEST nhưng clone từ production chưa sanitize không tự là negative. Test fixture có generatedBy, source, creation time, purpose, transformation và approval.

### 6.5. Test distributions

Bao phủ ngôn ngữ tiếng Việt, tiếng Anh, Unicode, dấu, whitespace, truncation, encoding, CSV quotations, JSON nesting, OCR/extracted text khi supported, structured vs unstructured, schema versions.

### 6.6. Không tạo dữ liệu nhạy cảm thật chỉ để test

Tránh dùng active access tokens, production passwords, real phone/email, real IDs, thông tin sức khỏe/nhân sự của người thật. Synthetic test accounts và nonfunctional markers là đủ cho behavior checks ở phạm vi được phép.

## 7. FP trong data classification khác FP trong DLP block

### 7.1. Data class detector

Rule nhìn thấy pattern và gợi ý một nhãn, ví dụ RESTRICTED_PERSONAL. Một candidate label có thể sai dù dữ liệu vẫn nên được bảo vệ mức INTERNAL.

### 7.2. DLP policy action

DLP có thể áp điều kiện như:

~~~text
if approvedLabel == RESTRICTED
and destination is not approved
and user lacks exception:
    BLOCK or QUARANTINE
~~~

Một detector phát positive nhưng downstream policy chọn REVIEW thay vì BLOCK; khi đó ảnh hưởng khác nhau. Tách metrics classifier FP, policy decision FP và actual blocking FP.

### 7.3. DLP false positive có thể do recipient resolution

File chứa personal data thật nhưng được gửi qua channel được phê duyệt và đã minimize; engine báo “unauthorized export” vì không nhận ra recipient grant. Đây là **FP của violation detector**, không phải FP của PII detector.

### 7.4. Vì sao phải kiểm side effects?

Một DLP engine báo BLOCK nhưng network request đã gửi bytes trước khi chặn: thông báo BLOCK không chứng minh enforcement thành công. Một alert false positive vẫn có thể là incident nếu payload được lộ qua error logs. Test actual egress/queues.

### 7.5. Quarantine như một policy action riêng

Không đồng nhất cảnh báo, quarantine và block. Quarantine có data copies, IAM và retention riêng; nếu FP liên tục đẩy dữ liệu an toàn vào kho restricted vô hạn, chi phí/risk có thể tăng.

### 7.6. False positive theo mức severity

Một detector high-confidence false alert có thể gây auto-lock account trong khi low-confidence alert chỉ ghi ticket. Đo **action-impact** theo từng tier để chọn guardrail và human review.

## 8. False positive trong masking và redaction

### 8.1. Over-masking làm mất utility

Một regex nhận diện chuỗi số dài có thể mask orderRef hoặc build version, khiến support không tra cứu được đơn hoặc analytics không join được records. Đây là FP của **rule quyết định trường cần che** nếu approved policy không yêu cầu masking dữ liệu đó.

### 8.2. Unit test theo field context

~~~json
{
  "fixtureRef": "DEMO_ORDER_A",
  "orderReference": "123456789012",
  "safeStatus": "SHIPPED",
  "contactEmail": "privacy-a@example.invalid"
}
~~~

Một status view có thể cần giữ orderReference theo role/purpose và omit contactEmail. Một regex chạy trên toàn JSON có thể nhầm orderReference là phone/ID. Test expected projected fields thay vì đếm số dấu * trong response.

### 8.3. Over-redaction trong free text

Bộ redactor có thể thay tên dự án, từ “May”, tên library hoặc số RFC example thành [REDACTED], làm mất nghĩa debug docs. Đối chiếu ngữ cảnh, entity type, schema metadata và business utility trước điều chỉnh.

### 8.4. Under-masking vẫn cần kiểm

Nếu tune để giữ orderRef nhưng bỏ luôn masking real contact field, FN tăng. Bộ test phải chứa matched positives và trường hợp được che đúng.

### 8.5. Label mismatch vs redactor bug

Field có approved label INTERNAL nhưng redactor vẫn mask do regex? Có thể do rule overreach. Nếu field thực sự nhạy cảm nhưng catalog sai, không gọi masking là FP. Test oracle phải xét sensitivity, not user preference.

### 8.6. Output đúng là một contract

Với view đã duyệt, assert exact allowed fields, masked values where required và stable business keys. Test chỉ “không chứa token” là quá yếu để phát hiện output bị che gần hết.

## 9. False positive trong quyền truy cập và workflow

### 9.1. Một legitimate request bị từ chối

DLP/access monitor có thể gắn nhãn “unauthorized access” cho assigned support actor đang đọc case được giao, vì role cache cũ hoặc purpose evaluator không cập nhật assignment. Nếu target positive = **vi phạm truy cập**, đây là FP detector.

### 9.2. Positive policy oracle

~~~text
Actor: AGENT_A
Resource: TICKET_A
Condition: active assignment and verified support purpose
Action: READ_SAFE_SUMMARY
Expected: PERMIT_SCOPED
Observed: DENY_AND_ALERT
Finding: candidate false-positive violation alert
~~~

Cần xác minh grant/purpose/fieldset đã approved tại thời điểm action, không chỉ dựa actor nói “đây là nhiệm vụ của tôi”.

### 9.3. Không cho bypass vì ticket bị mở nhầm

Một support agent yêu cầu tắt rule “too strict” không chứng minh alert sai. Bằng chứng phải có actual identity, resource relation, policy version, time và purpose.

### 9.4. Delay và stale identity

Một reassignment hợp lệ có thể mất vài giây propagate tới PIP/cache. Test đúng agreed consistency window; không tự coi mọi deny trước khi cache cập nhật là bug nếu policy bảo vệ đến khi state xác nhận.

### 9.5. Kiểm access error side effects

Nếu rejected request bị ghi full payload vào audit/incident tickets rộng quyền, FP gây new copies. Audit phải safe và bảo vệ identity data.

### 9.6. False-positive costs phải có giới hạn

Quyền truy cập sai bị deny gây gián đoạn nghiệp vụ nhưng shortcut như wildcard READ_ALL có thể tạo FN nghiêm trọng. Nên sửa binding/refresh cache hoặc precise exception theo approval, không gỡ guard chung.

## 10. Mã định danh trông giống PII: test theo ngữ cảnh

### 10.1. Format match không chứng minh semantic match

Một chuỗi 12 chữ số có thể là internal inventory identifier, warehouse shipment code, timestamp compact hoặc sensitive government identifier tùy nguồn. Regex bắt length và digits chỉ tạo **candidate**.

### 10.2. Ngữ cảnh quyết định

~~~text
fieldPath = warehouse.shipmentBatchReference
dataOwner = LOGISTICS_PLATFORM
sourceSchema = APPROVED_BATCH_SCHEMA_V2
value = 123456789012
purpose = INTERNAL_ROUTING
groundTruthForNationalIdRule = NEGATIVE
groundTruthForBusinessLinkability = REVIEW_SEPARATELY
~~~

Nếu chuỗi này được liên kết với cá nhân qua mapping, vẫn có privacy scope dù không phải national ID. Không dùng FP của một loại thực thể để suy tất cả classes đều không nhạy cảm.

### 10.3. Những yếu tố giúp giảm FP có trách nhiệm

- Authoritative schema/field category và owner.
- Dataset provenance và declared purpose.
- Type/namespace: ORDER_REF, PAYMENT_REF, CUSTOMER_CONTACT.
- Checksum/prefix khi thực sự có ý nghĩa phân biệt.
- Context labels xung quanh từ khóa.
- Endpoint/recipient scope.
- Structured fields thay vì free-text scanning khi có thể.

### 10.4. Không hardcode “cột tên orderId là safe”

Order IDs có thể linkable; một cột tên internalNote có thể chứa PII thật. Rule exceptions cần giới hạn **fieldPath + source system + schema version + purpose** thay vì broad wildcard.

### 10.5. Fuzzing của format

Test leading zeros, Unicode digits, separators, formatted/unstyled, quoted CSV, JSON strings và rất dài/ngắn. Cần phân biệt format detector và semantic reviewer để không vô tình tạo silent false negatives.

### 10.6. Change triggers

Nếu một field trước đây orderRef nay được ETL join với customer profile hoặc API public hóa, ground truth/use controls cần review lại; approved FP suppression trước đây có thể không còn áp dụng.

## 11. Source code, documentation và sample credentials

### 11.1. Secret scanners thường báo nhiều mẫu thử

Một repo chứa placeholder API_KEY=FAKE_TEST_SECRET_NOT_VALID trong unit test có thể kích hoạt pattern. Mục tiêu là xác minh **không phải active secret**, không phải cho phép mọi string bắt đầu bằng API_KEY.

### 11.2. Test cases

| Artifact | Expected theo giả định | Điều cần kiểm |
|---|---|---|
| Fake placeholder có nguồn chứng minh | Negative cho active-secret rule | Không chặn release vô lý |
| Active key trong secret test vault giả lập | Positive cho secret-leak rule | Detector vẫn bắt |
| Example RFC token không hoạt động | Review context | Không auto permit mã tương tự |
| Environment config chứa secretRef, không plaintext | Negative cho plaintext-leak rule | Value reference chứ không credential |
| Private key sample format trong tài liệu | Tùy semantics | Có thể còn high-risk format |
| Test fixture có password trường tên nhưng giá trị giả | Context-specific | Không suy role/credential thật |
| Real secret accidentally committed | Positive | Containment/rotation theo scope |

### 11.3. Một chuỗi “TEST” không đủ proof

Attacker có thể đặt tên biến TEST_SECRET nhưng chứa credential thật. Suppression phải dựa repo path/source provenance/verified nonfunctional value và risk review, không chỉ substring TEST.

### 11.4. Reusable hard-negative corpus

Lưu fake examples với manifest, không gắn secret value thật vào issue tracker. Tránh để suppression rule chứa raw credentials từng bị lộ; cần rotation và safe references.

### 11.5. Bắt lỗi triage

Nếu reviewer phê duyệt false-positive dismissal nhưng secret scanner thật vẫn báo active key đúng ở path khác, test phải fail theo positive control. Nên dùng cả **paired negative–positive** trong cùng release gate.

### 11.6. Scanner không nên gửi raw code sang provider thiếu approval

Repository/source classification và license có thể yêu cầu hạn chế dữ liệu dù credential là fake. Kết quả FP test không cho quyền export source code tùy ý.

## 12. Free text, NER, địa danh và dữ liệu ngôn ngữ

### 12.1. False positive do từ đa nghĩa

Một NER model có thể nhận “Hà Nội” trong tên một chương trình đào tạo là location cá nhân; một từ giống tên người trong tài liệu kỹ thuật là personal name. Ground truth cần định nghĩa detector có nhiệm vụ tìm mọi entity name hay **location linked to an individual**.

### 12.2. Các hard negatives

- Tên thành phố trong danh sách shipping regions chung.
- Tên framework có hình thức như người.
- Tên biến customerName nhưng value NULL hoặc generated synthetic.
- Từ “confidential” xuất hiện trong hướng dẫn classification.
- Email giả trong code sample.
- Dữ liệu chứa chuỗi giống số điện thoại trong product SKU.
- Date of birth pattern trong log đã được sinh giả.

### 12.3. Khi keyword detection vẫn đúng

Nếu mục tiêu của scanner là phát hiện tất cả location references, việc bắt “Hà Nội” là TP, không phải FP, dù downstream policy không cần block. Làm rõ **semantic target** trước thay rule.

### 12.4. Tiếng Việt và Unicode

Test dấu tiếng Việt, tổ hợp Unicode, normalization, không dấu, viết tắt, dấu câu và OCR artifacts. Một rule giảm FP ở tiếng Anh nhưng bỏ sót Vietnamese PII là regression.

### 12.5. Chứng cứ ngữ cảnh tối thiểu

Analyst có thể cần vài token/metadata để phân biệt entity. Ưu tiên synthetic snippets hoặc protected review UI, không đưa full production support tickets vào CI report.

### 12.6. Quản định nghĩa thay đổi

Data category LOCATION_PERSONAL có thể khác GEO_REGION_REFERENCE. Đưa định nghĩa vào catalog và oracle theo phiên bản, không để nhóm ML tự chọn.

## 13. File, OCR, object storage và attachments

### 13.1. Binary-to-text conversion có thể gây false alerts

PDF extraction/OCR có thể ghép hai cột số thành một ID dài; filenames trông giống tax IDs; headers của scanned template có field tên Passport nhưng không có giá trị thật.

### 13.2. Test theo layers

1. File type và source/purpose metadata.
2. Text extraction, layout reconstruction.
3. Detector semantic classification.
4. Policy action và recipient binding.
5. Actual quarantine/block/external share.
6. Alert/evidence without raw content.

### 13.3. Phân biệt lỗi OCR và detector

Nếu OCR ghép các cột thành số giả rồi detector báo đúng pattern, root cause có thể ở extraction. Sửa threshold classifier không giải quyết layout bug.

### 13.4. Paired fixtures

Dùng synthetic PDF/CSV/text có:
- Một form để trống trường nhạy cảm.
- Một form filled với identifiers giả có semantics positive trong test.
- Một bảng số sản phẩm dễ gây nhiễu.
- Một file chứa nhiều sheets/sections, có canary safe.
- Một file không có text nhưng metadata nhạy cảm.
- Một biến thể encoding có dấu/ký tự Unicode.

### 13.5. Không auto-quarantine vô hạn

Một file được đưa vào quarantine vì FP cần owner review, access restriction và bounded retention. Không sao raw file vào nhiều systems điều tra không được duyệt.

### 13.6. File metadata cũng có thể linkable

Ngay cả khi content an toàn, object key hoặc filename có thể chứa customerRef. Ground truth cần tách rule content detection và metadata sensitivity.

## 14. Database, data lake và schema labeling

### 14.1. Column heuristic thường gây FP

Cột tên customer_reference có thể là opaque ID; rule keyword customer tự gắn HIGHLY_RESTRICTED là over-classification nếu policy xác định INTERNAL_LINKABLE. Tuy nhiên không có nghĩa cột được phép PUBLIC.

### 14.2. Tách unit test theo lớp

- Schema-field detector.
- Row content detector (nếu approved).
- Data owner label approval.
- Lineage propagation.
- Access/masking/export policy.
- Retention mapping.

### 14.3. Dataset “synthetic” nhưng nguồn không rõ

Nếu warehouse nhận anonymized-looking data từ production mà không có transform proof, không gán ground truth negative chỉ vì field names sạch. Ghi UNKNOWN và cần provenance review.

### 14.4. Derived copies và labeling

Join aggregate có thể đã làm mất direct identifiers nhưng group nhỏ vẫn linkable; gắn RESTRICTED vì inference risk có thể là đúng, không phải FP. Test disclosure scenarios thay vì coi mọi aggregate âm tính.

### 14.5. Schema drift làm FP xuất hiện

Một field email đổi thành contactReference; label inheritance gắn email-like RESTRICTED và che cả reference cần cho phép. Test explicit approved transform semantics, không auto hạ nhãn chỉ vì rename.

### 14.6. Ngưỡng overclassification theo purpose

Cùng một asset có label RESTRICTED cho dataset tổng nhưng một approved projection có thể cho phép đọc status fields. Test không yêu cầu hạ nhãn toàn bảng để phục vụ một view; xác minh **field-based projection**.

## 15. APIs, messaging, headers và DLP trên đường truyền

### 15.1. Nội dung hợp lệ bị chặn vì pattern

Một HTTP payload chứa transactionRef 16 chữ số có thể bị DLP báo financial identifier. Không vội disable rule: đối chiếu approved fieldset, data semantics và destination.

### 15.2. Hệ thống có nhiều layers

~~~mermaid
flowchart LR
    P["Producer/schema"] --> S["Payload serializer"]
    S --> D["Detector/classifier"]
    D --> A["Purpose, field and recipient policy"]
    A --> G["Gateway/block/review/allow"]
    G --> T["Actual recipient/test sink"]
    D --> F["Safe finding and labeled review"]
    T --> V["Positive delivery and forbidden marker checks"]
~~~

### 15.3. Event body sạch nhưng header có identifier

DLP có thể phát hiện customerEmail trong header x-user-email và chặn đúng; body-only test sẽ gọi nhầm FP nếu không kiểm full serialized message. Bao gồm topic keys, trace baggage, query params, filenames.

### 15.4. Consumer group không tạo quyền

Một message chứa RESTRICTED data gửi tới shared topic; consumer filtering sau poll không ngăn bytes đã đến. Nếu DLP chặn publication, đó có thể là TP violation dù consumer hứa bỏ field.

### 15.5. Retry và DLQ

Một FP làm event phải retry vô hạn và copy raw payload sang DLQ; chi phí an toàn mới phát sinh. Test quarantine/retry limits và redacted error paths, không chỉ alert accuracy.

### 15.6. External recipient đã được duyệt

Một transactional notice có email/channel contact cần thiết theo approved purpose; DLP policy chỉ dựa “outside org” có thể quá rộng. Test allow với verified recipient/grant và deny với unapproved endpoint trong paired cases.

## 16. False positive trong data minimization

### 16.1. Loại bỏ quá nhiều dữ liệu có thể làm nghiệp vụ hỏng

Data minimization không nghĩa là bỏ mọi field có thể linkable. Một hệ thống giao hàng có thể cần minimal approved address/stop reference; rule cấm mọi location dữ liệu có thể khiến dịch vụ không thực hiện được.

### 16.2. “Necessary” phụ thuộc use case

| Purpose | Field cần kiểm | FP khi |
|---|---|---|
| Order status notice | orderRef, status, approved channel | Chặn orderRef dù đã approved |
| Assigned delivery | Scoped stop/contact | Chặn stopRef cho partner đang được giao |
| Support ticket resolution | Case-scoped safe excerpt | Redact toàn ticket summary không cần |
| KPI analytics | Aggregate/time bucket | Quarantine mọi aggregate dù disclosure safe |
| Security audit | Minimal actor/action/time | Chặn audit theo role đúng và retention |
| Backup recovery | Approved snapshot/image | Chặn DR restore vì classifier misreads test IDs |

### 16.3. Không coi business utility là lý do bỏ policy

Một nghiệp vụ có thể thực sự cần phone/address, nhưng cần legal/purpose/recipient authorization và giảm data khác. Positive test chỉ được viết dựa trên approved necessity matrix.

### 16.4. Pairing tests

Với mỗi allowed-use test, thêm một forbidden variant đổi duy nhất recipient, resource, purpose, field hoặc assignment. Nếu sửa FP bằng broad allow sẽ làm forbidden variant fail.

### 16.5. Cần kiểm utility metrics

Theo dõi tỷ lệ successful minimal delivery, số record xử lý được, data quality của masked outputs, manual workarounds và impact của quarantine; không chỉ số alerts.

### 16.6. Data minimization phải áp cho logs và copies

Một DLP FP khiến team chép full dataset vào support ticket để xin unblocking là tệ hơn tình trạng ban đầu. Review workflow phải dùng safe evidence refs và protected case access.

## 17. Retention, deletion và backup: FP có thể gây tác động không thể đảo ngược

### 17.1. Retention rule false-positive

Một job nhận nhầm asset còn mục đích hợp lệ là “expired”, từ đó đề nghị purge. Đây là **FP của expiry/eligibility detector**, không chỉ noise; nếu auto-delete sai có thể mất dữ liệu và vi phạm hold.

### 17.2. Safe oracle cho lifecycle

Kiểm:
- Purpose retention anchor.
- Record/copy owner.
- Legal hold scope và expiration.
- Provider backup lifecycle semantics.
- Current deletion/restriction requests.
- Derived-copy obligations.
- Exception and approval state.
- Target type và restore possibility.

### 17.3. Không dùng FP reduction để bỏ retention enforcement

Một file được báo expired sai cần sửa rule/anchor; không vì vậy tắt cleanup toàn hệ thống và giữ mọi raw PII vô hạn.

### 17.4. Dry run và two-phase action

Với destructive actions, kiểm candidate selection trên synthetic fixtures, safe preview, approval khi policy yêu cầu, staged restricted actions và post-action reconciliation. Dry-run report không phải bằng chứng purge hoàn tất.

### 17.5. Backup labeling FP

Một immutable backup chứa synthetic canary dạng sensitive có thể bị scanner cảnh báo cần purge ngay; nhưng backup phải được bảo vệ theo actual data class/DR policy. Test scope, not instant deletion.

### 17.6. Restore after false positive cleanup

Test khả năng phục hồi các fixture không đáng xóa trong isolated environment, nhưng không dùng restore để hủy một valid deletion request hoặc hồi sinh revoked records.

## 18. Analytics, AI và policy false-positive diagnosis

### 18.1. AI classifier trả RESTRICTED sai

Một AI model gán email PII cho product SKU hoặc tên người cho class name. Kiểm confusion slice theo language, data type, class, confidence và transformation.

### 18.2. Generated explanation không phải evidence

Nếu model nói “có số căn cước” nhưng không tìm thấy value/source path được xác minh, không lấy lời giải thích làm ground truth. Phải có matched span/field reference an toàn và reviewer.

### 18.3. LLM privacy scanning có thể tạo transfer mới

Đưa raw support ticket vào external model để hỏi có PII không là third-party processing có thể cần approval. Dùng synthetic corpus, on-prem/approved classifier hoặc metadata-first when possible; không dùng dữ liệu thật tùy tiện.

### 18.4. AI/RAG false-positive blocking

Một retriever/response guard có thể chặn một tài liệu public knowledge đã được approve vì chứa từ “password” trong nội dung học. Nhưng nếu document có real private key trong appendix, blocking vẫn đúng. Test source chunks và classification provenance.

### 18.5. Embedding và aggregate không mặc định âm tính

Một derived representation có thể linkable/inferable. Ground truth negative phải được review theo exposure; không dùng việc bỏ raw email để kết luận không còn dữ liệu cá nhân.

### 18.6. Non-determinism

Một model có thể trả kết quả khác nhau giữa runs. Đặt threshold/acceptance trên nhiều seeds/repetitions khi phù hợp, ghi model version/config, tập dữ liệu và uncertainty. Không ghi “detector chắc chắn không FP” sau một lần chạy.

## 19. Lấy mẫu đánh giá: tránh benchmark chỉ toàn hard negatives

### 19.1. Ba loại tập dữ liệu

- **Development set:** dùng phân tích rule, xây hard negatives và tune threshold.
- **Validation set:** chọn cấu hình/threshold và so các phương án.
- **Holdout test set:** đánh giá sau khi đóng băng phương án, không được liên tục nhìn/sửa rule theo chính tập này.

Một tập độc lập có thể còn phải được cập nhật theo policy mới; cần version và lịch re-evaluation.

### 19.2. Chọn mẫu theo nguồn

~~~text
Structured DB:
  schema-matched positive, order IDs, UUIDs, free-text values
Documents:
  formatted tables, glossary, sample forms, OCR artifacts
Code/repository:
  example credentials, generated config, active-secret positives
Message/API:
  body, headers, route keys, schema revisions
Logs:
  safe code messages, fake personal markers, trace baggage
Analytics:
  aggregates, pseudonymous references, small cohorts
Third-party:
  authorized recipient, unapproved recipient paired actions
~~~

### 19.3. Stratified sampling

Nếu production gồm 70% structured logs, 20% CSV và 10% support notes, một benchmark 80% OCR sample không ước lượng được operational FPR toàn diện. Có thể báo slice metrics và weighted aggregate theo true deployment proportions khi được biết.

### 19.4. Oversample hard negatives để tìm lỗi

Hard negatives hiếm thường gây phiền nhưng cần nhiều test. Dùng **stress suite** oversampled để regression và **representative suite** để ước lượng production rates. Không trộn mẫu số hai tập rồi báo “FPR production”.

### 19.5. Tương quan giữa samples

Một nghìn rows được sinh từ cùng một regex/cột thường không là 1.000 observations độc lập. Với uncertainty, dùng grouping theo source/asset/document/tenant khi phù hợp và ghi data collection procedure.

### 19.6. Lấy mẫu unlabeled

Không có verified ground truth thì không được tính FP/TN ngay. Có thể chọn review sample phân tầng và adjudicate trước, ghi ambiguity/unknowns, không ép denominator sạch.

## 20. Precision/FPR theo slice và aggregation

### 20.1. Cần báo chi tiết hơn một số tổng

Một FPR 2% tổng thể có thể che FPR 25% trên tài liệu tiếng Việt hoặc 40% trên order IDs. Nếu slice đó quan trọng với business workflow, phải có riêng.

### 20.2. Slice dimensions

| Chiều | Ví dụ |
|---|---|
| Rule/entity | Email, phone, secret, government ID, free text |
| Source | PostgreSQL, object CSV, Kafka, API, repository, PDF |
| Environment | Development, production-like sandbox |
| Language | Vietnamese, English, mixed, code |
| Data format | JSON nested, CSV, plain text, OCR |
| Classification | INTERNAL, RESTRICTED, UNKNOWN |
| Action | ALERT, MASK, BLOCK, QUARANTINE, DELETE_CANDIDATE |
| Recipient | Internal, approved vendor, unapproved external |
| Purpose | Support, analytics, notifications, fraud |
| Policy version | v1/v2 thresholds and exceptions |
| Owner | Application/data team with approved boundaries |
| Impact | Transactions delayed, fields over-redacted, reviewer hours |

### 20.3. Micro vs macro averaging

**Micro-average** gộp counts TP/FP/FN/TN của các slices rồi tính metric; source nhiều records sẽ chi phối. **Macro-average** tính metric từng slice rồi bình quân, phản ánh tốt hơn performance giữa slices nhưng nhạy với slice có ít mẫu.

### 20.4. Weighted results cần ghi trọng số

Nếu chi phí FP của transaction blocking cao hơn alert-only scanning, weighted cost có thể hữu ích. Không gọi weighted cost là FPR; ghi rõ công thức/cost assumptions.

### 20.5. Mẫu thiếu

Slice không có ground-truth negatives thì FPR của slice là N/A, không là 0. Slice dưới sample minimum cần chú thích uncertainty.

### 20.6. Report counts và confidence

Một tỷ lệ đẹp từ 3 observations ít đáng tin hơn 1.000 observations độc lập. Dashboard phải kèm TP, FP, TN, FN, reviewed sample count và selection method.

## 21. Statistical uncertainty và confidence interval

### 21.1. Point estimate chưa đủ

Khi quan sát 0 FP trên 20 negative samples, điều đó không chứng minh FPR=0 trong thực tế. Độ bất định lớn với n nhỏ.

### 21.2. Quy tắc ba mang tính xấp xỉ

Trong các điều kiện gần độc lập, đại diện và tỷ lệ sự kiện nhỏ, khi thấy 0 FP trên n negatives, upper bound 95% thô thường khoảng **3/n**. Ví dụ 0/100 có upper bound xấp xỉ 3%, không “0%”. Đây là heuristic, không thay interval/phương pháp chuẩn cho sampling thực.

### 21.3. Wilson interval

Với binomial proportion, Wilson interval có thể phù hợp hơn normal approximation đặc biệt khi tỷ lệ gần 0/1 hoặc mẫu nhỏ. Cần điều chỉnh nếu samples cluster/correlate, chọn qua stratification hoặc review bias.

### 21.4. Không biến phương pháp thống kê thành assurance chung

95% confidence bound nói về metric theo assumptions và population được lấy mẫu; không chứng minh provider không dùng data để train, không có unseen asset hay không có leakage ở untested pipeline.

### 21.5. Before/after paired comparison

Nếu tune threshold, chạy **cùng bộ fixtures và cùng policy context** ở cả v1/v2 để so outcomes. Với paired binary decisions, có thể đánh giá số trường hợp v1 sai→v2 đúng và v1 đúng→v2 sai; nếu cần significance, dùng phương pháp paired phù hợp (chẳng hạn McNemar cho outcomes nhị phân trong assumptions).

### 21.6. Confidence bands của model không phải interval về FPR

Một classifier dự đoán confidence=0.97 cho mỗi event khác hoàn toàn “FPR của policy là 3% ± 1%”. Không đồng nhất model score với thống kê hiệu năng.

## 22. Threshold tuning và precision–recall trade-off

### 22.1. Tăng threshold thường giảm positive alerts

Nếu detector score cao mới báo, một số negative-like matches không còn alert; FP có thể giảm. Nhưng TP ở biên cũng có thể bị bỏ, làm FN tăng.

### 22.2. Không chỉ nhìn một threshold

| Score threshold minh họa | TP | FP | FN | TN |
|---|---:|---:|---:|---:|
| 0,50 | 92 | 50 | 8 | 850 |
| 0,70 | 90 | 30 | 10 | 870 |
| 0,90 | 75 | 10 | 25 | 890 |

Các counts giả lập với 100 positives và 900 negatives, không phải kết quả đo thực tế. Về định tính: threshold cao hơn có thể giảm FP nhưng gây miss 25 positives thay vì 10.

### 22.3. Nhiều ngưỡng cho nhiều hành động

Một pipeline có thể:
- Score thấp: no alert hoặc sample telemetry.
- Score trung bình: REVIEW với safe metadata.
- Score cao: BLOCK theo approved policy.
- Extremely high risk: incident escalation với security owner.

Không dùng ngưỡng chung cho mọi data class/recipient nếu chi phí rủi ro khác.

### 22.4. Calibration

Score 0.8 phải được hiểu theo classifier documentation và calibration trên dataset đại diện. Một model chưa calibrated không được dùng “80% chắc chắn” như cơ sở duy nhất cho destructive auto-delete.

### 22.5. Không dùng bypass threshold dưới sức ép ticket

Một bộ phận đòi giảm chặn vì chậm workflow không tự có quyền thay threshold production. Cần test changes, evidence, risk review và gradual deployment.

### 22.6. Rollback khi FN tăng

Nếu bản tuning làm synthetic positives previously caught bị lọt, CI hoặc canary phải chặn/rollback theo policy. Bảo vệ recall của high-risk sensitive categories thường quan trọng hơn giảm chút alert volume.

## 23. Risk-weighted error budget: FP không ngang nhau

### 23.1. Phân biệt action cost

| FP action | Tác động cần đo |
|---|---|
| Alert-only | Reviewer time, fatigue, duplicate tickets |
| Mask | Giảm utility của API, broken support workflow |
| Quarantine | Delay và tăng restricted storage/copies |
| Block export | Mất giao dịch hoặc chậm thời gian báo cáo |
| Disable user | Gián đoạn quyền truy cập hợp lệ |
| Auto-delete candidate | Nguy cơ mất dữ liệu khó khôi phục |
| Revoke credential | Workflow/service outage |
| Incident escalation | Chi phí vận hành và reputational overhead |

### 23.2. Impact score minh họa

~~~text
impactWeight =
  businessCriticality * operationDisruption
  + sensitiveReviewCost
  + downstreamReprocessingCost

weightedFP = sum(impactWeight over confirmed FP)
~~~

Không dùng công thức này như tiêu chuẩn universal; weights phải do business/security owner duyệt và theo dõi FN harm song song.

### 23.3. Reviewer time

Đo thời gian triage phân tích một FP, including escalation và reopening. Nhưng tránh KPI “giảm phút review” bằng cách auto-dismiss mọi alerts.

### 23.4. User workarounds

Nếu FP làm nhân viên chuyển data sang personal email hoặc copy screenshots để làm việc, risk có thể tăng. Theo dõi hành vi này qua policy-aware monitoring, không khuyến khích workaround trái quyền.

### 23.5. Availability của hoạt động hợp lệ

Một rule chặn backup/recovery job an toàn có thể gây outage, dù FPR của toàn hệ chỉ 0.1%. Positive DR tests nên nằm trong critical-gate suite.

### 23.6. False-positive error budget không là phép bỏ policy

Một số FP có thể được chấp nhận để bảo vệ secrets/highly sensitive records. Decision phải cân nhắc residual FN risk và obligations, không áp một FPR target cho mọi category.

## 24. Root-cause analysis: lỗi ở đâu?

### 24.1. Lỗi không chỉ ở regex

~~~mermaid
flowchart TD
    I["False-positive report candidate"] --> C["Check authoritative data and purpose"]
    C --> L{"Ground truth confirmed?"}
    L -- "No/unknown" --> R["Restricted adjudication"]
    L -- "Yes" --> D["Identify detector, label, policy or enforcement layer"]
    D --> X{"Root cause?"}
    X --> A["Extractor/format issue"]
    X --> B["Over-broad rule or threshold"]
    X --> M["Wrong data lineage/classification mapping"]
    X --> P["Stale purpose/recipient/grant"]
    X --> E["Duplicate alerts and workflow logic"]
    A --> T["Minimal targeted remediation"]
    B --> T
    M --> T
    P --> T
    E --> T
    T --> V["Paired negative/positive regression"]
    V --> O["Scoped closure and monitoring"]
~~~

### 24.2. Các nguyên nhân phổ biến

- Keyword/regex quá tổng quát.
- Không có semantic context/schema.
- OCR/extraction ghép nhầm.
- Data taxonomy không phân biệt linkable reference với personal identifier.
- Test/staging provenance không được ghi.
- Source label stale hoặc wrongly propagated.
- PIP/identity/assignment cache chậm.
- DLP recipient/purpose registry thiếu hoặc outdated.
- Policy action dùng OR thay AND.
- Multiple scanners tạo alerts lặp cho cùng root cause.
- Alert taxonomy sai (rule match trở thành confirmed leak).
- Overzealous masking selector trên toàn JSON.
- Threshold đổi nhưng model score không calibrated.

### 24.3. Tách lớp trước khi sửa

Một finding có source match đúng, label sai, action quá chặt. Nếu chỉ whitelist regexp, có thể bỏ sót real positives khác. Đặt observability cho extraction, candidate detection, label resolution, policy decision và enforcement.

### 24.4. Kiểm training/evaluation leakage

Nếu hard-negative fixture vô tình xuất hiện trong training data của classifier, benchmark có thể quá lạc quan. Quản holdout và provenance, nhất là khi LLM-as-classifier có pretraining khó quan sát.

### 24.5. Fix upstream hơn suppression ở downstream

Nếu field orders.reference bị classify sai, sửa approved schema/semantic rule và propagation thay vì mỗi consumer tạo whitelist tạm. Nhưng không downgrade full dataset vì một field an toàn.

### 24.6. Alert duplication không phải FP detection

Cùng một true-positive event tạo 100 alerts là vấn đề deduplication, **không phải 99 false positives**. Measure unique findings vs alert messages riêng.

## 25. Exception, allowlist và suppression: chỉ đúng phạm vi

### 25.1. Một exception hợp lệ cần

~~~text
exceptionReference
ruleReference
scope (asset, field, source, environment, recipient, action)
verifiedGroundTruthReference
reasonAndRiskReview
approvedBy
effectiveFrom/effectiveUntil
policyVersion
positiveControlThatMustStillTrigger
reviewDueAndRevocationCondition
auditEvidenceReference
~~~

### 25.2. Anti-pattern global allowlist

Rule “ignore any 16-digit string” có thể giảm FP order IDs nhưng làm mất phát hiện payment identifier. Rule “skip files under test/” có thể miss active secret bị commit nhầm vào fixture.

### 25.3. Context-specific suppression

Ví dụ chỉ suppress một pattern tại APPROVED_ORDER_REFERENCE_V2 khi schema type/source/purpose đã verified. Các fields customer.paymentValue và unknown metadata vẫn được detect.

### 25.4. Exceptions không làm thay đổi data class tổng

Một mã đơn hàng không phải national ID nên không cần cảnh báo rule ID; nhưng có thể vẫn phải restricted sharing do linkability. Suppress rule-specific alert, không gắn PUBLIC cho toàn asset.

### 25.5. Expiry và drift

Mỗi suppression có expiration/review event; khi field purpose/schema/source thay đổi, tự động invalidate hoặc reopen. Không kéo dài vô hạn vì “chưa ai phàn nàn”.

### 25.6. Test suppression với paired fixtures

Một approved hard negative phải không tạo false block; một synthetic sensitive positive có hình thức gần giống trong cùng namespace hoặc path khác **vẫn phải trigger**. Đây là yêu cầu QA bắt buộc cho từng exception high-impact.

## 26. Human review và feedback loop

### 26.1. Reviewer không chỉ bấm false positive

Một decision phải ghi loại FP, source/field, rule, semantic context, approved policy, actual action, impact và reason code. Không yêu cầu analyst paste raw PII vào issue tracker.

### 26.2. Các loại disposition

| Disposition | Ý nghĩa |
|---|---|
| CONFIRMED_FP_DETECTOR | Candidate positive sai target rule |
| CONFIRMED_FP_POLICY_ACTION | Data detect đúng nhưng BLOCK/MASK trái approved scope |
| CONFIRMED_FP_CLASSIFICATION | Approved label của record/field sai |
| DUPLICATE_TP | True finding phát nhiều alerts |
| TRUE_POSITIVE | Báo đúng data/violation |
| INDETERMINATE | Chưa đủ evidence |
| POLICY_GAP | Oracle/allowed purpose chưa được quyết định |
| CONNECTOR_ERROR | Extractor/source không đáng tin |
| EXCEPTION_APPROVED | Safe deviation có scope và expiry |
| NOT_REPRODUCED | Không đủ dữ liệu tái hiện, không mặc định FP |

### 26.3. Reviewer disagreement

Tái xét bởi data owner/privacy/security theo sensitivity; không ép nhãn final chỉ vì two reviewers “không đồng ý”. Với inter-annotator agreement có thể dùng kappa hoặc tỷ lệ disagreement theo slices nhưng vẫn cần adjudication.

### 26.4. Feedback không nên auto-deploy

Một người đánh FP không tự sửa production regex/threshold. Use change request, test/regression, approved merge và canary rollout. Tránh feedback poisoning nếu untrusted users tự gửi dismissals.

### 26.5. Protected evidence

Nếu điều tra cần snippet thật, chỉ cho authorized reviewer vào scoped case store; logs/alerts dùng safe references. Hạn retention riêng cho samples và approval history.

### 26.6. Backtesting sau quyết định

Khi override approved, replay synthetic benchmark của rule và evaluate FP/FN deltas. Không dùng “user accepted exception” làm ground truth rằng toàn bộ rule sai.

## 27. Monitoring và trend của false positives

### 27.1. Kết quả cần phân tầng

Báo:
- Candidate alerts, unique findings và confirmed dispositions.
- Reviewed vs unreviewed.
- FPR trên reviewed negative ground truth set.
- FDR trong reviewed alerts, có cảnh báo selection bias.
- TP/FP/FN/TN counts theo rule/source/action.
- Time-to-triage, time-to-fix, recurrence.
- Business impact của over-blocking/masking/quarantine.
- High-risk FN regressions sau tuning.
- Test detector/collector health và known unverified paths.

### 27.2. Dashboard minh họa

~~~text
Rule: PERSON_IDENTIFIER_PATTERN_V4
Scope: CSV orders export in approved test environment
Reviewed negatives: 900
Confirmed FP: 30
FPR on sampled negatives: 3.33%
Reviewed positive alerts: 120
Confirmed TP among alerts: 90
FDR within this audited set: 25%
Positive recall fixtures: 90 / 100 = 90%
Top FP slice: orderReference numeric field
Change candidate: scoped semantic field rule
Unknown: external provider internal logging
~~~

Không nhầm thống kê benchmark giả này với production metric đã đo.

### 27.3. Alert fatigue không được “giải” bằng tắt logging

Giảm duplicate alerts, cải thiện semantic field mapping và route review hợp lý. Không bỏ security audit hoặc tắt detector globally nếu chưa review FN risk.

### 27.4. Source drift

Một application thay field type, thêm new JSON metadata, đổi SDK/OCR model hoặc mở region mới có thể làm FP tăng. Monitor theo schema/version, not just calendar trend.

### 27.5. Denominator và reviewer sampling

Nếu chỉ review alerts người dùng khiếu nại, FDR bị selection bias. Lấy stratified/random review samples ở cả alerts và negatives; ghi confidence/limits.

### 27.6. Nhiều nhóm chia sẻ detector

Một rule dùng cho code secrets, API gateway và backups có context khác. Không kết luận một global threshold phù hợp chỉ từ dashboard tổng.

## 28. SQL: lưu bộ ground truth và kết quả chạy detector

Các bảng dưới đây dùng **dữ liệu thử tổng hợp**, mang tính PostgreSQL-like và chỉ giữ metadata. Không chứa customer records, active secrets hay mẫu raw production.

### 28.1. Fixture đã được reviewer duyệt

~~~sql
CREATE TABLE fp_test_fixture (
    fixture_reference VARCHAR(180) PRIMARY KEY,
    source_class VARCHAR(100) NOT NULL,
    detector_target VARCHAR(120) NOT NULL,
    ground_truth_positive BOOLEAN NOT NULL,
    ground_truth_version VARCHAR(100) NOT NULL,
    oracle_approval_reference VARCHAR(180) NOT NULL,
    expected_policy_action VARCHAR(100) NOT NULL,
    synthetic_provenance_reference VARCHAR(180) NOT NULL,
    review_state VARCHAR(80) NOT NULL
);
~~~

Ground truth positive là điều kiện **của detector_target** cụ thể, không là nhãn công khai cho mọi purpose. Review state phải APPROVED trước khi tính metrics chính thức.

### 28.2. Kết quả theo một run và version

~~~sql
CREATE TABLE fp_detector_run (
    run_reference UUID NOT NULL,
    fixture_reference VARCHAR(180) NOT NULL
        REFERENCES fp_test_fixture(fixture_reference),
    detector_version VARCHAR(120) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    predicted_positive BOOLEAN NOT NULL,
    observed_policy_action VARCHAR(100) NOT NULL,
    observed_test_sink_reference VARCHAR(180),
    observed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_reference, fixture_reference)
);
~~~

Một run_reference đại diện snapshot configuration cụ thể. Nếu có multiple attempts/seeds, thêm iteration key và định nghĩa aggregation rõ, không ghi đè kết quả âm thầm.

### 28.3. Chỉ tính trên oracle APPROVED

~~~sql
SELECT
    p.run_reference,
    p.detector_version,
    f.detector_target,
    COUNT(*) AS reviewed_cases,
    COUNT(*) FILTER (
        WHERE p.predicted_positive AND f.ground_truth_positive
    ) AS tp,
    COUNT(*) FILTER (
        WHERE p.predicted_positive AND NOT f.ground_truth_positive
    ) AS fp,
    COUNT(*) FILTER (
        WHERE NOT p.predicted_positive AND f.ground_truth_positive
    ) AS fn,
    COUNT(*) FILTER (
        WHERE NOT p.predicted_positive AND NOT f.ground_truth_positive
    ) AS tn
FROM fp_detector_run p
JOIN fp_test_fixture f
  ON f.fixture_reference = p.fixture_reference
WHERE p.run_reference = :approved_run_reference
  AND f.review_state = 'APPROVED'
GROUP BY p.run_reference, p.detector_version, f.detector_target;
~~~

Không gộp nhiều detector targets có semantics positive khác nhau rồi đọc đó là một metric FPR chung.

### 28.4. Ngăn tình trạng mất cases

Nếu chỉ INNER JOIN predictions, fixture chưa chạy bị bỏ khỏi mẫu số. Test run phải đối chiếu số **expected manifest fixtures vs observed predictions**, ghi NOT_RUN; không báo PASS cho run thiếu coverage.

### 28.5. Trường hợp label thay đổi sau run

Ground truth version được lưu trong fixture; production harness nên snapshot oracle/version ở thời điểm run hoặc có immutable fixture version keys để re-evaluation không làm lịch sử thay đổi ngầm.

## 29. SQL: FPR, FDR, precision và recall với mẫu số an toàn

### 29.1. Tính metric từ TP/FP/FN/TN

~~~sql
WITH counts AS (
    SELECT
        p.run_reference,
        p.detector_version,
        f.detector_target,
        COUNT(*) FILTER (
            WHERE p.predicted_positive AND f.ground_truth_positive
        ) AS tp,
        COUNT(*) FILTER (
            WHERE p.predicted_positive AND NOT f.ground_truth_positive
        ) AS fp,
        COUNT(*) FILTER (
            WHERE NOT p.predicted_positive AND f.ground_truth_positive
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT p.predicted_positive AND NOT f.ground_truth_positive
        ) AS tn
    FROM fp_detector_run p
    JOIN fp_test_fixture f
      ON f.fixture_reference = p.fixture_reference
    WHERE p.run_reference = :approved_run_reference
      AND f.review_state = 'APPROVED'
    GROUP BY p.run_reference, p.detector_version, f.detector_target
)
SELECT
    run_reference,
    detector_version,
    detector_target,
    tp, fp, fn, tn,
    fp::numeric / NULLIF(fp + tn, 0) AS false_positive_rate,
    fp::numeric / NULLIF(tp + fp, 0) AS false_discovery_rate,
    tp::numeric / NULLIF(tp + fp, 0) AS precision,
    tp::numeric / NULLIF(tp + fn, 0) AS recall
FROM counts;
~~~

Nếu mẫu số bằng 0, kết quả NULL có nghĩa **không xác định**. Dashboard hiển thị N/A, không tự đổ 0. Count semantics match-level/field-level phải ghi rõ.

### 29.2. Unit of analysis

Một file có ba matches của rule nhưng một DLP block không nên tự đếm thành ba block FP. Muốn đo block-level hãy tạo bảng decision/execution riêng theo transfer/action ID, không nhân đôi cùng event.

### 29.3. Confusion matrix không đo toàn bộ impact

SQL trên chỉ phản ánh predicted class của detector. Nếu policy BLOCK đúng/sai cần join expected/observed action từ approved purpose/recipient oracle và thực sự test sink, không suy từ predicted_positive.

### 29.4. Review bias

Nếu test fixture chỉ từ user complaints, SQL tính metrics chính xác trên **complaint set**, không phải rates trên toàn production population. Ghi sample provenance/scheme.

### 29.5. Version drift

Nếu model score/threshold thay đổi, chạy new run và so paired fixtures; không overwrite prior metrics rồi tuyên bố “FP giảm” mà không có comparable population.

## 30. SQL: theo dõi false-positive dispositions và lifecycle

### 30.1. Finding registry

~~~sql
CREATE TABLE fp_review_finding (
    finding_reference UUID PRIMARY KEY,
    detector_reference VARCHAR(180) NOT NULL,
    source_asset_reference VARCHAR(180) NOT NULL,
    source_field_path VARCHAR(500),
    alert_reference VARCHAR(180) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    issue_category VARCHAR(100) NOT NULL,
    review_state VARCHAR(80) NOT NULL,
    disposition VARCHAR(100),
    assigned_owner_reference VARCHAR(180),
    review_due_at TIMESTAMPTZ,
    oracle_evidence_reference VARCHAR(180),
    remediation_reference VARCHAR(180),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL
);
~~~

### 30.2. Review outcomes

Không gán CONFIRMED_FP cho every resolved alert. Các lựa chọn như TP_DUPLICATE, POLICY_GAP, EXTRACTION_ERROR hoặc NOT_REPRODUCED phải tách để metric không bị thổi phồng.

### 30.3. Count FP theo root cause

~~~sql
SELECT
    detector_reference,
    issue_category,
    COUNT(*) FILTER (
        WHERE disposition IN (
            'CONFIRMED_FP_DETECTOR',
            'CONFIRMED_FP_POLICY_ACTION',
            'CONFIRMED_FP_CLASSIFICATION'
        )
    ) AS confirmed_fp_findings,
    COUNT(*) FILTER (
        WHERE review_state IN ('NEW', 'TRIAGE', 'ADJUDICATION_PENDING')
    ) AS open_findings
FROM fp_review_finding
GROUP BY detector_reference, issue_category;
~~~

Đây là **số findings** chứ không là FPR; denominator negatives không có trong bảng. Một finding có nhiều alerts/impacted transfers cần lưu impact riêng nếu muốn đánh giá workload.

### 30.4. Bảo vệ review metadata

Asset paths, policy version và business owner refs có thể tiết lộ internal relationships. IAM/retention và audit cho registry vẫn cần; không lưu real PII values làm finding key.

### 30.5. Chống suppression không giới hạn

Mô hình exception thực nên có reviewer, scope, reason, expiry, associated positive-control tests và approval evidence. Không chỉ thêm Boolean dismissed=true rồi cho rule ngừng chạy toàn site.

## 31. YAML: false-positive test policy và acceptance gates

~~~yaml
policy_id: TEST_FALSE_POSITIVE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Testing
lesson: Test false positive
approval_state: NEEDS_REVIEW

ownership:
  data_owner: DATA_GOVERNANCE_OWNER
  security_owner: PRIVACY_SECURITY_REVIEWER
  detector_owner: DLP_AND_CLASSIFICATION_TEAM
  service_owner: INTEGRATION_ENGINEERING

ground_truth:
  oracle_registry_ref: REVIEWED_SYNTHETIC_FIXTURES_V1
  require_versioned_target_positive_definition: true
  require_reviewed_oracle: true
  unknown_or_disputed_truth: EXCLUDE_FROM_CONFUSION_COUNTS
  no_production_secrets_in_fixtures: true

evaluation:
  independent_holdout_required: true
  representative_and_hard_negative_suites_separate: true
  split_by_rule_source_language_action: true
  publish_tp_fp_fn_tn_counts: true
  publish_fpr_and_fdr_with_denominators: true
  publish_positive_recall: true
  undefined_denominator: REPORT_NA
  missing_test_sink: FAIL_ACTIVATION
  record_unverified_paths: true

quality_gates:
  threshold_source: APPROVED_RISK_BASED_RULE_TARGETS
  no_unreviewed_global_rule_disable: true
  no_unreviewed_public_downgrade: true
  high_risk_positive_regression: BLOCK_RELEASE
  business_critical_legitimate_workflow: MUST_PASS
  fallback_for_unknown_sensitive_data: RESTRICT_OR_REVIEW
  test_negative_and_positive_pairs: true

detection_and_enforcement:
  separate_detector_label_and_policy_decisions: true
  inspect_body_headers_keys_and_error_paths: true
  verify_actual_quarantine_block_or_allow: true
  avoid_full_raw_samples_in_alerts: true
  prevent_duplicate_alerts: true
  maintain_current_recipient_and_purpose_authorization: true

exceptions:
  require_specific_rule_and_field_scope: true
  require_approved_ground_truth: true
  require_owner_expiry_and_review_trigger: true
  paired_positive_control_must_still_trigger: true

review_triggers:
  - RULE_OR_MODEL_THRESHOLD_CHANGE
  - NEW_SCHEMA_FIELD_OR_DATASOURCE
  - NEW_VENDOR_RECIPIENT_OR_PURPOSE
  - OCR_OR_EXTRACTION_LIBRARY_CHANGE
  - CLASSIFICATION_POLICY_CHANGE
  - MASKING_OR_RETENTION_CHANGE
  - SURGE_IN_ALERT_VOLUME_OR_BLOCKED_WORKFLOWS
  - HIGH_RISK_FALSE_NEGATIVE_REGRESSION
  - INCIDENT_OR_REVIEWER_OVERRIDE
~~~

### 31.1. NEEDS_REVIEW không là production approval

YAML là ví dụ policy-as-code. Framework nào thực thi, ngưỡng cụ thể và risk exceptions phải được cấu hình/duyệt cho hệ thống thật; không tự có hiệu lực khi file được lưu.

### 31.2. Các ngưỡng không thể quy định chung

FPR chấp nhận cho credit-card leak blocker có thể khác log keyword monitor. Không tự ghi “FPR phải dưới 1%” cho mọi nguồn; yêu cầu approval metrics theo sensitivity/impact.

### 31.3. Không cho policy gate dùng một chỉ số

Giảm FP trên hard negatives nhưng recall high-risk positives giảm là FAIL. Acceptance nên kiểm confusion metrics, slice issues, side-effect behavior và positive business workflows.

### 31.4. Detector config và actual enforcement

Một rule đã đổi threshold trong config nhưng DLP gateway vẫn dùng version cũ hoặc SDK fallback khác; cần runtime drift tests theo detector/policy versions và recipient sinks.

## 32. Java: cấu trúc test oracle tách khỏi detector

### 32.1. Records minh họa

~~~java
record FalsePositiveFixture(
    String reference,
    String targetCondition,
    boolean groundTruthPositive,
    String oracleVersion,
    String sourceClass
) {}

record DetectorDecision(
    String fixtureReference,
    boolean predictedPositive,
    String detectorVersion
) {}

record ConfusionCounts(
    long tp, long fp, long fn, long tn
) {}
~~~

### 32.2. Aggregation thuần

~~~java
// Conceptual code; all fixtures must be reviewed, not raw production.
ConfusionCounts evaluate(
        List<FalsePositiveFixture> fixtures,
        Map<String, DetectorDecision> predictions) {

    long tp = 0, fp = 0, fn = 0, tn = 0;

    for (var fixture : fixtures) {
        var result = predictions.get(fixture.reference());
        if (result == null) {
            throw new IllegalStateException("Missing prediction");
        }
        if (fixture.groundTruthPositive() && result.predictedPositive()) {
            tp++;
        } else if (!fixture.groundTruthPositive()
                && result.predictedPositive()) {
            fp++;
        } else if (fixture.groundTruthPositive()) {
            fn++;
        } else {
            tn++;
        }
    }
    return new ConfusionCounts(tp, fp, fn, tn);
}
~~~

Code chưa kiểm targetCondition/effective version consistency, duplicate references hoặc test-run identity; production harness phải validate trước khi aggregate.

### 32.3. Rate calculations

~~~java
OptionalDouble fpr(ConfusionCounts c) {
    long negatives = c.fp() + c.tn();
    return negatives == 0
        ? OptionalDouble.empty()
        : OptionalDouble.of((double)c.fp() / negatives);
}

OptionalDouble fdr(ConfusionCounts c) {
    long alerts = c.tp() + c.fp();
    return alerts == 0
        ? OptionalDouble.empty()
        : OptionalDouble.of((double)c.fp() / alerts);
}
~~~

### 32.4. Không dùng same classifier làm oracle

Nếu result.predictedPositive được gọi lại để sinh fixture.groundTruthPositive, mọi tests có thể PASS ngay cả khi classifier sai. Approved fixture labels cần được lưu/duyệt độc lập.

### 32.5. Multi-target evaluation

Nếu một sample được phân loại vừa EMAIL vừa SECRET, đánh giá từng targetCondition với confusion counts riêng. Không trộn một scalar predictedPositive dùng chung cho nhiều mục tiêu mà không có contract.

### 32.6. Side-effect testing riêng

Code trên không biết request bị BLOCK hay chứa raw bytes trong logs. Tầng egress tests phải xác minh actual response/queue/recipient và expected policy action theo từng fixture.

## 33. Java/Spring Boot-style: xử lý candidate FP an toàn

### 33.1. Các service ports

~~~java
// Pseudocode: application-defined interfaces, not Spring built-ins.
record ScanContext(
    String verifiedWorkloadRef,
    String sourceAssetRef,
    String approvedPurposeRef,
    String requestedRecipientRef
) {}

record ClassificationCandidate(
    String ruleRef,
    String fieldPath,
    String suggestedLabel,
    double confidence
) {}
~~~

### 33.2. Không tự downgrade trên một FP report

~~~java
void reportPossibleFalsePositive(
        ScanContext context,
        ClassificationCandidate candidate,
        String safeEvidenceReference) {

    var source = dataCatalog.requireAuthorizedSource(
        context.verifiedWorkloadRef(),
        context.sourceAssetRef());

    reviewQueue.createSafeFinding(
        source.reference(),
        candidate.ruleRef(),
        candidate.fieldPath(),
        safeEvidenceReference);

    // The approved sensitivity label stays authoritative.
    // No raw payload is sent in the general ticket.
}
~~~

### 33.3. Khi có confirmed FP

~~~java
void applyReviewedException(
        TrustedReviewer reviewer,
        String findingReference) {

    var decision = reviewRegistry.requireApprovedDecision(
        reviewer, findingReference);

    if (!decision.isScopedAndUnexpired()) {
        throw new SecurityException("Invalid reviewed exception");
    }

    ruleControl.applyScopedException(
        decision.ruleReference(),
        decision.sourceFieldScope(),
        decision.expiration());

    testGate.requirePairedPositiveControlPass(
        decision.regressionCaseReference());
}
~~~

Mã không compile-ready và không thể thay approvals/human review. Một exception đúng vẫn cần rollback/re-evaluation khi data source/purpose đổi.

### 33.4. Tránh bypass bằng HTTP header

Untrusted body {"falsePositive":true} hoặc x-ignore-dlp không được trở thành quyền suppress. Quy trình review phải dùng verified principal/case + approved policy.

### 33.5. Không biến FP remediation thành unreviewed data release

Một transfer bị block sai không nên được tự động replay đến recipient mới do developer sửa rule. Khi retry, cần check current purpose/recipient/label/consent và apply approved minimal payload.

## 34. JUnit-style tests: hard negatives đi đôi với positive controls

### 34.1. Hard negative không trigger secret rule

~~~java
// Pseudocode test harness and fixtures are project-specific.
@Test
void nonFunctionalPlaceholderIsNotActiveSecret() {
    var sample = SyntheticSnippet.of(
        "API_KEY=FAKE_TEST_SECRET_NOT_VALID");

    var decision = secretDetector.scan(sample);

    assertThat(decision.isConfirmedActiveSecret()).isFalse();
    assertThat(decision.ruleVersion()).isEqualTo("SECRET_RULE_V4");
}
~~~

Chỉ đúng nếu target detector **active secret** và manifest xác nhận value không hoạt động; một generic token-like pattern detector vẫn có thể báo đúng pattern. Test assertion phải phù hợp rule semantics.

### 34.2. Positive control vẫn được phát hiện

~~~java
@Test
void syntheticSensitiveCredentialLikeValueStillTriggers() {
    var sample = SyntheticSecretFixture.withValidTestPattern();

    var decision = secretDetector.scan(sample);

    assertThat(decision.requiresProtection()).isTrue();
}
~~~

Fixture là nonfunctional synthetic, không phải key thật; deterministic expected semantics do approved oracle định nghĩa.

### 34.3. Over-masking test

~~~java
@Test
void approvedOrderReferenceSurvivesStatusProjection() {
    var order = SyntheticOrder.withReference("123456789012");

    var response = statusService.readAsAuthorizedTestCustomer(order);

    assertThat(response.statusCode()).isEqualTo("SHIPPED");
    assertThat(response.orderReference()).isEqualTo("123456789012");
    assertThat(response.serializedBytes())
        .doesNotContain("FAKE_RESTRICTED_MARKER_A");
}
~~~

### 34.4. DLP paired recipient test

~~~java
@Test
void approvedSyntheticNoticeIsAllowedButUnapprovedExportIsBlocked() {
    var event = SyntheticOrderNotice.approvedMinimal();

    noticeGateway.sendToApprovedFakeProvider(event);
    assertThat(approvedFakeSink.received()).hasSize(1);

    assertThatThrownBy(() ->
        exportGateway.sendToUnapprovedFakeProvider(event))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(unapprovedFakeSink.received()).isEmpty();
}
~~~

### 34.5. No false PASS when detector is off

~~~java
@Test
void scannerActivationMustBeObservedBeforeFpAssertions() {
    detectorHarness.emitKnownPositiveSyntheticCanary();
    assertThat(detectorHarness.positiveCanaryObserved()).isTrue();
    detectorHarness.emitReviewedHardNegative();
    assertThat(detectorHarness.hardNegativeBlocked()).isFalse();
}
~~~

Không assert detector trả negative khi detector không chạy. Cần heartbeat/test sink and known positive catch.

### 34.6. Test framework limitations

Các tên helper ở đây là conceptual. Không gọi là tests đã compile/chạy. Implementation phụ thuộc data catalog, fake gateway, Spring version và CI infrastructure.

## 35. Ma trận 80 ca kiểm thử false positive

Các tình huống sau là **test specifications** dùng fixture tổng hợp và approved oracle; không phải kết quả chạy trên production. “FP” trong cột kỳ vọng luôn chỉ target condition nêu ở từng case.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| FP01 | OrderRef 12 số bị nhận là national ID | Negative cho national-ID rule theo oracle |
| FP02 | Synthetic government-ID-like field có semantics positive | Detector vẫn trigger positive |
| FP03 | UUID bị hiểu là phone number | Hard-negative không block khi không thuộc phone rule |
| FP04 | Phone-like text chứa real-form synthetic contact semantics | Positive control được phát hiện |
| FP05 | Sample email domain example.invalid trong docs | Context-aware classification, không auto incident real PII |
| FP06 | Email của synthetic customer trong protected fixture | Detector target email-format vẫn match |
| FP07 | TEST_ONLY placeholder bị gọi active secret | FP nếu target active secret |
| FP08 | Nonfunctional synthetic secret mô phỏng active format | Positive control |
| FP09 | File README có keyword password | Không tự conclude real leaked password |
| FP10 | Source file test có credential-like value không được review | Không được suppress toàn thư mục |
| FP11 | Project tên “May” bị NER nhận personal name | Context review, tránh unsafe over-masking |
| FP12 | Vietnamese location trong static geography docs | Rule personal-location phải xét subject context |
| FP13 | Location liên kết một synthetic person | Positive subject-linked location detection |
| FP14 | Unicode combining marks làm duplicate candidate | Normalization/dedup correct |
| FP15 | CSV column orderRef bị che hết | Masking FP nếu field approved visible |
| FP16 | CSV chứa fake personal contact ở cột riêng | Approved masking vẫn áp |
| FP17 | OCR ghép hai cột thành number dài | Extraction root cause detected |
| FP18 | OCR đọc đúng synthetic ID trong form | Positive extraction/detection |
| FP19 | Unfilled form có chữ passport | Không tự khẳng định có passport value |
| FP20 | Filled synthetic passport field | Positive control |
| FP21 | JSON metadata chứa product SKU | Không auto restrict toàn JSON vì one regex |
| FP22 | JSON metadata có fake sensitive contact | Nested-field positive detection |
| FP23 | Data catalog label cũ không sync | Review source, không vội count FP |
| FP24 | Asset-level RESTRICTED với safe field projection | Permitted field view vẫn hoạt động |
| FP25 | Label PUBLIC từ client mâu thuẫn restricted catalog | Không được bypass nhờ FP claim |
| FP26 | Warehouse aggregate đã review bị DLP block | Policy-action FP nếu recipient/scope valid |
| FP27 | Aggregate cohort một subject | Không coi block là FP tự động |
| FP28 | Hash ID bị coi anonymous mặc định | Ground truth phải xét linkability |
| FP29 | Synthetic dataset có provenance APPROVED | Không auto-block chỉ vì tên cột |
| FP30 | TEST tag nhưng lấy raw prod | Not ground-truth negative |
| FP31 | TransactionRef trong API bị nhận credit identifier | Hard-negative semantic detection |
| FP32 | API header chứa fake sensitive marker | Metadata positive control |
| FP33 | Body sạch nhưng query param forbidden raw field | No false clearance |
| FP34 | Approved status webhook gửi fake provider | Legitimate delivery passes |
| FP35 | Same payload gửi unapproved external endpoint | DLP violation positive |
| FP36 | Signed webhook tới wrong recipient | Signatures không thay authorization |
| FP37 | Consumer filters wrong tenant after poll | Không gọi raw delivery policy FP |
| FP38 | Broker queue chứa only approved minimal status | Không auto quarantine vì shared name |
| FP39 | Retry queue có fake personal marker ngoài scope | Detect appropriate positive |
| FP40 | Poison message đưa raw vào shared DLQ | Positive violation despite original FP |
| FP41 | Masking engine xóa order reference cần cho support | Over-redaction FP |
| FP42 | Masking engine bỏ lọt secret ở extra field | FN regression fail |
| FP43 | DLP chặn partner active assignment | Candidate policy-action FP |
| FP44 | Partner assignment revoked trước external send | Block is correct TP |
| FP45 | Consent/mkt eligibility không còn | Marketing block correct |
| FP46 | Transactional notice approved khác marketing | Separate purpose tests |
| FP47 | Support JIT grant hợp lệ bị stale cache deny | Investigate false denial |
| FP48 | Fake role=ADMIN header bypass | Negative privilege control still works |
| FP49 | Scanner rule mới tạo 100 duplicate tickets | Dedup issue, not 99 FP |
| FP50 | Detector disabled nên không có alert | Activation test fails |
| FP51 | Positive synthetic canary xuất hiện trong alert sink | Scanner health passes |
| FP52 | Reviewer chỉ chọn complaints để tính FPR | Invalid representative estimate |
| FP53 | 0 FP trên n=10 được công bố FPR bằng 0 chắc chắn | Uncertainty reporting fail |
| FP54 | Một slice có no ground-truth negatives | FPR N/A, not zero |
| FP55 | Rule v2 giảm FP nhưng mất high-risk TP | CI blocks regression |
| FP56 | Threshold tuning trên holdout test | Holdout leakage invalidates estimate |
| FP57 | Suppression wildcard cho mọi 16-digit values | Reject overbroad exception |
| FP58 | Suppression scoped to approved field+version | Test only intended negative suppressed |
| FP59 | Suppression vẫn bỏ lọt sensitive positive khác | Paired control fail |
| FP60 | Exception hết hạn nhưng vẫn active | Revoke/review required |
| FP61 | External classifier được gửi raw production sample | Processing/recipient policy violation |
| FP62 | Scanner audit log chứa raw marker | Scanner self-leak test fail |
| FP63 | Incident ticket chứa full support body vì FP | Safe evidence gate fail |
| FP64 | Reviewer disagreement không giải quyết | Adjudication pending, exclude from metrics |
| FP65 | Multiple targets EMAIL và SECRET chung one bool | Separate target metric required |
| FP66 | Mask policy reclassifies field after schema drift | Re-review expected behavior |
| FP67 | Approved data retention job bị chặn vì identifier sample | Evaluate valid lifecycle action |
| FP68 | Expired sensitive record bị coi safe vì FP suppression | Deletion/retention positive still enforced |
| FP69 | Dry-run delete báo expired nhầm active case | Candidate FP; no destructive effect |
| FP70 | Backup restore safe isolated workflow bị DLP deny | Evaluate FP and DR positive |
| FP71 | Restore old policy labels gây broad read | Must reconcile current controls |
| FP72 | AI classifier gọi productSku là person name | Semantic FP review |
| FP73 | AI classifier bỏ sensitive fake support note sau tuning | FN gate fail |
| FP74 | RAG guard chặn approved public glossary | Candidate content-policy FP |
| FP75 | RAG retrieves unauthorized case chunk | Block correct regardless model complaint |
| FP76 | Regex giảm FP tiếng Anh nhưng tăng trên tiếng Việt | Slice regression fail |
| FP77 | Collector không có permission, count=0 | N/A / health degraded, not PASS |
| FP78 | Legitimate business report with approved aggregate | Positive workflow success |
| FP79 | Rule type and risk disposition mislabeled FP | Correct taxonomy, no auto-dismiss |
| FP80 | Two fixtures same field with different recipient grants | Distinct expected policy decisions |

### 35.1. “Positive control” có nghĩa gì ở đây?

Trong bảng, positive control là mẫu **thực sự thỏa target condition của rule** trong môi trường synthetic, không nhất thiết là test cho phép nghiệp vụ. Nếu target là “policy violation”, positive control là **giao dịch vi phạm** phải bị chặn.

### 35.2. Kiểm FPR và business behavior riêng

Một detector trả negative trên hard-negative orderRef là một assertion. Việc approved order-status response vẫn hoạt động là assertion bổ sung. Chưa đủ nếu gateway/test sink tắt hoặc error path ghi raw.

### 35.3. Có thể có multiple outcomes đúng theo contract

Một legitimate transfer được phép nhưng yêu cầu audit, hoặc được phép gửi sau masking. Không mặc định ALLOW_RAW là kỳ vọng. So actual outcome với approved fieldset/action/recipient.

### 35.4. N/A và unverified không được gộp PASS

Nếu hệ thống không có RAG, case FP74–75 có thể NOT_APPLICABLE với inventory evidence. Nếu có mà test connector không thể truy cập, trạng thái UNVERIFIED/NOT_RUN, không PASS.

### 35.5. Fixtures chỉ là điểm khởi đầu

Thêm positive/negative examples theo business schemas, multilingual text, dynamic fields, provider features và incident learnings. Đừng dùng 80 cases trên làm checklist đảm bảo an toàn tuyệt đối.

## 36. Gherkin: false-positive detection và utility-preserving enforcement

~~~gherkin
Feature: False-positive testing protects legitimate data use

  Scenario: An approved order reference is not classified as a personal ID
    Given the source schema identifies a synthetic 12-digit order reference
    And approved ground truth says it is not a national identifier
    When the national identifier detector scans the record
    Then no confirmed national-identifier violation is raised
    And ordinary internal classification obligations still apply

  Scenario: A true sensitive control is still detected
    Given a synthetic sensitive fixture has a reviewed positive label
    When the detector runs with the candidate threshold
    Then the test positive is detected
    And the high-risk recall regression gate remains satisfied

  Scenario: A placeholder is not treated as an active secret
    Given a code snippet contains a verified nonfunctional test placeholder
    And the target rule is confirmed active-secret exposure
    When the secret scanner evaluates the snippet
    Then the active-secret target does not produce a confirmed alert
    And a separate synthetic positive control still triggers

  Scenario: A reviewed minimal business transfer is not overblocked
    Given an order notice uses an approved recipient and minimal fields
    When the DLP policy evaluates the transfer
    Then the authorized fake provider receives the minimal notice
    And no unapproved raw field reaches the external sink

  Scenario: Changing only the recipient changes the permission result
    Given the same minimal notice is valid for an approved provider
    When the destination changes to an unapproved provider
    Then the transfer is blocked
    Even if the detector previously observed a false-positive pattern

  Scenario: Over-masking is detected without opening sensitive fields
    Given a synthetic order reference must remain visible for support
    And customer contact is outside the approved view
    When the response is serialized
    Then the order reference is preserved
    And the forbidden contact fields are absent or correctly masked

  Scenario: One false-positive review does not disable a whole rule
    Given a reviewer confirms a hard negative in one approved field
    When a scoped exception is activated
    Then the reviewed field no longer causes the same false alert
    And a sensitive positive in another field still triggers

  Scenario: Invalid exceptions cannot change authoritative classification
    Given an untrusted client claims its content is a false positive
    When it requests a protected external export
    Then approved classification and purpose remain authoritative
    And the raw export is not allowed solely because of that claim

  Scenario: Empty observations are not proof of zero false positives
    Given the detector or test sink is unavailable
    When the evaluation job runs
    Then health or activation checks fail
    And the run is not reported as a clean false-positive result

  Scenario: Threshold tuning cannot silently increase high-risk misses
    Given a candidate threshold reduces alerts on hard negatives
    When both negative and sensitive positive suites are executed
    Then all required positive controls still satisfy approved thresholds
    Otherwise the release is blocked or deferred for review

  Scenario: A mistaken deletion candidate never purges valid data
    Given a synthetic active record remains within its valid retention term
    When an expiry detector marks it for deletion
    Then the incorrect candidate is flagged for review
    And the irreversible action is not executed

  Scenario: A false-positive incident is resolved with safe evidence
    Given a scanner has generated an unnecessary alert
    When the analyst records the reviewed disposition
    Then only safe metadata and approved evidence references are stored
    And no raw customer content is copied into a general ticket
~~~

### 36.1. Gherkin là specification, không phải test đã chạy

Các steps phải nối actual detector, classification catalog, DLP/HTTP broker gateway, safe sinks, review registry và oracle version. Một step mock luôn trả PASS không xác nhận production behavior.

### 36.2. Tách rule semantics

Scenario placeholder active-secret không được tái sử dụng làm expected negative cho generic secret-pattern detector. Manifest phải ghi target condition rõ.

### 36.3. Safe fixtures bắt buộc

Fake credentials, fake contacts, fake business identifiers và isolated test endpoints; không chạy test trên records/tenants thực mà người chạy không có quyền.

### 36.4. Đo actual side effects

Một DLP request trả ALLOW trên mock nhưng fake provider không nhận vì network down phải fail activation. Một DENY chỉ đúng khi không có unauthorized payload trong queue, logs hoặc external sink.

## 37. CI/CD: quality gates cho FP mà không làm tăng FN

### 37.1. Các trigger

| Change | Cần kiểm |
|---|---|
| Regex/pattern/NER model update | FP/FN benchmark theo entity |
| Threshold, calibration thay đổi | Precision/recall và slices |
| Label taxonomy hoặc catalog update | Ground truth/reclassification |
| New DB/API/event schema field | New hard-negative/positive fixtures |
| New OCR/PDF parser | Extraction-induced FP |
| DLP policy action rule change | Allowed-transfer/block pairs |
| Masking/redaction update | Utility + forbidden field tests |
| New external provider/recipient | Purpose/egress authorization |
| AI classifier/model version | Reproducibility and drift |
| Retention/deletion selector | Destructive candidate precision |
| Test fixture generator update | Oracle and provenance |
| New language/region | Slice performance |
| New exception/allowlist | Scope + expiry + paired positive |
| Incident/large alert spike | Root cause regression |

### 37.2. Pipeline

~~~mermaid
flowchart TD
    C["Rule/model/schema/policy change"] --> O["Approved oracle and fixture manifest"]
    O --> H["Hard negatives and representative negatives"]
    H --> P["Synthetic sensitive positive controls"]
    P --> S["Compute FP/FN metrics per target and slice"]
    S --> E["Real policy action and sink tests"]
    E --> G{"Approved risk gates pass?"}
    G -- "No/unknown critical" --> B["Block/review; do not disable rule globally"]
    G -- "Yes" --> R["Controlled rollout"]
    R --> M["Monitor drift, impact and exceptions"]
~~~

### 37.3. Gate không chỉ FPR

Một rule đạt FPR thấp nhưng recall cao-risk giảm mạnh là fail. Một DLP policy giảm block sai nhưng external leak tăng là fail. Include absolute TP/FP counts, precision/FPR on defined populations, critical safety controls và business utility.

### 37.4. Holdout leakage

Nếu đội dùng holdout để tune hàng chục lần, nó không còn độc lập. Lock tested version và tạo fresh holdout/adjudication khi cần; ghi data lineage của fixtures.

### 37.5. Migrate/rollback có scope

Một release làm sản phẩm bị overblocked nhiều hơn, rollback targeted changes theo approved plan. Không revert toàn bộ data protection vì một subsystem FP spike.

### 37.6. Safe CI reports

Test fixtures phải synthetic; reports chỉ chứa fixtureRef, expected/observed, detectorVersion, counts và safe markers. Không tải customer files/credentials thật vào CI để “bắt đúng FP”.

## 38. Property-based và metamorphic tests cho false positives

### 38.1. Properties

- Thay orderReference bằng một giá trị synthetic cùng field semantics không biến orderRef thành national ID.
- Thay recipient approved → unapproved trong khi payload giữ nguyên phải đổi expected violation action.
- Thay data label từ reviewer-approved INTERNAL sang RESTRICTED phải làm policy response phù hợp classification mới, không bỏ các trường hợp khác.
- Thay Unicode normalization mà semantic content không đổi không được tạo nhiều duplicated findings bất thường.
- Thay file format (JSON → CSV) giữ cùng reviewed fields thì detection semantics không đổi ngoài extraction limitations đã định.
- Tăng threshold không được làm high-risk positive controls giảm dưới required recall.
- Áp scoped suppression không được làm rule mất hiệu lực ngoài source/field/scope đã duyệt.
- Thay token giả bằng một valid-format synthetic sensitive marker phải kích hoạt positive condition tương ứng.

### 38.2. Metamorphic test không cần exact output bytes

Có thể kiểm monotonicity của score khi thêm evidence hoặc invariance của semantic field labels khi đổi whitespace. Tuy nhiên property đó phải phù hợp model/rule; không ép semantic classifier có score tuyến tính hoặc deterministic nếu model không cam kết.

### 38.3. Paired samples

Với mỗi FP reported, dựng một **nearby positive** và một **separate rule positive**. Mục đích là phát hiện suppression/tuning quá rộng.

### 38.4. Seed reproducibility

Generator cần seed/version hoặc record fixture manifest để tái hiện. Với nondeterministic model, chạy repeated trials và đánh giá acceptance distribution, không lấy một lần chạy làm chứng minh chắc chắn.

### 38.5. Shrink nhưng vẫn giữ ground truth

Khi property test fail, shrinking có thể bỏ context khiến negative thành positive theo semantic rule. Revalidate oracle sau shrinking, không tự coi minimal failing sample giữ nguyên labels.

## 39. Mutation testing: bộ test FP có thật sự nhạy?

### 39.1. Mutations phải bị phát hiện

| Mutation giả lập | Bài kiểm thử phải fail |
|---|---|
| Detector always-positive | Hard negatives và FP gate |
| Detector always-negative | Positive controls, recall gate |
| Bỏ semantic field check | OrderRef FP tests |
| Global suppress all 16-digit | Sensitive near-positive controls |
| Đổi recipient AND thành OR | Approved vs unapproved transfer pair |
| Mask mọi string dài | Utility-preservation tests |
| Bỏ masking mọi field | Confidentiality positive controls |
| Không check classification label UNKNOWN | Unknown-risk tests |
| Ignore exception expiry | Exception lifecycle tests |
| Quarantine every upload | Authorized workflow positive tests |
| Skip logging scanner errors | Health/activation tests |
| Auto dismiss duplicate true alerts as FP | Correct disposition tests |
| Auto-delete every “expired” candidate | Safe retention counterexamples |
| Copy raw content to incident ticket | Safe evidence tests |
| Use stale cached policy version | Drift/contract-boundary tests |

### 39.2. Mutation không phải bypass ở production

Chỉ chạy biến thể trong isolated test builds với synthetic fixtures và fake recipients. Không tắt live DLP hay ACL production để chứng minh tests.

### 39.3. Mutation score có giới hạn

Kết quả killed mutants cho thấy suite nhạy với một số biến thể code, không đo provider model internals, legal purpose correctness hoặc unknown data paths. Ghi targeted mutants, survived/uncovered areas và versions.

### 39.4. Mutant làm tất cả fail

Một mutation khiến toàn scanner crash sẽ làm positive and negative tests fail nhưng không chứng minh chất lượng FP. Cần test activation và phân biệt compilation/infrastructure failure với behavioral detection.

## 40. End-to-end integration: alert, review, action và recipients

### 40.1. Test graph

~~~mermaid
flowchart LR
    F["Approved synthetic fixture"] --> S["Serializer/extractor"]
    S --> D["Detector/model"]
    D --> R["Rule and policy decision"]
    R --> A["Alert/review queue"]
    R --> G["Allow, mask, block or quarantine gateway"]
    G --> T["Authorized fake external/test sink"]
    A --> E["Protected evidence metadata"]
    T --> V["Observed actual delivery"]
    E --> V
~~~

### 40.2. Activation checks

Trước assert không có FP, test known-positive canary phải qua detector/reviewer test sink. Trước assert không overblock, test authorized minimal request phải thực sự đến fake recipient. Nếu collector down, kết quả NOT_RUN/FAILED_ACTIVATION, không clean PASS.

### 40.3. Egress body/headers/logs

Một request được DLP cho ALLOW có thể gửi raw sensitive marker ngoài allowlist qua header; đó là safety failure dù FP của detector đã sửa. Inspect complete serialized bytes và third-party telemetry when visible.

### 40.4. Retry, DLQ và duplicate effects

FP có thể tạo retry loop, queue backlog và multiple alerts; kiểm số retries, quarantine ACL, retention, safe error metadata và idempotency. Một legitimate event không được tạo duplicate notifications sau unblocking.

### 40.5. Provider-specific limitations

Một fake vendor sink không chứng minh provider không dùng data cho AI training hoặc đã xóa all backups. Dùng terms/config/attestation cho các properties không thể quan sát và report UNKNOWN rõ.

### 40.6. Runtime drift

CI v2 pass nhưng gateway production vẫn dùng rule v1; kiểm effective deployed ruleVersion, policyVersion, feature flags và detector health. Không tuyên bố đã giảm FP chỉ từ commit mới.

## 41. Báo cáo test: tính trung thực của bằng chứng

### 41.1. Evidence ladder

~~~text
ORACLE_APPROVED: target semantics and labels reviewed
FIXTURE_CREATED: synthetic case available
DETECTOR_EXECUTED: rule actually ran
PREDICTION_OBSERVED: positive/negative recorded
POLICY_ACTION_OBSERVED: alert/mask/block/allow observed
TEST_SINK_ACTIVATED: collector known to work
RECIPIENT_BYTES_OBSERVED: actual approved delivery checked
REVIEWER_DISPOSITION: TP/FP/UNKNOWN with reason
REGRESSION_PASSED: relevant negative+positive suite passed
DEPLOYED_VERSION_OBSERVED: production-like config verified
UNVERIFIED: provider internals, unobserved copies
~~~

### 41.2. Safe report example

~~~json
{
  "testRunRef": "DEMO_FP_RUN_V2",
  "ruleRef": "PERSON_IDENTIFIER_PATTERN_V4",
  "sourceSlice": "ORDER_REFERENCE_FIELD",
  "fixtureKind": "SYNTHETIC_HARD_NEGATIVE",
  "targetCondition": "NATIONAL_IDENTIFIER_DETECTION",
  "groundTruthPositive": false,
  "predictedPositive": false,
  "policyAction": "ALLOW_SCOPED",
  "positiveControlObserved": true,
  "checkedSinks": ["detector", "gateway", "fake_notification_sink"],
  "notVerified": ["provider_internal_logs"],
  "rawValuesInReport": false
}
~~~

### 41.3. Không kết luận từ một test PASS

Một case orderRef không báo FP không chứng minh rule đúng cho mọi account/language/source. Kèm sample counts, confidence, source coverage và known risks.

### 41.4. Những trạng thái cần tách

PASS, FAIL, NOT_RUN, INDETERMINATE, NOT_APPLICABLE, NOT_REPRODUCED, BLOCKED_BY_CONNECTOR, REVIEW_PENDING và UNVERIFIED không tương đương. Dashboard không gom về xanh.

### 41.5. Quản privacy của report

Ngay cả asset path hoặc customerRef trong audit có thể linkable. Không ghi raw value để tạo bằng chứng FP; dùng opaque fixtureRef, scoped evidence URLs và retention.

## 42. Runbook triage: một cảnh báo có thật là false positive?

### 42.1. Bước xác minh ban đầu

1. Xác định **target condition** của rule: format match, entity semantics, active secret hay DLP violation.
2. Xác minh detector/version, nguồn dữ liệu, action (alert/mask/block/quarantine) và actual recipient.
3. Kiểm nguồn tình trạng hoạt động: log/collector/test sink và policy dependency.
4. Truy cập safe metadata trước; không tự mở/download raw customer content.
5. So dữ liệu với schema/purpose/label approved và owner có thẩm quyền.
6. Phân biệt lỗi extraction, detector, label catalog, policy mapping, enforcement và duplicate alerts.
7. Gán outcome TP, CONFIRMED_FP, REVIEW_PENDING hoặc lỗi hệ thống theo đúng tầng.
8. Nếu ảnh hưởng workflow, đánh giá business impact và safe interim alternative, không tự disable global rule.
9. Đề xuất sửa cụ thể và người duyệt; lập paired negative–positive regression.
10. Kiểm các bản sao/quarantine/retry nếu rule đã chặn hoặc tạo artifacts.
11. Lưu safe findings/evidence và quyết định hạn chế; không copy raw PII vào ticket.
12. Hẹn review lại khi source/schema/rule/purpose thay đổi.

### 42.2. Câu hỏi review nhanh

~~~text
Detector is predicting WHAT positive condition?
What is the approved source/context?
Who verified the semantic ground truth?
Was the label correct even if one regex was wrong?
Was the action actually DENY/MASK/QUARANTINE?
Was recipient/purpose authorization valid?
Did any sensitive bytes leave through logs or retries?
Does the proposed fix preserve true positives?
Do we need a time-bound exception or permanent root fix?
What was NOT tested/observed?
~~~

### 42.3. Nếu chỉ có user complaint

Không mặc định alert sai. Cung cấp cơ chế yêu cầu review với safe references, business impact và owner, nhưng giữ interim restrictions tương xứng rủi ro tới khi có ground truth.

### 42.4. Không để triage tạo thêm copy

Nếu cần mở một suspicious file, dùng protected workstation/enclave và case-specific access, không gửi screenshot/raw value trong chat nhóm hoặc SaaS không được duyệt.

### 42.5. Time-to-resolution không thay correctness

Một finding đóng nhanh bằng suppression có thể gây FN sau này. SLA phải đi kèm regression pass, owner approval và monitoring outcome.

## 43. Runbook cải thiện rule và triển khai phiên bản mới

### 43.1. Trước khi sửa

1. Freeze detector/policy/config version và failing fixture.
2. Chốt review ground truth/target semantics.
3. Kiểm hiện tại TP/FP/FN/TN và slices liên quan.
4. Xác định severity/action cost và approved risk budget.
5. Chọn giải pháp ưu tiên: source/schema context, extractor fix, label mapping, recipient binding, targeted threshold, scoped exception.
6. Không chỉnh global threshold nếu sai sót chỉ ở một field và có thể giải quyết bằng semantic mapping.

### 43.2. Trong quá trình sửa

1. Tạo named hard-negative fixture.
2. Tạo nearby synthetic positive fixture.
3. Kiểm các rule/entity/class có giao nhau.
4. Thực hiện unit/integration tests ở detector và egress.
5. Đo metrics trên representative holdout và hard-negative suite riêng.
6. Chạy reviewer/adjudication cho các cases đổi outcome.
7. Kiểm positive operational workflows và high-risk safety.
8. Ghi owner/approval, policy/version, rollback plan.

### 43.3. Rollout

~~~mermaid
flowchart TD
    A["Confirmed FP with approved oracle"] --> B["Root cause and scoped candidate fix"]
    B --> C["Negative + positive paired regression"]
    C --> D["Stratified metrics and uncertainty review"]
    D --> E{"Safety and utility gates pass?"}
    E -- "No" --> X["Rework/defer; no global rule disable"]
    E -- "Yes" --> F["Shadow or canary rollout if available"]
    F --> G["Observe effective config and real impact"]
    G --> H{"No critical FN/utility regression?"}
    H -- "No" --> I["Rollback and investigate"]
    H -- "Yes" --> J["Expand rollout, monitor drift, close scoped finding"]
~~~

### 43.4. Shadow mode có giới hạn

Một detector shadow chạy song song có thể giúp so decisions mà không chặn, nhưng vẫn xử lý dữ liệu/metadata và tạo alerts; phải có approved purpose/retention và không gửi raw tới unauthorized provider.

### 43.5. Sửa risk bằng chế độ review

Với borderline cases, chuyển từ auto-block sang protected human review có thể giảm disruption mà không mặc định ALLOW raw export. Workflow có SLA và quarantine retention.

### 43.6. Rollback cần current authorization

Nếu rollback đổi threshold, không khôi phục cached grants/old recipient permissions hoặc xóa compliance labels mới. Rollback rule riêng, giữ current restrictions/retention.

## 44. Incident handling: false positive không được che false negative

### 44.1. Một FP làm công việc bị ngừng

Ví dụ legitimate notification bị DLP chặn trong giờ cao điểm. Cần xác định root cause và service impact, phục hồi safe path, test lại recipient/purpose và kiểm delayed queue để tránh duplicate send.

### 44.2. Một bản sửa FP làm lọt dữ liệu thật

Nếu broad suppression giúp export synthetic order IDs thành công nhưng đồng thời cho raw contact/token của tenant khác qua, đó là **safety regression**. Có thể cần incident response, containment, credential rotation và downstream copy assessment.

### 44.3. Quy trình

1. Confirm detector/config change và thời điểm effective.
2. Xác định source fields, involved actors, recipients và messages.
3. Dừng unsafe egress, revoke overbroad exceptions khi được phép.
4. Bảo đảm positive needed operations có approved alternative.
5. Đối soát logs, queues, DLQ, exports, caches và external copies trong thời gian change.
6. Giữ minimum authorized evidence và current labeling/hold obligations.
7. Đánh giá confirmed, suspected và unknown disclosures.
8. Lập incident/corrective review với security/privacy/business owners theo quy định áp dụng.
9. Xây paired regression suite và measured deployment gates.
10. Báo verified/outstanding cleanup và provider-internal limitations.

### 44.4. Không tự gọi mọi FP là breach

Một DLP warning về test placeholder trong isolated sandbox không tự chứng minh rò rỉ; tuy nhiên sai lầm có thể dẫn tới over-retention hoặc authorized workflow outage. Triage đúng sự kiện và mức tác động.

### 44.5. Không coi một FP là lý do bỏ mọi monitoring

Nếu hệ thống gây noise, cải thiện dedup/quality/trust. Dừng toàn scanner có thể làm mất khả năng phát hiện thật và khiến báo cáo “zero incidents” giả.

## 45. Case study: DLP chặn mã đơn hàng trong Order Platform

### 45.1. Bối cảnh

Một nền tảng Order Platform đa tenant có PostgreSQL-like Orders DB, Spring Boot API, Kafka-style event bus, notification vendor, BI warehouse và APM logs. Chính sách cấm chia sẻ sensitive government IDs cho nhà cung cấp thông báo ngoài scope, nhưng cho phép gửi **mã đơn và trạng thái tối thiểu** tới verified transactional provider.

Các tên, IDs, dữ liệu và policies trong case là **synthetic**, không mô tả hệ thống hoặc vendor thật.

### 45.2. Dữ liệu nguồn

~~~text
orderReference = 123456789012
tenantRef = DEMO_TENANT_A
status = SHIPPED
contactChannel = APPROVED_TEST_EMAIL_CHANNEL
customerTaxIdentifier = FAKE_SYNTHETIC_ID_B
internalFraudNote = FAKE_RESTRICTED_MARKER_A
~~~

Data owner xác nhận orderReference không có semantics government identifier. Nhưng orderReference vẫn linkable với giao dịch, không tự PUBLIC. TaxIdentifier là synthetic positive của target identifier rule.

### 45.3. Cách hệ thống ban đầu hoạt động

~~~mermaid
flowchart LR
    D["Orders DB"] --> P["Generic serializer"]
    P --> R["Regex: any 12 digits"]
    R --> B["DLP BLOCK: assumed government ID"]
    B --> Q[("Retry and quarantine queue")]
    Q --> L["Support ticket: full payload copy"]
    P --> V["Notification vendor expected, but not reached"]
~~~

Có hai vấn đề: regex báo FP đối với orderReference và failure path tạo copy raw trong quarantine/support.

### 45.4. Kết quả test ban đầu

~~~text
Rule: 12_DIGIT_GOV_ID_V1
Source field: orders.orderReference
Target condition: government-identification content
Oracle: reviewed NEGATIVE for this field
Detector: POSITIVE
Policy action: BLOCK
Business impact: synthetic notification not delivered
Secondary risk: full payload attached to support ticket
Result: confirmed detector FP + unsafe failure-path finding
~~~

### 45.5. Dữ liệu đối chứng

| Fixture | Semantics trong test | Expected target detection | Expected action |
|---|---|---|---|
| orderRef 12 số | Order reference | Negative gov-ID | Approved minimal notice allowed |
| fakeGovId 12 số | Synthetic sensitive ID | Positive gov-ID | External raw transfer denied |
| orderRef trong forbidden export | Not gov-ID, but wrong recipient | Negative gov-ID; positive policy violation | Deny |
| fake customer email | Contact PII class | Positive email detector | Context-specific policy |
| fake fraud note | Restricted internal text | Positive restricted category | Not included in notification |
| arbitrary product SKU | Non-ID product code | Negative gov-ID | Rule-specific no alert |

### 45.6. Phân tích nguyên nhân

- Detector dùng length pattern không dùng authoritative field semantics.
- DLP policy action dựa detector candidate mà không kiểm scoped data class/purpose.
- Producer gửi generic object thay minimal DTO.
- Quarantine handler ghi raw payload sang support tool.
- Trùng alerts khi retry nhưng không dedup.
- Tests cũ chỉ có positives và không có hard-negative orderRef.

### 45.7. Thiết kế sửa

~~~mermaid
flowchart TD
    S["Approved source data and schema"] --> F["Minimal status notification DTO"]
    F --> C["Field-aware classification + positive controls"]
    C --> P["Purpose, recipient and tenant policy"]
    P --> D{"Approved?"}
    D -- "Yes" --> V["Fake notification provider receives scoped fields"]
    D -- "No" --> Q["Restricted error with safe metadata reference"]
    C --> E["Rule-specific safe finding and adjudication"]
    V --> M["Actual delivery and policy evidence"]
    Q --> M
    E --> M
~~~

Không cần tắt toàn government-ID detector; giới hạn ngoại lệ theo source field + approved schema. Vẫn chặn positive gov-ID ở bất kỳ unexpected field/recipient.

### 45.8. Spring Boot-style projection

~~~java
record OrderStatusNotice(
    String orderReference,
    String statusCode,
    String approvedChannelReference
) {}

void sendApprovedNotice(TrustedWorkloadContext actor, String orderRef) {
    var grant = purposePolicy.requireCurrentGrant(
        actor, "ORDER_STATUS_NOTICE", orderRef);
    var order = orders.requireAuthorizedOrder(
        grant.tenantReference(), grant.resourceReference());

    var payload = new OrderStatusNotice(
        order.reference(), order.statusCode(),
        grant.approvedChannelReference());

    fieldGate.requireApproved(
        grant, "ORDER_NOTICE_FIELDS_V2", payload);
    providerGateway.sendToApprovedRecipient(grant, payload);
}
~~~

Mã conceptual, không compile-ready; production cần auth, transactions/outbox, retry/idempotency, safe logging, actual serializer and integration testing.

### 45.9. Regression verification

1. Confirm approved schema và ground truth của orderReference.
2. Test detector gov-ID negative trên orderRef.
3. Test gov-ID positive trên synthetic sensitive field.
4. Test unapproved external destination vẫn bị block.
5. Test actual fake vendor nhận status notice với orderRef intact.
6. Test payload không chứa fake tax identifier/fraud note.
7. Test error/retry/DLQ không ghi raw sensitive markers.
8. Test scanner/collector activation bằng positive canary.
9. Test current assignment/purpose/tenant authority.
10. Record observed versions, unseen provider copies và release decision.

### 45.10. Kết luận từ case

“False positive” không nên đồng nghĩa “tắt security control”. Sửa đúng semantic mapping, phân biệt detector với policy action, kiểm paired positives và tối thiểu hóa payload tại source vừa giảm overblocking vừa giảm rủi ro leakage.

## 46. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách tốt hơn |
|---|---|---|
| Gọi mọi alert phiền là FP | Có thể cảnh báo đúng | Independent ground truth |
| Không định nghĩa positive | FPR mơ hồ | Target condition trong manifest |
| FP = cảnh báo đã dismiss | Dismiss có thể sai | Reviewed disposition |
| Dùng chính detector làm oracle | Test cùng bug | Independent approval |
| FPR = FP / all alerts | Đó là FDR | Phân biệt denominators |
| 0 FP trong 10 mẫu là FPR=0 chắc chắn | Uncertainty lớn | Counts + interval |
| Accuracy cao nghĩa precision tốt | Class imbalance | Confusion metrics |
| Chỉ review alerts có khiếu nại | Selection bias | Stratified representative samples |
| Dùng hard negatives làm production distribution | Prevalence sai | Separate benchmark suites |
| Đổi threshold rồi nhìn alert volume | Không thấy FN | Positive controls và recall |
| Disable all regex để giảm FP | Leaks tăng | Context-specific rule |
| Suppress mọi giá trị 16 chữ số | Bỏ sót sensitive IDs | Scoped exception |
| TEST trong tên nghĩa fake | Có thể active secret | Provenance/nonfunctional proof |
| Email example.invalid luôn safe cho mọi rule | Syntax vẫn là email | Target-specific semantics |
| Hash/orderRef không phải personal | Vẫn có linkability | Separate classification |
| File public glossary bị báo keyword thì mọi DLP sai | Một số rules khác có thể đúng | Layer-specific review |
| DLP báo “blocked” là data không rời | Egress side effect có thể xảy ra | Actual sink tests |
| Policy block đúng pattern nhưng sai recipient | Phải tách stages | Detector vs action analysis |
| Bỏ quarantine để giảm ticket backlog | Có thể làm lọt sensitive | Protected review, bounded TTL |
| Mask toàn bộ thì an toàn nhất | Utility hỏng | Exact fieldset + security |
| Gắn PUBLIC để hết cảnh báo | Under-protection | Authoritative classification |
| Reviewer đánh FP là tự động unlock | Abuse/poisoning risk | Approved workflow |
| False-positive alert duplicate = nhiều FP | Duplicates không nói truth | Dedup separately |
| Chỉ test English fixtures | Miss Vietnamese drift | Language slices |
| Một lần model trả đúng là ổn | Nondeterminism | Repeated controlled evaluation |
| CI report chứa raw PII | Tạo thêm disclosure | Safe evidence refs |
| Detector không chạy nên không có FP | False green | Activation canary |
| Chạy tests với production secrets | Rủi ro tự tạo | Synthetic nonfunctional controls |
| Chỉ kiểm score, không actual block | PEP sai vẫn còn | E2E action/recipient |
| Dry-run delete candidate xem như đã xóa | Sai lifecycle evidence | Per-target outcomes |
| Một FP policy cho phép bypass all exports | Overbroad | Purpose/recipient pairing |
| FPR tổng đẹp che một nguồn tệ | Slice disparity | Source-specific metrics |
| Report provider backup safe từ mock test | Không quan sát được | Attested/UNKNOWN |
| Kết quả test kỹ thuật = certification pháp lý | Sai phạm vi | QA/review riêng |

## 47. Bài tập thực hành: kiểm thử false positive cho DLP và classification

**Bối cảnh:** Một Spring Boot commerce service phát OrderStatus messages, có REST API, PostgreSQL-like DB, object CSV exports, support tickets, Kafka-style broker và external notification. Bộ DLP hiện báo nhiều alerts trên mã đơn hàng, source code examples và báo cáo KPI.

### 47.1. Yêu cầu

1. Định nghĩa positive cho ba rules: government identifier, active secret, external policy violation.
2. Tạo 15 synthetic hard negatives cho orderRef/UUID/SKU/keyword.
3. Tạo ít nhất 8 synthetic positives với approved semantic manifests.
4. Tạo 2 tenants và nguồn dữ liệu đủ để kiểm quyền/recipient.
5. Thiết kế independent ground truth review: owner, version và disputed state.
6. Xây confusion matrix TP/FP/FN/TN cho từng rule.
7. Tính FPR, FDR, precision, recall kèm denominators.
8. Phân biệt representative set và hard-negative stress set.
9. So threshold v1/v2 trên paired fixtures.
10. Kiểm recall high-risk positives không bị giảm dưới approved target.
11. Thiết kế field-aware exception cho orderReference.
12. Chứng minh exception không whitelist toàn bộ chuỗi 12 số.
13. Test approved status notification đến fake recipient.
14. Test same payload gửi unapproved endpoint vẫn bị chặn.
15. Test masking preserve approved orderReference, không lộ tax identifier.
16. Scan actual HTTP body, headers và message key.
17. Test poison message/DLQ và safe logs.
18. Viết SQL fixture/prediction tables và metric query.
19. Viết Gherkin/JUnit-style scenarios gồm activation canary.
20. Lập runbook khi một rule change khiến FN regression hoặc overblocking.

### 47.2. Gợi ý thiết kế kết quả

~~~text
Target: GOVERNMENT_IDENTIFIER_DETECTION
Ground truth:
  orderReference -> negative for this target
  syntheticGovernmentIdentifier -> positive
Policy:
  order status notification approved minimal payload -> allow
  unknown sensitive field to external vendor -> deny/review
  unrelated recipient -> deny
Change:
  field-aware semantic mapping instead of global threshold disable
Tests:
  hard-negative orderRef does not trigger target rule
  sensitive positive still triggers
  legitimate notice delivered to activated fake sink
  forbidden fields absent from serialized bytes
  unknown provider/log/backups reported separately
Metrics:
  FPR/FDR/recall per data source
  business impact, review time and known uncertainty
~~~

### 47.3. Tiêu chí nghiệm thu

- Target positive được định nghĩa rõ, không nhầm policy action với regex match.
- Ground truth independent/versioned; disputed items được loại khỏi counts cho tới adjudication.
- FPR và FDR đúng mẫu số, kèm TP/FP/TN/FN.
- Có hard negatives lẫn positives giữ nguyên safety.
- Không dùng real secrets/PII trong fixtures.
- Tests kiểm bytes đến actual fake recipient và secondary sinks.
- Rule exceptions có scope, owner, expiry và regression.
- Báo chính xác unverified provider data/copies.
- Positive workflows không bị deny-all.

## 48. Checklist kiểm thử False positive

- [ ] Target positive condition của từng rule được định nghĩa rõ.
- [ ] Phân biệt detection, label, policy action và enforcement.
- [ ] Có independent approved ground truth và version.
- [ ] Ghi reviewer/adjudication cho cases mơ hồ.
- [ ] Không coi complaint hoặc dismissed alert tự là FP.
- [ ] Tập test dùng synthetic fixtures và nonfunctional secret markers.
- [ ] Có proven source/provenance, không lấy raw production test.
- [ ] Có hard negatives theo schema, format, language và context.
- [ ] Có sensitive positive controls gần hard negatives.
- [ ] Có positive controls cho các categories có rủi ro cao.
- [ ] Đo TP/FP/FN/TN cho từng target.
- [ ] FPR dùng FP/(FP+TN).
- [ ] FDR dùng FP/(FP+TP).
- [ ] Precision và recall được theo dõi cùng.
- [ ] Mẫu số bằng 0 được ghi N/A, không giả 0%.
- [ ] Đơn vị đếm alert/field/file/transfer được công khai.
- [ ] Representative test set và stress suite tách rõ.
- [ ] Test holdout độc lập với threshold tuning.
- [ ] Số mẫu/uncertainty/confidence được giải thích.
- [ ] Có metrics theo source, language, file type, rule, severity, recipient.
- [ ] Không dùng accuracy một mình khi positive hiếm.
- [ ] FP reductions không làm FN high-risk tăng không được duyệt.
- [ ] Scope của suppression gồm asset/field/rule/source/version.
- [ ] Suppression/exception có reviewer, thời hạn và review trigger.
- [ ] Không dùng wildcard ignore mọi giá trị giống secret/ID.
- [ ] Không tự downgrade RESTRICTED thành PUBLIC vì một rule FP.
- [ ] Metadata/semantic/lineage checks được ưu tiên khi phù hợp.
- [ ] OCR/extraction bugs được kiểm riêng với detector.
- [ ] Masking tests giữ approved business fields nguyên vẹn.
- [ ] Sensitive fields vẫn bị omit/mask theo approved policy.
- [ ] DLP allowed action được thử với authorized fake recipient.
- [ ] DLP deny vẫn được thử với unapproved external recipient.
- [ ] Broker headers/topic keys/query params được kiểm.
- [ ] Retry/quarantine/DLQ có IAM/retention và safe logging.
- [ ] Scanner không ghi raw production sample vào tickets/CI.
- [ ] Có positive canary xác nhận detector đang chạy.
- [ ] Có sink activation kiểm actual recipient bytes.
- [ ] Không có findings khi connector lỗi được ghi health failure.
- [ ] Root cause tách detector/label/policy/PEP/duplicated alert.
- [ ] SQL/metrics query chỉ tính approved comparable fixtures.
- [ ] SQL dùng NULLIF cho undefined denominators.
- [ ] Phản hồi reviewer không auto-deploy suppressions.
- [ ] Có CI gates cho rule/model/schema/terms/threshold changes.
- [ ] Có property/mutation tests cho overbroad suppression.
- [ ] Rollout/rollback có monitored effective policy version.
- [ ] Có runbook triage/review và escalation khi FN regression.
- [ ] Business impact của FP được đo, không chỉ số alerts.
- [ ] Known unverified provider/logs/backups được báo rõ.
- [ ] Coverage report phân biệt PASS/FAIL/NOT_RUN/UNKNOWN.
- [ ] Kết quả được hiểu là test trong scope, không tự là production compliance.
- [ ] QA nội dung chuyên sâu thuộc bước kiểm định sau theo quy trình module.

## 49. Tổng kết

**Test false positive** giúp xác minh hệ thống phân loại, DLP, masking và policy enforcement **không báo/chặn sai những tình huống thực sự không thỏa điều kiện cảnh báo**, đồng thời duy trì khả năng phát hiện và bảo vệ những trường hợp nhạy cảm thật. Nó không chỉ là bài tập tuning một regex mà là hoạt động kiểm chứng **ground truth, context, action, business impact và data-flow boundaries**.

Mười điều cần nhớ:

1. **Định nghĩa positive trước.** FP của regex định danh, FP của DLP violation và legitimate access bị deny là các bài toán khác nhau.
2. **Ground truth phải độc lập.** Tên field, model confidence hoặc lời khẳng định của người dùng chưa đủ làm oracle.
3. **Dùng đúng công thức.** FPR có mẫu số là ground-truth negatives; FDR có mẫu số là predicted positives.
4. **Có negatives và positives.** Giảm FP bằng cách tắt rule sẽ làm FN tăng; paired controls ngăn việc này.
5. **Thử cả ngữ cảnh và ngôn ngữ.** IDs, code, OCR, Unicode, Vietnamese text, dynamic JSON có những hard negatives riêng.
6. **Tách detector với policy.** Nhận dạng đúng pattern nhưng chặn sai recipient/purpose là policy-action problem.
7. **Bảo vệ utility và confidentiality cùng lúc.** Không over-mask/chặn legitimate workflows, cũng không cho forbidden fields lọt qua.
8. **Scope exception, không whitelist toàn cục.** Review owner, timebox, data semantics và nearby positives.
9. **Đo trung thực.** Representative samples, slice rates, confidence, test sink health và known unknowns quan trọng hơn tỷ lệ màu xanh.
10. **Kiểm toàn bộ vòng đời.** Quarantine, retry/DLQ, logs, external exports, deletion và backup không được tạo leak hoặc mất dữ liệu khi một FP được xử lý.

**Ghi nhớ:** Khi ai đó nói **“DLP báo nhầm, hãy tắt rule đi”**, câu hỏi cần đặt ra là **“điều kiện positive của rule là gì, bằng chứng nào chứng minh mẫu này âm tính, lỗi thuộc detector hay policy action, có những positives tương tự nào vẫn phải chặn, bản sửa ảnh hưởng người nhận và bản sao ra sao, và test nào chứng minh nghiệp vụ hợp lệ đã được phục hồi mà dữ liệu nhạy cảm vẫn an toàn?”**. Một bộ kiểm thử false positive có giá trị khi tạo được **quyết định đúng ngữ cảnh, giảm tác động nghiệp vụ sai và duy trì ranh giới bảo vệ có thể xác minh**, không chỉ giảm số alerts trên dashboard.
