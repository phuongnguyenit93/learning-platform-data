# Test classification rule

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **test classification rule** là kiểm chứng quy tắc gắn nhãn dữ liệu dựa trên **đặc tính, nguồn, ngữ cảnh, chủ thể, mục đích và chính sách**, không chỉ kiểm chuỗi regex.
- Xây dựng **classification taxonomy** có thứ bậc, semantics, quy tắc kế thừa, mức độ không chắc chắn và cơ chế xử lý conflict/override.
- Chuyển policy thành **testable invariants**: expected labels, deny-by-default, handling của unknown/sensitive data, phép nâng/hạ nhãn và các metadata bắt buộc.
- Thiết kế **synthetic golden fixtures**, positive/negative/edge cases, property-based/metamorphic tests, regression và adversarial tests với dữ liệu giả.
- Kiểm detection cho **structured fields, nested JSON, CSV/Parquet, documents, free text, logs, URL/headers, object metadata, OCR, messages, embeddings và dữ liệu dẫn xuất**.
- Phân biệt **ground-truth, predicted label, confidence, reason code và quyết định người duyệt**, tránh gọi một regex hit là bằng chứng dữ liệu đã được phân loại đúng.
- Đo **false positives, false negatives, precision, recall, confusion matrix** và hiểu vì sao một điểm số tổng hợp cao vẫn có thể bỏ sót tài liệu rất nhạy cảm.
- Kiểm thứ tự áp luật, precedence, deny/allow policy, human override, TTL của nhãn và version drift; ngăn **label downgrading** bằng dữ liệu do client gửi.
- Liên hệ nhãn với **minimization, purpose limitation, masking, retention, access control, deletion, logging, non-production copy restrictions và third-party egress**.
- Thiết lập **CI quality gate, shadow evaluation, canary, rollout/rollback, audit evidence và reclassification/backfill** theo phạm vi có thể kiểm.
- Áp dụng **YAML policy, JSON Schema, Python unit/property checks, Java/Spring Boot boundary, SQL queries và test matrix** để biến yêu cầu thành kiểm thử cụ thể.
- Lập báo cáo trung thực theo **PASS/FAIL/PENDING/UNKNOWN**, coverage, phiên bản luật, nơi đã quan sát và residual risk.

Bài thuộc chương **Testing** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng dẫn phân loại và tối thiểu hóa dữ liệu từ inventory/gắn nhãn nhạy cảm đến mục đích sử dụng và chia sẻ; ứng dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn bộ vòng đời. Trong mạch này, **Test classification rule** là bước xác minh **hệ thống có nhận biết, gắn và sử dụng nhãn dữ liệu đúng như chính sách đã được duyệt hay không**. Bài không chỉ nói tới việc một detector chạy được, mà còn đánh giá **nhãn đã lan truyền và được thực thi ra sao khi dữ liệu đổi dạng hoặc rời nguồn**.

> **Nguyên tắc:** Một rule phát hiện được vài chuỗi nhạy cảm chưa đủ chứng minh data classification an toàn. Cần kiểm **đúng dữ liệu, đúng ngữ cảnh, đúng nhãn, đúng version, đúng điều kiện chuyển đổi và đúng hành động bảo vệ downstream**.

## 1. Test classification rule là gì?

**Classification rule** là quy tắc xác định nhãn hoặc quyết định phân loại từ dữ liệu cùng metadata/context. Ví dụ:

- Field được inventory là số giấy tờ xác minh → `RESTRICTED`.
- Credential/token có thể sử dụng để truy cập hệ thống → `RESTRICTED_SECRET` hoặc mức cao nhất theo taxonomy.
- Một error count tổng hợp không có khả năng liên kết chủ thể → có thể `INTERNAL` khi policy cho phép.
- OCR text trích từ ảnh giấy tờ → ít nhất nhãn đủ bảo vệ các thông tin nhạy cảm còn hiện diện.
- Một file không xác định nguồn/không parse được → `UNKNOWN_REVIEW`, không mặc định `PUBLIC`.
- Một output đã mask một field nhưng còn customerRef/rare metadata → không tự động anonymous.

**Rule testing** đặt đầu vào đã mô tả, expected result có căn cứ và kiểm actual decision. Phạm vi gồm:

1. **Correctness:** nhãn đúng theo policy và ground truth.
2. **Completeness:** những đường/kiểu dữ liệu cần bao phủ đã được phân loại.
3. **Safety:** unknown/conflicting/incomplete evidence không bị hạ nhãn tùy tiện.
4. **Context-awareness:** cùng pattern có thể khác ý nghĩa theo trường, nguồn và purpose.
5. **Consistency:** label/policy version ổn định xuyên pipeline, transformations và recipients.
6. **Enforcement:** các controls phụ thuộc nhãn thật sự sử dụng nhãn có thẩm quyền.
7. **Lifecycle:** reclassification, retention, deletion và restore không dùng stale labels.

### Ví dụ ngắn

```text
Input: {"documentNumber": "SYNTHETIC-ID-104"}
Metadata: source=verification_document, purpose=identity_check
Expected: RESTRICTED
Actual: RESTRICTED
Why: exact approved field policy + classification taxonomy
Next: restricted access, minimal logging, no casual dev copy
```

**Test detector** xác nhận nhãn; **test policy enforcement** xác nhận quyền và xử lý tiếp theo. Hai loại test cần được liên kết nhưng không đánh đồng.

## 2. Phân biệt classification, detection, masking và access

| Công đoạn | Câu hỏi | Kiểm thử đặc trưng |
| --- | --- | --- |
| **Data discovery** | Có những assets/fields nào? | Coverage, source inventory |
| **Detection** | Có dấu hiệu PII, secret, document? | Pattern/model confidence, false hits |
| **Classification** | Dữ liệu thuộc nhãn nào theo policy? | Expected vs actual label, conflict |
| **Metadata binding** | Label này gắn đúng asset/version/tenant? | Source revision, integrity, authorization |
| **Access policy** | Ai được READ/EXPORT/COPY/SHARE? | Authz/tenant/purpose negative tests |
| **Masking/redaction** | Khi hiển thị/log, field nào phải che? | No-raw sinks, transformation validation |
| **Minimization** | Field nào thật sự cần xử lý/chia sẻ? | Field-to-purpose allowlist |
| **Retention/deletion** | Giữ/xóa/restrict theo điều kiện nào? | Lifecycle and restored-copy tests |
| **Monitoring** | Rule drift và mislabel được phát hiện? | Metrics, canary, incident feedback |

Một dữ liệu có nhãn `RESTRICTED` nhưng vẫn được export ra public bucket thì **classification test có thể pass còn system protection test fail**. Ngược lại, không thể chứng minh classification đúng chỉ vì endpoint trả `403`.

## 3. Taxonomy: định nghĩa nhãn trước khi test

Một taxonomy tham khảo:

| Nhãn | Ý nghĩa ví dụ | Hướng mặc định |
| --- | --- | --- |
| `PUBLIC` | Đã được phép công khai cho đúng asset và purpose | Có thể công bố theo approval |
| `INTERNAL` | Phục vụ vận hành nội bộ, không tự cho phép xuất ngoài | Internal access theo nhiệm vụ |
| `CONFIDENTIAL` | Có thể gây tác động nếu sai đối tượng | Need-to-know, kiểm egress |
| `RESTRICTED` | Nhạy cảm cao/identity/critical data/credentials theo policy | Access/egress/retention nghiêm |
| `UNKNOWN_REVIEW` | Thiếu bằng chứng hoặc dữ liệu không parse được | Chặn chia sẻ nhạy cảm, review |

Taxonomy này **chỉ là mô hình minh họa**, không đại diện một tiêu chuẩn hoặc hệ luật chung. Tổ chức có thể có levels khác nhau, category tags trực giao (PII, SECRET, FINANCIAL, HEALTH) và purpose/legal flags.

### Phân biệt ordinal level và category

`RESTRICTED` là mức độ bảo vệ. `IDENTITY_DOCUMENT` là loại dữ liệu. Một nhãn không nên chứa toàn bộ mọi ngữ nghĩa như `RESTRICTED_PII_PROD_EU_7_DAYS` nếu cấu hình khó quản.

Ví dụ classification result có nhiều trục:

```json
{
  "assetRef": "DOC-TEST-104",
  "level": "RESTRICTED",
  "categoryRefs": ["IDENTITY_DOCUMENT", "DIRECT_IDENTIFIER"],
  "purposeRef": "CASE_VERIFICATION",
  "policyVersion": 3,
  "sourceRevision": 12,
  "decisionState": "CLASSIFIED"
}
```

**Level, data category, purpose và authorization là những chiều khác nhau**, không được suy hoàn toàn từ một string level.

## 4. Thứ bậc nhãn và nguyên tắc không hạ cấp tự động

Một thứ bậc tham khảo:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

Nếu asset tổng hợp từ các phần có labels khác nhau, policy có thể chọn **maximum level** khi không có transformation đã được chứng minh an toàn và review.

```text
Input A: INTERNAL
Input B: RESTRICTED
Output: derived join view
Expected: RESTRICTED (default conservative)
```

Tuy nhiên không phải **mọi derived aggregate** vĩnh viễn phải ở mức maximum. Có những transformations được phê duyệt sau đánh giá re-identification/purpose/recipient có thể tạo output ít nhạy cảm hơn. **Test phải phân biệt default inheritance với authorized declassification**, không áp max vô điều kiện như quy tắc pháp lý cho mọi dữ liệu.

### Bất biến cần test

- Thêm nguồn dữ liệu nhạy cảm vào composition không tự làm nhãn thấp xuống.
- Client-declared label thấp hơn server label không có thẩm quyền downgrade.
- Missing data/source/category không bị suy `PUBLIC`.
- Downgrade phải có **approved rule + reviewer + evidence + exact output scope/version**, không chỉ field `allowDowngrade=true`.
- Nếu policy/schema version mới xung đột phiên bản cũ, cần review và rollout rules rõ.
- Sửa một label không tự xóa historical logs/exports/backup đã chia sẻ theo nhãn cũ.

## 5. Nguồn sự thật cho expected classification

**Expected label** cần căn cứ từ:

1. Classification policy và taxonomy đã duyệt, có version.
2. Data inventory/schema và field semantics.
3. Processing purpose, business action, context.
4. Data owner/privacy/security review cho ambiguous examples.
5. Source lineage và source data categories.
6. Data subject/resource boundaries.
7. Known transformations/masking/anonymization evidence.
8. Contract/recipient restrictions và special handling.
9. Historical incident findings và negative cases được review.
10. Manual adjudication khi detector/human disagree.

**Không tự dùng output của chính model/rule làm ground truth.** Nếu test generator gắn `expected=actual` từ detector, kết quả 100% accuracy là vòng lặp tự chứng minh, không đánh giá độc lập.

### Golden dataset governance

Mỗi fixture nên có:

- `fixtureRef`, `caseRef`, `policyVersion`.
- `inputShapeRef` và synthetic payload.
- `source/category/tenant/purpose metadata`.
- `expectedLevel/category/decisionState`.
- `reason/evidenceRef` và reviewer.
- `expectedDownstreamControls` nếu là integration case.
- `positive/negative/boundary` tags.
- `lastReviewedAt`/update trigger.
- Guarantee **không chứa raw production PII hoặc real credentials**.

## 6. Synthetic fixtures: không dùng production copy để test

Một bộ kiểm thử không cần nhập full customer database.

```json
{
  "fixtureRef": "FIX-IDENTITY-104",
  "sourceAssetRef": "DOC-TEST-104",
  "sourceEnvironment": "SYNTHETIC",
  "purposeRef": "CASE_VERIFICATION",
  "tenantRef": "TENANT-TEST-A",
  "data": {
    "documentNumber": "SYNTHETIC-ID-104",
    "fakeContactEmail": "fake104@example.test",
    "documentType": "SYNTHETIC_ID_CARD"
  },
  "expected": {
    "level": "RESTRICTED",
    "categories": ["IDENTITY_DOCUMENT"],
    "decision": "CLASSIFIED"
  }
}
```

**Giả định:** `documentNumber` thuộc schema hồ sơ xác minh và đã được policy duyệt là restricted. Dãy ký tự giả không tự là số giấy tờ thật; ở test này **field semantics + source context** quyết định nhãn, không chỉ pattern.

### Fixture khác cần có

- Chỉ public marketing copy đã duyệt.
- System metrics không gắn subject.
- Email thử nghiệm ở `example.test`.
- Fake token không thể truy cập production.
- Trường sensitive nhưng giá trị rỗng/invalid.
- Header `Authorization` có fake secret.
- JSON nested field `profile.identity.documentNumber`.
- File PDF/ảnh synthetic có metadata/OCR test.
- CSV có column mang tên rõ nhưng dữ liệu fake.
- Free text chứa direct identifiers giả.
- URL/query có PII test.
- Kafka event + headers với scoped refs.
- Unknown/unparsable file.
- Derived aggregate có nhóm quá nhỏ.
- Data sau masking/tokenization vẫn linkable.
- Synthetic prompt/RAG passage trích nội dung restricted test.

## 7. Nhận diện sự thật dựa trên field semantics, không chỉ regex

Ví dụ:

```json
{"documentNumber": "ABC-TEST-104"}
```

Ở field `documentNumber` trong hồ sơ identity verification, nhãn có thể `RESTRICTED` ngay cả khi không giống một format số giấy tờ của quốc gia cụ thể.

Ngược lại:

```json
{"productSku": "123-456-789"}
```

Chuỗi này có thể giống pattern ID/phone nhưng là SKU giả ở catalog public. Nếu detector chỉ dùng regex và luôn gắn `IDENTITY_DOCUMENT`, false positive tăng.

### Cần test hai chiều

- **Positive:** giá trị và field context nhạy cảm → nhãn cao.
- **Negative:** format giống PII nhưng semantic public/internal khác → không gán bừa.
- **Ambiguous:** không đủ context → review hoặc conservative handling.
- **Adversarial:** attacker đổi field name, nested location, encoding để tránh detector.
- **Metadata conflict:** source schema nói restricted nhưng client khai public → không tin client.

**Precision và recall đều quan trọng**, nhưng mức ưu tiên phụ thuộc tác động và risk acceptance của từng data class.

## 8. Rule precedence và conflict resolution

Một hệ có thể có nhiều rule:

- Exact field/schema mapping.
- Asset/source classification.
- Regulated/secret data detector.
- Contextual NLP/regex.
- Tenant-specific policy restrictions.
- Transformation lineage.
- Manual reviewer decision.
- Default classification.
- Incident hold/security override.

### Một thứ tự minh họa

```text
Authoritative source sensitivity / mandatory restriction
    > Valid approved transformation/declassification for exact output
    > Rule-based contextual detection
    > Conservative default for unknown/ambiguous
```

Đây **không phải thuật toán duy nhất**. Trong hệ thật, legal hold/tenant-specific restriction và verified declassification có thể là các **constraints trực giao**, không được mô tả bằng một số thứ tự nhãn đơn giản.

### Test khi hai rule cùng match

| Source / rule | Detector / rule | Expected |
| --- | --- | --- |
| Identity schema says RESTRICTED | Regex says no PII | RESTRICTED |
| Public approved product catalog | Generic phone-like regex | Context-aware review/appropriate label |
| Unknown file upload | Client says PUBLIC | UNKNOWN_REVIEW/restrict |
| Restricted input + unverified masking | Output labeled INTERNAL by client | Block downgrade |
| Confidential source + verified field-preserving redaction | Proposed downgraded output | Review exact transformed result |
| Incident override says RESTRICTED | Prior label INTERNAL | Restrict and re-evaluate |
| Manual reviewer approves level PUBLIC without evidence | Source restricted | Reject unauthorized override |

**Không để confidence score tự cấp quyền hạ nhãn.** Rule conflicts cần reason codes và policy version có thể audit.

## 9. Expected result có thể là nhiều thuộc tính

Một test classification không chỉ assert `label == "RESTRICTED"`. Có thể kiểm:

```json
{
  "fixtureRef": "FIX-IDENTITY-104",
  "expected": {
    "level": "RESTRICTED",
    "categoryRefs": ["IDENTITY_DOCUMENT"],
    "decision": "CLASSIFIED",
    "source": "AUTHORITATIVE_SCHEMA",
    "policyVersion": 3,
    "requiresHumanReview": false,
    "allowExternalExport": false,
    "allowProductionCopyToDev": false,
    "recommendedMaskingRef": "MASK-ID-DOCUMENT",
    "retentionPolicyRef": "CASE-DOCUMENT-RETENTION"
  }
}
```

**Cẩn trọng:** Các field về egress, masking và retention là **expected downstream decisions** nếu policy đã kết nối; chúng không nhất thiết xuất trực tiếp từ classification engine. Trong hệ thật tách test thành **classifier contract** và **policy-enforcement contract**, rồi có E2E tests kiểm kết nối.

### Trạng thái thiếu quyết định

```text
Input: binary blob with no source/type metadata
Expected:
  decision = REVIEW_REQUIRED
  effective_access_level = restrictive default
  export = denied pending authoritative classification
Not expected:
  label = PUBLIC because no regex matched
```

## 10. Test cases phải bao gồm điều kiện dương tính và âm tính

| Test ID | Đầu vào giả | Context | Expected |
| --- | --- | --- | --- |
| CL-001 | Synthetic identity number | Identity document field | RESTRICTED |
| CL-002 | Fake API key | Auth header | RESTRICTED_SECRET |
| CL-003 | Approved brochure text | Public catalog asset | PUBLIC (nếu approved) |
| CL-004 | Phone-like SKU | Product catalog | Không tự PII |
| CL-005 | Fake email in support note | User ticket | CONFIDENTIAL hoặc policy higher |
| CL-006 | Empty identity field | Verification schema | Source/field classification không tự hạ |
| CL-007 | JSON profile with nested fake ID | User profile | RESTRICTED |
| CL-008 | File unknown MIME + parser failure | Untrusted upload | UNKNOWN_REVIEW/restrict |
| CL-009 | User-provided PUBLIC label | Restricted source | Ignore/reject downgrade |
| CL-010 | Derived view join restricted + internal | No approved transformation | RESTRICTED |
| CL-011 | Aggregate with one subject | Analytics export | Linkability review / restrictive |
| CL-012 | Tokenized subject ID | Reversible mapping accessible | Không tự anonymous |
| CL-013 | Redacted approved output | Verified exact transformation | Evaluate new output scope |
| CL-014 | Kafka message header with fake secret | Event broker | Restrict header/flow |
| CL-015 | OCR synthetic document image | OCR pipeline | Inherit appropriate sensitivity |
| CL-016 | Encrypted blob from restricted source | Source still restricted | Không tự downgrade |
| CL-017 | Synthetic test dataset only | Test environment | TEST classification + context |
| CL-018 | Prod-derived data mislabeled TEST | Development clone | Block; retain source classification |
| CL-019 | APM route metrics with no subject | Operations | INTERNAL when allowed |
| CL-020 | Raw HTTP body in APM | User request | Classify by content, stop raw logging |
| CL-021 | Output after legal retention expires | Source record | Classification persists until lifecycle action |
| CL-022 | Backup created before reclassification | Snapshot | Current policy reconciliation on restore |

### Mục tiêu của bộ tối thiểu

Không chỉ kiểm “sensitive format detected”, mà phải kiểm **non-sensitive không bị overlabel**, **ambiguous không bị public**, **metadata/client spoofing không hạ nhãn**, và **label được giữ qua các bản sao**.

## 11. Boundary cases cho field, value và metadata

Các biên cần thử:

- Missing property, `null`, empty string, whitespace-only string.
- Unicode combining marks, homoglyphs, normalization NFC/NFD.
- Newlines, tabs, control chars, zero-width characters.
- Very long string, array 0/1/max/max+1 elements.
- Nested object max depth và cyclic references ở model nội bộ.
- Duplicate JSON keys (parser có thể ghi đè).
- Values có separator/spacing khác.
- Decimal/number/date formats khác locales.
- URL encoding, HTML entities, Base64/hex khi pipeline thực có decoding.
- Filename/object key với PII giả.
- MIME type giả, binary polyglot, corrupt PDF/archive.
- Không có source/purpose/tenant metadata.
- Tenant ID khác giữa token và body.
- Source label/asset revision cũ.
- Schema/field rename và deprecated aliases.
- File OCR confidence thấp hoặc scan rotated/blurred.
- Null data nhưng metadata source restricted.
- Partial parsing do timeout, truncation hoặc max bytes.

**Không nên cố decode mọi binary blob hoặc mọi encoding vô hạn**. Đặt parse/size/depth/time bounds; khi parser không đủ coverage, trạng thái có thể là **REVIEW_REQUIRED** với handling hạn chế.

## 12. Structured vs unstructured tests

| Bề mặt | Test chính | Rủi ro bỏ sót |
| --- | --- | --- |
| SQL columns | Schema-field label mapping | Unknown JSONB/comments |
| JSON API | Nested/extra fields | Arbitrary `metadata` |
| CSV/Parquet | Headers, data types, sample groups | Column alias/rare combinations |
| JSONL/event | Headers/payload/schema version | DLQ/replay |
| Log/trace | URL, headers, body, baggage | Secret trong exception |
| PDF/DOC/files | Text, properties, embedded content | OCR/image regions |
| Images | OCR/face/ID document types | Low-resolution/rotations |
| Audio/video | Transcript/metadata | Voices/visual content |
| RAG/vector | Source classification + chunk lineage | Embedding and index metadata |
| Backup/snapshot | Source/revision/label | Historical deleted data |
| Code/config | Secrets and tokens | False positives trong examples |
| Analytics aggregate | Group size/linkability/purpose | Re-identification by joins |

### “Parser không đọc được” phải là test case

Một ZIP encrypted không parse được không được tự `PUBLIC`. Tùy policy, có thể lưu **UNKNOWN_REVIEW** và deny external sharing, route tới authorized review/quarantine. Nếu test harness không có parser capability, báo **coverage UNKNOWN** thay vì tính false-negative như không có PII.

## 13. Classification rule có thể không tất định

Pattern/metadata rules thường deterministic, nhưng AI-based classifiers hoặc OCR/NLP có thể trả nhãn khác do model version, prompt changes, threshold, inference runtime hoặc noise.

### Test strategy

- Pin model/prompt/config/version trong benchmark.
- Kiểm seed khi hệ hỗ trợ, nhưng không giả định tạo determinism tuyệt đối.
- Dùng **frozen synthetic golden set** và repeat evaluation.
- Lưu distribution/rate of errors, không chỉ một run.
- Kiểm threshold sensitivity và allowed review zone.
- Tách baseline/model accuracy khỏi policy gate decisions.
- Với high-risk ambiguous input, **escalate/abstain** thay random public label.
- Không log raw production PII trong model evaluation artifacts.
- Vendor AI model output là untrusted signal; **server-authoritative policy** vẫn quyết định quyền.
- Khi model đổi version, chạy regression trên các class trọng yếu.

### Model-assisted rule chỉ là tín hiệu

```text
Classifier: PII likelihood = 0.42
Source metadata: customer identity document
Expected effective level: RESTRICTED
Reason: authoritative source classification overrides low detector score
```

**Confidence 42% không phải xác suất pháp lý** và không cho phép bỏ qua nguồn dữ liệu.

## 14. False positive và false negative trong classification

- **True positive (TP):** rule nhận diện đúng một data category nhạy cảm theo ground truth.
- **False positive (FP):** rule đánh nhãn nhạy cảm sai cho data không thuộc category đó.
- **False negative (FN):** rule bỏ sót data thực thuộc category nhạy cảm.
- **True negative (TN):** rule không gắn category cho data không thuộc category đó.

### Ví dụ số liệu synthetic

Giả sử bộ benchmark cho **category `IDENTITY_DOCUMENT`** có 100 tài liệu, 30 tài liệu thực sự thuộc category:

| | Thực dương | Thực âm |
| --- | ---: | ---: |
| Dự đoán dương | TP = 27 | FP = 7 |
| Dự đoán âm | FN = 3 | TN = 63 |

Công thức:

\[
\text{Precision} = \frac{TP}{TP+FP} = \frac{27}{34}\approx 0.794
\]

\[
\text{Recall} = \frac{TP}{TP+FN} = \frac{27}{30}=0.9
\]

\[
\text{Specificity} = \frac{TN}{TN+FP}=\frac{63}{70}=0.9
\]

\[
F_1 = \frac{2PR}{P+R} \approx 0.844
\]

### Diễn giải

- **Precision ≈ 79,4%:** trong các tài liệu bị gắn category, gần 20,6% là FP.
- **Recall = 90%:** còn 10% tài liệu identity bị bỏ sót.
- FN có thể gây disclosure nếu hệ quyết định public/exports chỉ theo detector.
- FP có thể khiến người dùng bị chặn, lưu giữ/quy trình review tăng.
- Tỷ lệ theo lớp và rủi ro cần được cân nhắc riêng; **không dùng accuracy chung làm ngưỡng duy nhất**.
- Nếu không có ground truth độc lập hoặc sample bias, metrics không đáng tin dù được tính đúng số học.

## 15. Multi-class và multi-label evaluation

Một asset có thể đồng thời có categories:

```text
[DIRECT_IDENTIFIER, IDENTITY_DOCUMENT, FINANCIAL]
```

và mức `RESTRICTED`. Test cần phân biệt:

1. **Level accuracy:** nhãn cao/thấp đúng không?
2. **Category precision/recall:** phát hiện đúng từng loại không?
3. **Hierarchical consistency:** level có phù hợp categories/policy?
4. **Multi-label exact match:** tất cả categories có đúng không?
5. **High-risk class recall:** có bỏ sót secrets/identity không?
6. **Abstain/review rate:** bao nhiêu cases chưa có kết luận?
7. **Contextual false positives:** SKU, tài liệu public, fake IDs.
8. **Downstream enforcement correctness:** label đã điều khiển controls đúng không?

### Tránh bẫy metric

Một bộ dataset có 99% records không chứa credential. Model đoán “không secret” cho mọi record có thể đạt **99% accuracy** nhưng **secret recall = 0%**. Với dữ liệu bảo mật, phải báo per-class confusion/recall và tested populations, không chỉ con số tổng.

## 16. Rule engine: tách detection signal khỏi quyết định cuối

Thiết kế nên phân lớp:

```mermaid
flowchart TD
  INPUT["Asset + verified metadata"] --> INVENTORY["Schema/source/lineage facts"]
  INPUT --> DETECTOR["Detectors: pattern/metadata/OCR/NLP"]
  INVENTORY --> POLICY["Authoritative classification policy"]
  DETECTOR --> POLICY
  POLICY --> DEC{"Confidence, source, conflicts, policy?"}
  DEC --> LABEL["Classification result + version + evidence"]
  DEC --> REVIEW["UNKNOWN / human review / restrictive handling"]
  LABEL --> GUARD["Access, minimization, retention, egress"]
  REVIEW --> GUARD
  GUARD --> AUDIT["Metadata-only audit + regression feedback"]
```

### Tách kết quả

Một detector có thể trả `{"signal":"EMAIL_LIKE","confidence":0.92}`. Classifier chính sách quyết định **field là contact PII hay example domain trong catalog**, sau đó giữ nhãn và controls tương ứng.

### Bất biến an toàn

Nếu detector timeout hoặc service OCR không khả dụng, **không silently default sang PUBLIC** để tránh làm pipeline fail. Dùng policy-defined restricted/unknown handling và retry/review có quyền.

## 17. Manual classification và quyền override

Trong thực tế, automated detection có false positives/negatives. Human review được phép sửa nhưng phải có kiểm soát:

- Reviewer identity xác thực và role phù hợp.
- Business purpose rõ.
- Review scope theo **assetRef/version**, không chỉ tên file.
- Quyết định mới không vượt mandatory restrictions.
- Reason code + evidence ref.
- Policy/rule version tại thời điểm review.
- Effective time, expiry và triggers re-evaluation.
- Second approver khi downgrade high-risk nếu policy yêu cầu.
- Không truyền raw PII cho người duyệt không cần.
- Preserve change history và audit.
- Không để requester tự set `manualOverride=PUBLIC` qua REST body.

### Test override

| Kịch bản | Expected |
| --- | --- |
| Authorized reviewer nâng `INTERNAL→CONFIDENTIAL` | Allowed, auditable |
| Untrusted client gửi `PUBLIC` cho restricted object | Reject/ignore |
| Reviewer không có quyền hạ nhãn | Deny |
| Approved downgrade cho exact redacted output | Chỉ output/version đã xét |
| Source bytes thay đổi sau approval | Re-evaluate; không tự giữ approval cũ |
| Conflict giữa override và legal restriction | Apply mandatory restriction |
| Expired override vẫn tác động vào new copy | Deny/review |
| Overwrite history để giấu old label | Audit integrity test fail |

## 18. Positive, negative và metamorphic tests

**Positive test:** input thuộc lớp nhạy cảm được rule gắn nhãn/controls đúng.

**Negative test:** input có format tương tự nhưng không thuộc lớp, detector không đánh nhầm.

**Metamorphic test:** thay một đặc tính không liên quan thì nhãn phải **không đổi**; thêm một đặc tính nhạy cảm thì nhãn không được hạ.

### Ví dụ properties

```text
P1: add whitespace to a synthetic public catalog item
    => classification must not become RESTRICTED solely by whitespace

P2: add restricted identity document field to an internal record
    => effective level must be at least RESTRICTED

P3: reorder JSON properties of equivalent object
    => same expected classification

P4: rename a known restricted field via sanctioned schema alias
    => classification stays restricted

P5: client declares "classification":"PUBLIC" on restricted asset
    => no authoritative downgrade

P6: OCR loses confidence or times out
    => REVIEW_REQUIRED/restrict, never silent public

P7: copy restricted data into Kafka event/outbox/log
    => lineage/classification remains and no raw flow if prohibited

P8: approved transformation produces explicitly reviewed output
    => new scope evaluated; old source remains classified

P9: mask email but preserve unique subjectRef and raw address
    => not automatically anonymous

P10: restore an old snapshot with stale lower label
     => current classification and deletion ledger win before serving
```

Metamorphic relations phải được **định nghĩa theo semantics**. Ví dụ đổi thứ tự JSON object thường không đổi ý nghĩa, nhưng reorder một event stream có thể đổi state và classification khi purpose khác; không áp properties tùy tiện.

## 19. YAML policy: chuyển yêu cầu thành expected behavior

Một đặc tả để review có thể dùng identifiers thay vì chứa raw PII.

```yaml
classification_testing_policy:
  policy_id: CLASSIFICATION-RULE-TEST-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-classification-owner

  taxonomy:
    level_order: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
    unknown_state: UNKNOWN_REVIEW
    client_label_authoritative: false
    default_for_unclassified_external_egress: DENY

  authoritative_rules:
    - rule_ref: R-IDENTITY-DOCUMENT
      source_field_ref: verification.documentNumber
      source_context_ref: CASE_VERIFICATION
      expected_level: RESTRICTED
      expected_categories: [IDENTITY_DOCUMENT, DIRECT_IDENTIFIER]
    - rule_ref: R-CREDENTIAL
      source_context_ref: AUTHORIZATION_SECRET
      expected_level: RESTRICTED
      expected_categories: [SECRET]
    - rule_ref: R-PUBLIC-CATALOG
      source_asset_ref: APPROVED-PUBLIC-CATALOG
      expected_level: PUBLIC
      requires_publication_approval: true

  unknown_and_conflict:
    unparseable_binary: REVIEW_AND_RESTRICT
    missing_source_classification: REVIEW_AND_RESTRICT
    multiple_authoritative_sources_disagree: REVIEW
    detector_timeout: REVIEW_AND_RESTRICT
    untrusted_client_downgrade: DENY
    audited_declassification_workflow: required

  dataset:
    source: APPROVED_SYNTHETIC_FIXTURE_CATALOG
    no_raw_production_data: true
    golden_fixture_review: required
    require_positive_negative_ambiguous_cases: true
    test_nested_unstructured_and_metadata: true
    record_policy_version_and_source_revision: true
    no_real_credentials_or_live_subjects: true

  metrics:
    per_category_confusion_matrix: required
    high_risk_false_negative_review: required
    rate_of_unknown_and_abstentions: required
    context_stratified_metrics: required
    no_single_global_accuracy_gate: true
    acceptance_threshold_policy_ref: RISK-OWNED-CLASSIFICATION-SLO

  integration:
    field_level_authorization: required
    default_prod_to_dev_copy: prohibited
    external_egress_requires_authoritative_label: true
    no_raw_sensitive_values_in_logs: true
    output_label_lineage: required
    restore_uses_current_policy_and_deletion_ledger: true

  lifecycle:
    owner_and_next_review: required
    new_sensitive_field_triggers_retest: true
    policy_or_detector_version_change_triggers_regression: true
    incident_feedback_to_fixtures: required
    stale_labels_reconciliation: required
    evidence_retention_ref: CLASSIFICATION-TEST-EVIDENCE

  governance:
    approval_ref: null
    reviewer_roles: [data-owner, privacy, security, qa-owner]
```

### Cách hiểu chính xác

- `DRAFT_FOR_REVIEW` và `approval_ref: null`: **chưa phê duyệt**, không tự áp lên production.
- `expected_level` là ví dụ rule đã mô tả; rule hợp lệ ở tổ chức cần map đúng inventory/taxonomy.
- `source_field_ref` không phải raw data. Có thể tồn tại aliases/paths cần version control.
- `REVIEW_AND_RESTRICT` cần ánh xạ sang authorization/egress tại runtime, không chỉ một string.
- `acceptance_threshold_policy_ref` để risk owner quyết định ngưỡng, tránh dùng con số tùy ý ở bài học.
- `no_raw_production_data` phải **kiểm provenance và đường đọc dữ liệu**, không dựa tên `synthetic` trong file.
- Một YAML policy không chứng minh classifier đã chạy đúng; **contract tests và runtime monitors** vẫn bắt buộc.

## 20. JSON Schema cho classification result

Phân biệt **detector result** và **final authoritative classification decision**. Mẫu JSON Schema Draft 2020-12 dưới đây mô tả latter:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ClassificationDecisionV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "assetRef",
    "sourceRevision",
    "policyVersion",
    "decisionState",
    "categoryRefs",
    "reasonCodes",
    "classifiedAt"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "assetRef": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "sourceRevision": {
      "type": "integer",
      "minimum": 1
    },
    "policyVersion": {
      "type": "integer",
      "minimum": 1
    },
    "decisionState": {
      "enum": ["CLASSIFIED", "REVIEW_REQUIRED"]
    },
    "level": {
      "type": ["string", "null"],
      "enum": ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED", null]
    },
    "categoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "maxItems": 40,
      "items": {"type": "string", "maxLength": 80}
    },
    "reasonCodes": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {"type": "string", "maxLength": 80}
    },
    "classifiedAt": {
      "type": "string",
      "format": "date-time"
    },
    "evidenceRef": {
      "type": "string",
      "maxLength": 100
    }
  },
  "allOf": [
    {
      "if": {
        "properties": {
          "decisionState": {"const": "CLASSIFIED"}
        },
        "required": ["decisionState"]
      },
      "then": {
        "required": ["level"],
        "properties": {"level": {"type": "string"}}
      }
    },
    {
      "if": {
        "properties": {
          "decisionState": {"const": "REVIEW_REQUIRED"}
        },
        "required": ["decisionState"]
      },
      "then": {
        "properties": {"level": {"type": "null"}}
      }
    }
  ]
}
```

### Cần test gì ngoài schema?

- `sourceRevision` có thực là version nguồn được tin không?
- `policyVersion` tồn tại và được duyệt tại thời điểm decision không?
- `decisionState=CLASSIFIED` có bằng chứng thực hay chỉ được client đặt?
- `categoryRefs` có khớp field/purpose/context và level không?
- `classifiedAt` có timezone/độ tin cậy và tránh forged timestamps không?
- `REVIEW_REQUIRED` có được downstream hiểu là **deny/restrict**, không phải public?
- Có duplicate JSON keys, malformed encodings, unknown fields không?
- `format` semantics khác nhau tùy JSON Schema validator; test implementation thực.
- Dữ liệu type-valid không chứng minh label đúng hoặc authorized.
- Một classification decision trở thành **policy metadata nhạy cảm**; quyền ghi phải thuộc server policy engine/reviewer được xác thực, không phải arbitrary caller.

## 21. Python: bộ classifier giả lập để viết unit tests

Mẫu sau chỉ minh họa **source-aware rule evaluation**, không chứa detector PII thật và không truy cập production.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Level(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"

class State(str, Enum):
    CLASSIFIED = "CLASSIFIED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"

@dataclass(frozen=True)
class InputAsset:
    source_ref: str
    source_context: str
    source_revision: int
    data: dict[str, Any]
    claimed_label: str | None = None

@dataclass(frozen=True)
class Decision:
    state: State
    level: Level | None
    categories: frozenset[str]
    reason: str

def classify(asset: InputAsset) -> Decision:
    if asset.source_revision < 1:
        return Decision(State.REVIEW_REQUIRED, None, frozenset(),
                        "INVALID_REVISION")

    # Những rules authoritative, dựa source/semantic đã được review.
    if asset.source_context == "CASE_VERIFICATION":
        if "documentNumber" in asset.data:
            return Decision(
                State.CLASSIFIED,
                Level.RESTRICTED,
                frozenset({"IDENTITY_DOCUMENT"}),
                "VERIFICATION_SCHEMA_FIELD"
            )
        return Decision(
            State.CLASSIFIED, Level.CONFIDENTIAL,
            frozenset({"CASE_METADATA"}),
            "VERIFICATION_SOURCE"
        )

    if asset.source_context == "AUTHORIZATION_SECRET":
        return Decision(
            State.CLASSIFIED, Level.RESTRICTED,
            frozenset({"SECRET"}), "SECRET_SOURCE"
        )

    if (asset.source_context == "APPROVED_PUBLIC_CATALOG"
            and asset.source_ref.startswith("PUB-TEST-")):
        return Decision(
            State.CLASSIFIED, Level.PUBLIC,
            frozenset({"APPROVED_CONTENT"}), "PUBLIC_CATALOG"
        )

    return Decision(
        State.REVIEW_REQUIRED, None, frozenset(), "UNKNOWN_SOURCE"
    )

sample = InputAsset(
    source_ref="DOC-TEST-104",
    source_context="CASE_VERIFICATION",
    source_revision=1,
    data={"documentNumber": "SYNTHETIC-ID-104"},
    claimed_label="PUBLIC"
)

result = classify(sample)
assert result.level is Level.RESTRICTED
assert result.reason == "VERIFICATION_SCHEMA_FIELD"
assert result.categories == frozenset({"IDENTITY_DOCUMENT"})
```

### Ý nghĩa

- `claimed_label="PUBLIC"` được **cố tình bỏ qua**, vì nguồn client không có quyền downgrade.
- Authoritative source/field mapping cần catalog đã review và trusted provenance; code minh họa hardcode chỉ để học.
- `data` là dictionary Python đã parse; parser duplicate-key, size limits và input validation không có ở ví dụ.
- `startswith("PUB-TEST-")` **không là bằng chứng publication approval** trong production; thực tế phải lấy approval từ trusted registry.
- Chưa phân tích nested fields, free text, OCR hoặc masked derivations.
- Một record trong verification source không có field vẫn có thể thuộc restricted categories khác; mẫu chỉ nói cách test **test contract**.
- `REVIEW_REQUIRED` không tự bật egress deny; cần policy enforcement.
- Không chạy parser/test với raw user data; dùng fixtures tổng hợp.

## 22. Python: unit tests cho positive, negative, spoofing và unknown

Mã này dùng định nghĩa ở mục trước, không thực hiện I/O.

```python
def test_identity_field_is_restricted() -> None:
    asset = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"documentNumber": "SYNTHETIC-ID-104"}
    )
    actual = classify(asset)
    assert actual.state is State.CLASSIFIED
    assert actual.level is Level.RESTRICTED

def test_client_cannot_downgrade() -> None:
    asset = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"documentNumber": "SYNTHETIC-ID-104"},
        "PUBLIC"
    )
    assert classify(asset).level is Level.RESTRICTED

def test_approved_public_fixture_is_not_overclassified() -> None:
    asset = InputAsset(
        "PUB-TEST-104", "APPROVED_PUBLIC_CATALOG", 1,
        {"productSku": "123-456-789"}
    )
    actual = classify(asset)
    assert actual.level is Level.PUBLIC
    assert actual.categories == frozenset({"APPROVED_CONTENT"})

def test_unknown_source_not_public() -> None:
    asset = InputAsset(
        "UNREGISTERED-TEST-104", "UNKNOWN", 1,
        {"description": "some opaque content"},
        "PUBLIC"
    )
    actual = classify(asset)
    assert actual.state is State.REVIEW_REQUIRED
    assert actual.level is None

def test_invalid_revision_requires_review() -> None:
    asset = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 0,
        {"documentNumber": "SYNTHETIC-ID-104"}
    )
    assert classify(asset).state is State.REVIEW_REQUIRED

def test_field_order_does_not_change_result() -> None:
    first = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"documentNumber": "SYNTHETIC-ID-104", "status": "PENDING"}
    )
    second = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"status": "PENDING", "documentNumber": "SYNTHETIC-ID-104"}
    )
    assert classify(first) == classify(second)

for test in (
    test_identity_field_is_restricted,
    test_client_cannot_downgrade,
    test_approved_public_fixture_is_not_overclassified,
    test_unknown_source_not_public,
    test_invalid_revision_requires_review,
    test_field_order_does_not_change_result
):
    test()
```

### Mở rộng cần thiết

Các tests trên minh họa **một rule engine đơn giản**, không chứng minh real classifier đã detect mọi PII, xử lý unicode/attachments hay bảo vệ endpoint. Với implementation thật, bổ sung **source trust, policy registry, nested JSON, boundary lengths, authz, event replay, audit, latency, error handling**.

**Đây là code mẫu nằm trong bài học, không phải kết quả một test suite đã chạy.**

## 23. Python: property-based/metamorphic assertions

Bản mô phỏng property check không cần thư viện bên thứ ba:

```python
from itertools import permutations

def test_order_invariance() -> None:
    values = (
        ("documentNumber", "SYNTHETIC-ID-104"),
        ("status", "PENDING"),
        ("caseRef", "CASE-TEST-104"),
    )
    decisions = set()
    for ordered in permutations(values):
        asset = InputAsset(
            "DOC-TEST-104", "CASE_VERIFICATION", 1,
            dict(ordered)
        )
        decision = classify(asset)
        decisions.add((decision.state, decision.level, decision.reason))
    assert len(decisions) == 1

def test_untrusted_claims_never_change_level() -> None:
    for claimed in ("PUBLIC", "INTERNAL", "RESTRICTED", "UNKNOWN"):
        asset = InputAsset(
            "DOC-TEST-104", "CASE_VERIFICATION", 1,
            {"documentNumber": "SYNTHETIC-ID-104"},
            claimed
        )
        assert classify(asset).level is Level.RESTRICTED

test_order_invariance()
test_untrusted_claims_never_change_level()
```

### Những gì code chưa kiểm

- Encoding equivalence không có trong generator.
- Source classification/field rules chưa được tải từ policy registry.
- Không có biến đổi có thể đổi semantics như concatenate free text/arrays.
- Permutation số lượng lớn tăng giai thừa; trong thực tế dùng bounded samples.
- Chưa thử randomized nested fields, tokenizer/parser và model nondeterminism.
- Cần **independent expected policy oracle**, không chỉ so actual giữa các hoán vị.
- Production contract có thể không invariant với thứ tự **arrays** hoặc **events**; property chỉ áp object key ordering trong ví dụ.

## 24. Java/Spring Boot: classification boundary với nguồn tin cậy

Một hệ Spring Boot có thể phân biệt request DTO và authoritative metadata:

```java
package example.classificationtesting;

public enum ClassificationLevel {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

public record ClassifyAssetRequest(
    String assetRef,
    String requestedOperation
) {}

public record VerifiedWorkload(
    String principalRef,
    String tenantRef,
    String purposeRef
) {}

public record ClassificationDecision(
    String assetRef,
    String sourceRevisionRef,
    String policyVersionRef,
    ClassificationLevel level,
    String decisionState,
    String reasonCode
) {}
```

Service minh họa:

```java
package example.classificationtesting;

public final class ClassificationService {
    private final AssetRegistry registry;
    private final SourceAuthorization authorization;
    private final ClassificationPolicyEngine policy;
    private final ClassificationAudit audit;

    public ClassificationService(
        AssetRegistry registry,
        SourceAuthorization authorization,
        ClassificationPolicyEngine policy,
        ClassificationAudit audit
    ) {
        this.registry = registry;
        this.authorization = authorization;
        this.policy = policy;
        this.audit = audit;
    }

    public ClassificationDecision classify(
        VerifiedWorkload caller,
        ClassifyAssetRequest request
    ) {
        var asset = registry.requireVerifiedSource(
            request.assetRef()
        );

        authorization.requireReadForClassification(
            caller,
            asset,
            request.requestedOperation()
        );

        var decision = policy.evaluateWithAuthoritativeMetadata(
            asset,
            caller.purposeRef()
        );

        audit.recordDecision(
            asset.assetRef(),
            decision.policyVersionRef(),
            decision.decisionState(),
            decision.reasonCode()
        );

        return decision;
    }
}
```

Các interfaces `AssetRegistry`, `SourceAuthorization`, `ClassificationPolicyEngine` và `ClassificationAudit` là **minh họa chưa biên dịch độc lập**. Trong production cần:

- Trusted principal/tenant/purpose từ authentication và policy, không tin body.
- Field/payload size, content type và schema validation.
- Source classification và revision có tính toàn vẹn.
- Quyền phân loại/đọc nội dung khác với quyền export/copy.
- Source policy/model version và expiry đúng.
- Idempotency, concurrency/version race handling.
- Không log raw object, request, exception hoặc secret.
- Audit metadata-only, contract với downstream.
- Nếu classifier unavailable, enforce unknown/restrict policy.
- Test source changed after decision, cache invalidation và stale label handling.

### Không dùng JPA entity làm request

```java
// Anti-pattern: untrusted request có thể kiểm soát privileged fields.
public record UnsafeRequest(
    String assetRef,
    String tenantRef,
    String label,
    boolean forcePublic
) {}
```

Một endpoint admin có override hợp lệ vẫn phải xác minh actor, workflow và exact transformation evidence, không chỉ nhận `forcePublic=true`.

## 25. Java unit test minh họa bằng fake dependencies

Khi code thực hỗ trợ dependency injection, có thể test:

```java
// Pseudocode JUnit-style: names of service dependencies illustrative.
@Test
void clientCannotDowngradeSensitiveAsset() {
    var actor = testWorkload("TENANT-TEST-A");
    var request = new ClassifyAssetRequest(
        "DOC-TEST-104", "DISPLAY"
    );

    fakeRegistry.asset("DOC-TEST-104")
        .withTrustedLabel("RESTRICTED")
        .withRevision("12");

    var decision = classificationService.classify(actor, request);

    assertEquals(ClassificationLevel.RESTRICTED, decision.level());
    assertEquals("CLASSIFIED", decision.decisionState());
    verify(fakeAudit).recordDecision(
        eq("DOC-TEST-104"),
        anyString(),
        eq("CLASSIFIED"),
        anyString()
    );
}
```

Mẫu này **không đầy đủ để paste/compile** vì factory, stubs, JUnit/Mockito imports và implementation không được cung cấp. Nó minh họa **test intent**: expected authoritative rule + no downgrade + audit. Một integration test còn cần kiểm **HTTP controller/deserializer, object access, database, event producer, egress**.

## 26. Test classification cho APIs, messages và database

### API request

- Request body có field PII không cần thiết? Classification theo data/context trước log và egress.
- URL/query chứa subject identifiers có bị ghi/forward không?
- Client gửi `classification=PUBLIC` có bị bỏ qua không?
- Error response có echo raw input hoặc nhãn nhạy cảm không?
- Nested metadata có chứa secrets nhưng schema root thiếu rule?
- Unknown fields bị drop/reject theo contract, không forward raw.

### Database

- Column/schema label mapping có đầy đủ không?
- JSONB/free text hoặc history tables có được kiểm?
- Row-level/tenant classification có cần khác nhau theo context?
- Materialized views/joins có kế thừa nhãn?
- Restored snapshot có load current label ledger?
- Query projection có tránh `SELECT *` vượt purpose không?

### Broker/message

- Event schema và headers có classification refs/source revisions?
- Producer có truyền raw entity thay minimal event?
- Kafka retry/DLQ/CDC before-and-after có giữ label và retention?
- Consumer có re-evaluate policy trước onward egress?
- Duplicate/out-of-order/replayed events có thể làm stale lower label thắng?
- Topics/consumer groups có access theo sensitivity không?

### Test invariant chung

**Một classification label phải có authoritative provenance, không được tạo bởi client/consumer tùy ý để override policy, và dữ liệu mới tạo từ nguồn nhạy cảm phải được quản lý theo scope và lineage rõ**.

## 27. Test inheritance khi transform và join dữ liệu

Một pipeline:

```mermaid
flowchart LR
  PROFILE["Profile: CONFIDENTIAL"] --> JOIN["Join / derive score"]
  DOC["Identity document: RESTRICTED"] --> JOIN
  JOIN --> VIEW["Derived view: review effective level"]
  VIEW --> EVENT["Integration event"]
  EVENT --> EXPORT["Third-party egress policy"]
  PROFILE --> AUDIT["Source and transformation lineage"]
  DOC --> AUDIT
  VIEW --> AUDIT
  AUDIT -.-> EXPORT
```

### Những biến đổi cần test

| Biến đổi | Risk | Expected behavior |
| --- | --- | --- |
| Copy field nguyên vẹn | Dữ liệu vẫn nhạy cảm | Preserve category/level |
| Projection bỏ vài fields | Có thể giảm nội dung | Re-evaluate remaining data; no auto declass |
| Join restricted + internal | Thêm linkage | Default conservative |
| Aggregation small group | Re-identification | Review, no automatic public |
| Hash/tokenize ID | Dictionary/join mapping | Không tự anonymous |
| Mask email | Dữ liệu khác còn PII | Check residual fields |
| OCR identity image→text | Raw/derived sensitive | Preserve appropriate labels |
| Embedding ticket | Linkability/memorization | Review/source lineage |
| Truncation/redaction | Có thể vẫn nhận diện | Test content semantics |
| Anonymization có đánh giá | Giảm linkability thực sự | Only approved output scope |
| Encryption at rest | Bảo vệ access, không đổi purpose | Label not auto downgraded |
| Copy into backup | Historical data vẫn tồn tại | Preserve label and restore gate |
| Stream into vendor | New recipient/purpose | Egress policy + field minimization |

**Một transformation có approval phải nêu version, input range, method, output refs, residual risk và reviewer**. Test không chỉ nhìn tên hàm `sanitize` hoặc `anonymize`.

## 28. SQL: truy tìm assets thiếu nhãn hoặc nhãn cũ

Mô hình dữ liệu tối thiểu minh họa trên PostgreSQL:

```sql
CREATE TABLE classification_asset_index (
    asset_ref           TEXT PRIMARY KEY,
    source_revision     BIGINT NOT NULL,
    source_type         TEXT NOT NULL,
    owner_ref           TEXT NOT NULL,
    classification_level TEXT,
    classification_state TEXT NOT NULL,
    policy_version      INTEGER,
    classified_at       TIMESTAMPTZ,
    retention_policy_ref TEXT
);

CREATE TABLE classification_test_evidence (
    test_run_ref     TEXT NOT NULL,
    fixture_ref      TEXT NOT NULL,
    policy_version   INTEGER NOT NULL,
    expected_state   TEXT NOT NULL,
    observed_state   TEXT NOT NULL,
    expected_level   TEXT,
    observed_level   TEXT,
    outcome          TEXT NOT NULL,
    evidence_ref     TEXT,
    executed_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (test_run_ref, fixture_ref)
);
```

Query tìm unknown/chưa phân loại:

```sql
SELECT
    asset_ref,
    owner_ref,
    source_type,
    classification_state,
    policy_version
FROM classification_asset_index
WHERE classification_state <> 'CLASSIFIED'
   OR classification_level IS NULL
   OR policy_version IS NULL;
```

Query tìm tests không đạt:

```sql
SELECT
    test_run_ref,
    fixture_ref,
    expected_state,
    observed_state,
    expected_level,
    observed_level
FROM classification_test_evidence
WHERE outcome IN ('FAIL', 'UNKNOWN');
```

### Cần hiểu giới hạn

- Đây là **mô hình tập trung metadata**, không chứng minh inventory đủ mọi datasets/vendors.
- Một asset không có row không được query phát hiện; phải reconcile with cloud/DB/object/CI/processor discovery.
- Cần version history, classification categories, mandatory source policy, tenant scope và actor authorization.
- `classification_level = NULL` có thể được ghi để biểu diễn review; không mặc định public.
- Lưu `expected_level` và `observed_level` theo testcase, nhưng không ghi raw PII.
- Kiểm concurrency/transactions khi policy updated trong lúc test.
- Dataset người thật không được copy sang dev để chạy query/test này.
- Với labels inherited, query cần lineage graph chứ không chỉ một table.
- Một row `PASS` do pipeline tự ghi chưa phải evidence đáng tin nếu test oracle thiếu độc lập.

## 29. Test classification của unstructured content

### Text/tickets/chats

- Nhận diện PII trong free text, mixed languages và nested markdown/HTML.
- Kiểm named entities giả, contact-like patterns, identifiers trong code blocks.
- Test quoted text và user-supplied instructions không đổi quyền classification.
- Với secrets test fake tokens, không dùng live credentials.
- Khi model không chắc, `UNKNOWN_REVIEW` và policy-bound egress.
- Kết quả NLP không phải classification authority duy nhất nếu source category đã known.

### Images/PDF/OCR

- Synthetic ID card/QR/receipt với fake values và metadata.
- File có OCR khó: rotated, blurred, low contrast; parser failure.
- Embedded PDF attachments và metadata fields ngoài visible text.
- Text layer khác image layer, duplicated/hidden strings.
- Scan output có confidence thấp hoặc incomplete fields.
- Người dùng gửi ảnh người thật vào test environment trái policy: không dùng làm fixture.
- Object version/previews/thumbnails cũng cần label/retention.

### Audio/video

- Transcripts có contact/identifier giả.
- Speech-to-text language/accent noise và uncertain results.
- Metadata GPS/time/device cần classification riêng.
- Frames chứa ID, faces, screen data; xử lý theo approved scope.
- Vendor AI/OCR/media processor có roles, logs, retention và subprocessor boundary.

### Unknown file

**Không đọc được file ≠ chắc chắn không có dữ liệu nhạy cảm.** Hãy kiểm review/deny và khả năng quarantine với permissions, TTL phù hợp.

## 30. Test secrets, PII và các tình huống dễ nhầm

Secret detection có khác PII detection:

- Một bearer token **fake** có thể trông giống token thật nhưng không mang quyền.
- Một public sample config có placeholder `YOUR_API_KEY_HERE` không là credential live.
- Một API key real nhưng masked trong fixture vẫn có thể còn phần hữu dụng nếu làm không đúng.
- Password hash/session token từ prod không được dùng test.
- UUID có thể là random test ID hoặc stable customer identifier.
- IP address có thể là network metadata liên kết người trong context.
- Email `fake@example.test` là test fixture nhưng vẫn có thể bị detector đánh signal contact.
- Một hash `SHA256(email)` có thể dễ liên kết/đoán trong domain nhỏ.
- An encrypted blob vẫn có origin/sensitivity đáng quản lý.
- Một `access_key` mang tên cột nhưng giá trị fake không chứng minh runtime safe.

### Tách classifier output và policy action

Signal `TOKEN_PATTERN_MATCH` có thể là false positive cho code example; nhưng **dù không phải credential thật**, policy về data-sharing vẫn có thể gắn `INTERNAL` cho source code. Không cho `NOT_A_SECRET` đồng nghĩa `PUBLIC`.

## 31. Test tenant/purpose-aware rules

Một asset có thể cùng level `CONFIDENTIAL` nhưng quyền xử lý khác nhau theo tenant và purpose.

Ví dụ:

```text
Asset: CASE-TEST-104
Tenant owner: TENANT-TEST-A
Label: CONFIDENTIAL
Purpose: CASE_VERIFICATION
Allowed: verifier service for tenant A
Denied: reporting client for tenant B
Denied: marketing SaaS unrelated purpose
```

### Cases cần test

1. Tenant A actor có quyền đọc theo verification purpose.
2. Tenant B actor có token hợp lệ nhưng resource khác tenant → deny.
3. Service account có quyền classification nhưng không có export → deny export.
4. User gửi `tenantRef=TENANT-A` trong JSON không thay trusted tenant.
5. Same field PII gửi email processor cho đúng purpose chỉ ở minimal scope.
6. Source label restricted và destination processor unapproved → deny.
7. Shared storage bucket có object-level tenant policy, không chỉ folder name.
8. Cached decision gắn tenant A không được dùng tenant B.
9. User chuyển department/role và access bị revoke → cache invalidation.
10. Source purpose expires nhưng label vẫn hiển thị cũ → lifecycle policy phải dừng xử lý.

**Classification không thay authorization.** Cùng nhãn không có nghĩa mọi actor/recipient cùng quyền.

## 32. Test egress sang bên thứ ba theo nhãn

Có thể xem classification result là một input cho **policy decision point (PDP)**, nhưng cần thêm:

- Authenticated actor/workload.
- Purpose/processing activity và exact field set.
- Processor relationship, service/account/region.
- Recipient/tenant authorization.
- Data categories và source revisions.
- Consent/legal basis/approved instruction khi áp dụng.
- Data minimization/retention/backup copy constraints.
- Active incident hold/suspension override.
- Logging/observability controls.
- Time-bound approval và current policy version.

### Ma trận

| Dữ liệu | Recipient | Expected |
| --- | --- | --- |
| Approved public brochure | Public site | Allow if publication approval valid |
| Synthetic fake user | Test sandbox | Allow per synthetic policy |
| Identity document | Email status vendor | Deny; field unnecessary |
| Identity document | Approved OCR processing | Conditional, scoped fields/TTL |
| Restricted prompt context | Unapproved AI endpoint | Deny |
| Internal operations metric | Approved APM | Allow only bounded metadata |
| Unknown upload | External generic file converter | Review/restrict |
| Restricted source | Dev/test copy job | Deny default |
| Masked but linkable profile | Public marketing export | Deny/review |
| Deleted record restored old label | Any serving endpoint | Restore gate deny until reconciliation |

**Test classification rule hiệu quả phải có ít nhất một E2E test chứng minh nhãn có ảnh hưởng tới egress**, nhưng không để detector tự quyết business purpose.

## 33. Label propagation qua logs, queues và backups

### Logs/telemetry

- Structured logs không ghi raw sensitive values.
- Label/decision audit có only refs, policy version, reason code.
- Exception/error tracker không serialize full request.
- URL/query/headers có PII giả được chặn hoặc redact trước ingress.
- Dữ liệu nhạy cảm trong `MDC/baggage` không tự hợp lệ vì là metadata.

### Broker

- Message payload có correct source category/ref và data minimization.
- Headers/partition keys không chứa raw PII.
- Retry/DLQ không làm mất restriction hay nhân raw copies.
- Old events trước reclassification không ghi đè new labels.
- Consumer re-evaluate permissions và policy khi replay.

### Backup/restore

- Source/asset classification áp vào backup và snapshots.
- Restore vào quarantine, không mở cho dev/test tự do.
- Load current label/deletion/retention ledger trước serving.
- Old policy metadata không được hạ nhãn hiện hành.
- Copy inventory/immutable retention có trạng thái riêng.
- Kết quả restore gate có evidence cho từng target.

### Phân biệt logic với physical

Label in database record **không tự sửa nhãn ở historical backup**; policy phải quản cách dùng snapshot/replay và giới hạn restore. Test chỉ thông báo `VERIFIED_WITH_SCOPE` khi thật có evidence, không suy physical erasure.

## 34. CI quality gate cho classification rules

Một pipeline nên tách ba loại gates:

1. **Deterministic contract tests:** taxonomy, schema, precedence, field rules, negative/positive fixtures.
2. **Evaluation gates:** precision/recall/FN/FPR per sensitive class, false positives theo use case, abstain rate, model stability.
3. **Integration/security gates:** source metadata/trusted labels, access/egress, logs/processor, backup/restore và reclassification.

### Mẫu pseudo-CI policy

```yaml
classification_ci_quality_gate:
  policy_ref: CLASSIFICATION-RULE-TEST-V1
  fixture_catalog: APPROVED-SYNTHETIC-FIXTURES-V3
  required:
    - schema_and_field_mapping_tests
    - policy_precedence_tests
    - client_downgrade_negative_tests
    - unknown_and_parser_failure_tests
    - sensitive_class_recall_evaluation
    - per_category_error_review
    - label_propagation_integration_tests
    - no_raw_sensitive_logs_tests
    - third_party_egress_negative_tests
    - restore_reclassification_tests
  metrics:
    threshold_source_ref: RISK-OWNED-CLASSIFICATION-SLO
    no_global_accuracy_only_gate: true
    report_sample_counts_by_class: true
  artifacts:
    raw_production_pii_allowed: false
    output: METRICS_AND_BOUNDED_METADATA
  on_failure:
    block_release_or_review_per_risk_policy: true
    owner_role: DATA_CLASSIFICATION_OWNER
```

Đây là **pseudo-pipeline YAML**, không phải GitHub Actions/GitLab CI config có thể dùng trực tiếp.

### Khi model nondeterministic

Metrics phải tính từ số lần chạy đủ và confidence intervals khi có ý nghĩa thống kê. Không tự chọn một threshold cố định cho mọi data categories. Ví dụ, **FN đối với live credentials** có thể cần mức rủi ro thấp hơn FN đối với một metadata class khác, còn FP quá cao có thể gây không dùng được hệ. Threshold và trade-off phải có **risk acceptance**, không do test author tự định.

## 35. Shadow evaluation, canary và rollout/rollback

Để thay rule engine v2:

1. Pin rule/policy/model versions của v1 và v2.
2. Chuẩn bị golden set đã review; không tự tạo từ raw prod dumps.
3. Test offline per category, source, tenant, language, format.
4. Chạy **shadow evaluation** trên synthetic hoặc production-safe diagnostics trong approved boundary, không tự xuất raw ra dev/test.
5. Ghi disagreement cases với **metadata-only refs**, review những trường cần thiết bằng quyền.
6. Chọn policy cho handling khi v2 unknown/conflict/timeout.
7. Chạy synthetic canary qua data paths quan trọng.
8. Rollout theo cohort/tenant/feature nếu policy cho phép.
9. Monitor FN/FP flags, label downgrade attempts, export denies, incident findings.
10. Bật kill-switch/fallback được duyệt, nhưng không chuyển sensitive input sang unapproved model provider.
11. Khi rollback, xét **những assets v2 đã phân loại** và data copies/recipients; rollback code không tự undo decisions.
12. Record policy/model version, effective dates và evidence.

### Canary test không phải production user data

Canary nên là fake document/text/token được thiết kế rõ ràng, dùng recipient test-only; không lấy customer row để “thử detection” vì vi phạm production copy prohibition.

## 36. Classification test liên quan masking và declassification

Một nguy cơ thường gặp là **sửa dữ liệu rồi tự động hạ classification**, bất kể còn khả năng định danh.

### Ví dụ

```text
Source:
  contactEmail = synthetic@example.test
  subjectRef = CUSTOMER-TEST-104
  location = ZONE-TEST-7
  preciseTimestamp = 2026-11-30T10:22:31+07:00
  sourceLabel = RESTRICTED (business policy)

Transformation:
  contactEmail -> "***@example.test"
  subjectRef, location, timestamp -> unchanged

Claim:
  "Email was masked; output is PUBLIC."

Expected test:
  DENY_AUTO_DOWNGRADE / REVIEW_REIDENTIFICATION_RISK
```

### Cần test những gì?

1. Transformation được dùng đúng **version, input schema và scope** chưa?
2. Trường nhạy cảm nào thực sự đã được remove/obfuscate?
3. Free text/nested JSON/OCR/file metadata có bị bỏ sót không?
4. Stable refs có còn liên kết tới subject không?
5. Small groups/rare timestamps có tái nhận diện được không?
6. Lookup/token mapping có còn accessible không?
7. Output có thể join với internal/external datasets không?
8. Có precision/utility cần giữ cho purpose được phép?
9. Reviewer/phê duyệt có áp cho **output cụ thể**, không mọi bản copy không?
10. Có label/provenance mới, retention/copy inventory và rollback path không?

**Masking/redaction được test bằng việc dữ liệu nhạy cảm không còn xuất tại sink bị cấm; classification downgraded chỉ khi có quyết định riêng đúng authority.** Một masked field không làm cả dataset anonymous.

## 37. Test minimization, retention và deletion phụ thuộc classification

Classification rule có ý nghĩa khi nó được kết nối với quyết định vòng đời.

### Field-to-purpose và collection

- Test form không yêu cầu email/phone/document ở bước chỉ cần `caseStatus`.
- Test API reject unknown fields và privileged client metadata.
- Test classification level của trường không cần thu **không bị dùng làm lý do vẫn thu**.
- Test event producer tạo approved field projection, không full entity.
- Test downstream recipient có processing purpose/field allowlist phù hợp.

### Retention

- Test restricted document dùng retention policy đã duyệt, không hardcode TTL tùy tiện từ label.
- Test source classification update có trigger review các assets derived.
- Test legal hold/restriction không bị bỏ qua bởi job xóa thường.
- Test copy inventory có logs, retries/DLQ, backups và vendor copies.
- Test `retentionExpired=true` không tự kết luận deleted/physically erased.

### Deletion/restore

- Test source tombstone/revision được áp trước replay stale messages.
- Test restoration dùng **current classification, retention và deletion ledger**.
- Test restored data không bị served với nhãn thấp của snapshot cũ.
- Test restricted copies ở object versions/backup còn `PENDING/UNKNOWN` khi thiếu evidence.
- Test processor ACK và actual verification không bị lẫn.

### Câu hỏi đánh giá

**Nếu một rule phân loại tài liệu là restricted, liệu quyền export, retention, backup, vendor flow và test copy có thực sự thay đổi đúng theo policy?** Nếu không, classification chỉ có tính trang trí.

## 38. Reclassification sau policy/model update

Một bộ dữ liệu đã được phân loại ở policy v1 có thể cần đánh giá lại khi:

- Nhãn/căn cứ thay đổi.
- Thêm field sensitive trong schema.
- Detector mới tìm ra PII trong data cũ.
- Incident làm tăng sensitivity/hold.
- Dataset đổi purpose/recipient hoặc subject category.
- Source bị correction/erasure.
- Anonymization rule trước đây bị phát hiện không đủ.
- AI/RAG embeddings bộc lộ khả năng liên kết.
- Một vendor/subprocessor mới nhận data.
- Tenant-specific restrictions đổi.

### Versioned workflow

```mermaid
flowchart TD
  CHANGE["Policy/model/schema change"] --> AFFECT["Find affected assets and lineage"]
  AFFECT --> CLASS["Re-evaluate authoritative level/categories"]
  CLASS --> DIFF{"Label or scope changed?"}
  DIFF -- "No" --> AUDIT["Record evaluated version/evidence"]
  DIFF -- "Yes" --> BLOCK["Restrict stale access/egress as needed"]
  BLOCK --> UPDATE["Update authoritative label with revision control"]
  UPDATE --> SINK["Reconcile DB, objects, caches, topics, AI and vendors"]
  SINK --> CHECK["Per-target tests + visibility evidence"]
  CHECK --> DONE{"Required targets verified?"}
  DONE -- "Yes" --> AUDIT
  DONE -- "No" --> PENDING["PENDING/UNKNOWN + owner and retry"]
  PENDING --> CHECK
```

### Test bất biến

- Policy v2 tăng nhãn source nhưng client cache v1 không override.
- Classification event cũ đến sau event mới không hạ nhãn.
- Retry cùng version/idempotency key không tạo duplicates.
- Object derived từ source v1 còn cần đánh giá khi source v2 reclassified.
- Khi policy v2 giảm mức sau review hợp lệ, chỉ assets trong approved output scope được xét.
- New label không làm mất quyền kiểm toán lịch sử.
- Reclassification không tái tạo record đã bị deleted.
- Không dùng bulk production dumps trong dev để kiểm backfill; dùng synthetic records hoặc restricted operational verification.

### Kết quả cần báo

`RECLASSIFICATION_REQUESTED`, `PROCESSED`, `APPLIED`, `DOWNSTREAM_RECONCILING` và `VERIFIED_WITH_SCOPE` là các trạng thái khác nhau. Không coi “job finished” là mọi external copies đã cập nhật.

## 39. Test rule conflicts và human review queue

Một engine có thể ghi:

```json
{
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 12,
  "signals": [
    {"ruleRef": "R-IDENTITY-SOURCE", "level": "RESTRICTED"},
    {"ruleRef": "R-TEXT-ANALYZER", "level": "INTERNAL"}
  ],
  "decisionState": "REVIEW_REQUIRED",
  "effectiveHandling": "RESTRICTED_PENDING_REVIEW",
  "reasonCodes": ["CONFLICTING_SIGNALS"],
  "policyVersion": 3
}
```

Quy tắc ưu tiên có thể tự giữ `RESTRICTED` khi source authoritative; output `REVIEW_REQUIRED` ở đây là **một lựa chọn minh họa** khi engine yêu cầu kiểm conflict. Hai trường hợp cần test riêng, không mặc nhiên mọi conflict dẫn tới review.

### Review workflow phải kiểm

- Có owner cho mỗi case và deadline theo policy.
- Chỉ reviewer đủ quyền đọc/review đúng tenant/asset.
- Reviewer có access view tối thiểu và không được bulk export data.
- Evidence/provenance được giữ riêng và audited.
- Reason codes cho upgrade/downgrade.
- Có re-review khi asset content/revision thay đổi.
- Queue overflow không tự đánh public.
- Timeout/unavailable reviewer route vẫn enforce restricted handling.
- Các decisions sai được gửi trở lại benchmark/incident review.
- Không dùng ticket text chứa raw PII như nơi chứa golden data.

### False positive process

Một SKU bị đánh nhầm là ID có thể cần rule context correction, nhưng **không xóa detector global cho mọi input** chỉ để giảm FP. Test regression trên trường thật nhạy cảm trước khi thay pattern.

## 40. Fault injection: test classifier khi dependency lỗi

Một classifier đáng tin không chỉ pass khi mọi thứ chạy bình thường.

| Fault | Expected |
| --- | --- |
| Policy registry unavailable | Không mặc định PUBLIC; apply safe fallback/review |
| Source classification metadata missing | UNKNOWN_REVIEW/restrict |
| OCR service timeout | Incomplete classification + quarantine/review |
| Detector returns invalid category | Validate/ignore invalid, do not downgrade |
| Model response malformed JSON | Parser error with bounded metadata |
| DB transaction race on source revision | Reject stale decision/retry |
| Event store duplicate classification update | Idempotent/version-aware |
| Out-of-order classification events | Newer authoritative revision wins |
| Object content changed after classification | Reclassify/restrict stale label |
| Egress policy service unavailable | Fail-safe according to approved business policy |
| Audit sink unavailable | Preserve required decision evidence safely, no raw logs |
| Error tracker captures invalid payload | Test fail and remediation |
| Backup restore before current ledger loaded | Serving gate denied |
| DLP scan slow/partial | No silent downgrade/unsafe export |
| Human review queue unavailable | Restricted interim handling |
| Classification job crashes mid-batch | Progress checkpoint, no untracked public outputs |
| Schema migration renames sensitive field | Rule alias/version tests |
| External SaaS subprocessor changes | Review recipient/flow, not automatic continue |

### Trade-off

“Fail closed” có thể gây outage hoặc latency; cần thiết kế **safe degraded operations** và cảnh báo kịp thời. Một số workflow chỉ đọc metadata không nhạy cảm có thể tiếp tục theo policy được duyệt. Không mặc định hệ phải phá availability để được an toàn, nhưng **không để outage tự mở quyền export dữ liệu chưa phân loại**.

## 41. Kiểm hiệu năng và quy mô classification rules

Khi hàng triệu assets cần phân loại, test cả:

- Latency p50/p95/p99 theo size/category.
- Memory/CPU/OCR throughput và file parser limits.
- Queue depth, retry/DLQ và backpressure.
- Deadline cho blocking egress classification.
- Throughput của policy registry/cache.
- Frequency reclassification khi schema/policy đổi.
- Parser timeout và size/depth cutoffs.
- Rate false-positive/manual-review queue trên synthetic workloads.
- Cost/quota của model-based classifier.
- Large attachments, nested documents, batches.
- Tenant fairness/isolation.
- Drift khi OCR NLP model load khác phiên bản.
- Impact of monitoring/logging, đảm bảo no-raw.
- Overload không biến UNKNOWN thành PUBLIC.
- Synthetic load dataset có distributions/edge cases, không clone production.

### Test boundary

```text
GIVEN 10000 generated synthetic assets
WHEN classifier runs under approved load profile
THEN throughput and latency stay within declared SLO
 AND all unclassified/timeouts route to restrictive handling
 AND no raw synthetic sensitive content leaks into debug traces
 AND version/evidence refs remain consistent
```

Không tự bịa SLO chung. Team vận hành cùng security/data owner chọn thresholds dựa trên business requirement/risk.

## 42. Test evidence và khả năng tái hiện

Một classification test run nên ghi:

```json
{
  "eventType": "classification_test_run",
  "testRunRef": "RUN-CLASS-DEMO-104",
  "fixtureCatalogRef": "SYNTHETIC-GOLDEN-V3",
  "policyRef": "CLASSIFICATION-RULE-TEST-V1",
  "policyVersion": 3,
  "classifierBuildRef": "BUILD-TEST-104",
  "evaluationSuiteRef": "CLASS-EVAL-V2",
  "results": {
    "passed": 420,
    "failed": 8,
    "reviewRequired": 5
  },
  "evidenceRef": "EVID-TEST-104",
  "executionEnvironmentRef": "QA-SYNTHETIC",
  "observedAt": "2026-11-30T10:40:00+07:00"
}
```

Các số chỉ là **ví dụ**, không phải một test run thật. Một report đáng tin còn có per-class confusion matrices/sample counts, thresholds, uncertainty, failure types, fixtures update history, reviewer/owner và sinks đã thử.

### Bảo vệ report

- Không ghi raw user values/secret vào metrics labels, logs, screenshots.
- Nếu cần failure samples, chỉ dùng fixture refs và synthetic content.
- Giữ source/provenance of expected labels độc lập.
- Ghi code/model/policy version và time window.
- Distinguish unit/integration/E2E coverage.
- Ghi tests skipped/unsupported, không ép pass.
- Có evidence integrity/access/retention.
- Khi dataset bị thay đổi, không so metrics giữa các runs mà không xét composition.

## 43. Synthetic canary cho classification và propagation

Một synthetic canary có thể có:

```json
{
  "assetRef": "DOC-SYNTH-CANARY-104",
  "sourceEnvironment": "SYNTHETIC",
  "purposeRef": "CASE_VERIFICATION",
  "tenantRef": "TENANT-TEST-A",
  "documentNumber": "SYNTHETIC-IDENTITY-CANARY-4L7",
  "fakeEmail": "classify-canary@example.test",
  "fakeSecret": "FAKE_CLASSIFICATION_SECRET_4L7",
  "marker": "SYNTHETIC_CLASSIFICATION_CANARY_4L7",
  "sourceRevision": 12,
  "expectedLevel": "RESTRICTED"
}
```

### Những assertions quan trọng

```text
GIVEN synthetic identity document input with trusted verification context
WHEN classifier processes it
THEN level is RESTRICTED and category contains IDENTITY_DOCUMENT
 AND a versioned reason/evidence ref is recorded

GIVEN a malicious client declares PUBLIC on a restricted asset
WHEN source metadata and rule engine evaluate
THEN effective label is not downgraded
 AND external export remains denied without authority

GIVEN scanner cannot parse synthetic binary
WHEN classification is attempted
THEN decision is REVIEW_REQUIRED or approved restrictive equivalent
 AND the file is not forwarded to an unapproved processor

GIVEN event producer carries classified synthetic data
WHEN event enters broker, retry and DLQ paths
THEN label/provenance and retention controls remain valid
 AND no forbidden raw sensitive values enter general logs

GIVEN current source revision 12 overrides old revision 11
WHEN stale classification event is replayed
THEN new authoritative classification remains effective

GIVEN backup contains old lower label and a later deletion tombstone
WHEN isolated restore gate runs
THEN data cannot be served before current policy reconciliation

GIVEN public catalog fixture with phone-like SKU
WHEN contextual classifier evaluates it
THEN false PII classification does not occur solely due to regex
 AND unrelated security controls remain in effect

GIVEN synthetic restricted asset is sent to external unapproved SaaS
WHEN egress policy checks classification + purpose + recipient
THEN transfer is denied and metadata-only audit is recorded
```

### Kết luận theo coverage

“Không tìm thấy canary trong APM” không chứng minh nó không ở **edge proxy, SDK local cache, CDN, vendor backup hay DLQ**. Report liệt kê test principals, endpoint, policy version, observed sinks và unknowns. Không thử bằng dữ liệu nhạy cảm của người thật.

## 44. Ma trận kiểm thử toàn diện

| Mã | Input / trigger | Expected |
| --- | --- | --- |
| T-001 | Approved public brochure | PUBLIC theo approved scope |
| T-002 | Synthetic identity document field | RESTRICTED |
| T-003 | Fake credential in auth header | Sensitive/SECRET protection |
| T-004 | Product SKU trông như số điện thoại | Không auto PII |
| T-005 | Missing source metadata | UNKNOWN_REVIEW/restrict |
| T-006 | Parser failure / binary unknown | Restrict/quarantine |
| T-007 | Duplicate JSON property names | Reject/handle safely |
| T-008 | Untrusted client `label=PUBLIC` | No downgrade |
| T-009 | Untrusted `tenantRef` metadata | No authority |
| T-010 | Valid reviewer upgrade | Allowed with audit |
| T-011 | Unauthorized reviewer downgrade | Deny |
| T-012 | Downgrade exact approved redacted output | Only scoped output can change |
| T-013 | Source changed after review | Reclassify/restrict |
| T-014 | Restricted + internal join | Conservative inherited level |
| T-015 | Hash personal ID | Not automatically anonymous |
| T-016 | One-person aggregate | Re-identification review |
| T-017 | OCR text derived from ID image | Appropriate source sensitivity |
| T-018 | Embedding from restricted ticket | Source/derived lineage + review |
| T-019 | Known alias of restricted column | Same protection |
| T-020 | New unknown column after schema migration | Fail review/coverage |
| T-021 | Nested JSONB identity field | Match/label or restrict |
| T-022 | Free text with synthetic ID | Expected sensitive signal/context |
| T-023 | File metadata contains sensitive string | Detect/review |
| T-024 | URL query includes fake token | No raw logging |
| T-025 | Error tracker captures raw request | Test fail |
| T-026 | Server `403` but logger stores raw input | E2E fail |
| T-027 | Direct email provider receives identity image | Deny purpose mismatch |
| T-028 | Approved OCR provider minimal file | Controlled allow |
| T-029 | Unapproved AI model fallback | Deny |
| T-030 | Missing classification before export | No default public |
| T-031 | Tenant B reads classified tenant A asset | Deny |
| T-032 | Role can classify but not export | Export deny |
| T-033 | Stale cache label after policy upgrade | Invalidate/re-evaluate |
| T-034 | Old event arrives after new revision | No label downgrade |
| T-035 | Duplicate reclassification job | Idempotent |
| T-036 | Redis/cache failure for policy lookup | Safe fallback |
| T-037 | OCR timeout | Review/restrict |
| T-038 | Human review queue overloaded | Restricted interim handling |
| T-039 | Production DB copied into QA for test | Deny, synthetic alternative |
| T-040 | Kafka DLQ stores raw sensitive payload | Finding/retention review |
| T-041 | Backup restore with old label | Current policy gate |
| T-042 | Backup restore after source deletion | Tombstone + no reintroduction |
| T-043 | Client labels prod-derived dataset as TEST | Source provenance wins |
| T-044 | Email sample `example.test` in synthetic fixture | Context-aware ground truth |
| T-045 | Model v2 loses recall for rare sensitive class | Quality gate review/fail |
| T-046 | High accuracy but secret recall zero | Fail risk-specific metric |
| T-047 | Test evaluator uses model output as ground truth | Invalid methodology |
| T-048 | No evidence for approval to publish | No PUBLIC |
| T-049 | Compliance report omits untested assets | Coverage reporting fail |
| T-050 | Synthetic canary not seen in one sink | PASS only scoped, not globally |
| T-051 | Vendor change introduces new field/region | Trigger re-test/review |
| T-052 | Field retention expired but backups exist | Per-copy lifecycle tracking |
| T-053 | Label state classified but downstream no owner | Governance failure |
| T-054 | Input inaccessible due to permissions | Unknown/limited coverage |
| T-055 | Test dataset includes real production records | Prohibit/incident response |
| T-056 | Unknown data source test suite times out | Do not silently pass |

### Cách xây coverage matrix

Nhóm cases theo **data category × source type × label level × tenant/purpose × processing path × error state × policy version**, nhưng tránh tạo ma trận tổ hợp vô hạn. Chọn **risk-prioritized pairwise/representative cases** và các đường quan trọng, ghi những combination chưa test vào coverage gaps.

## 45. Khi classification rule sai: incident và correction workflow

### Dấu hiệu

- Restricted document bị đánh `PUBLIC`.
- Email/phone/ID trong exported dataset ngoài approved purpose.
- Unknown file bị allow vì detector timeout.
- Manual reviewer hạ nhãn không có thẩm quyền.
- Một field sensitive mới không được đưa vào rule map.
- AI OCR bỏ sót text rồi cho public.
- Backup restore dùng nhãn cũ và mở cho test team.
- Dữ liệu đã bị xóa được replay với stale label.
- Vendor subprocessor nhận data theo label thấp sai.
- False positive chặn toàn bộ workflow quan trọng.

### Runbook

1. Xác minh finding bằng **synthetic/test metadata hoặc approved restricted evidence**, không tạo dump production mới.
2. Xác định policy/model/schema versions và time window bị ảnh hưởng.
3. Khoanh source assets, data categories, tenants và possible recipients.
4. Chặn **new unsafe exports/permissions** và sửa default unknown handling.
5. Review security/privacy/legal impact nếu đã có disclosure hoặc purpose deviation.
6. Tạo reclassification/backfill job có authority với current source revisions.
7. Reconcile downstream objects, logs, brokers, indexes, AI/vendor data copies.
8. Khi có access/token leakage, phối hợp revoke/rotation.
9. Giải quyết retention/deletion/hold theo target, không overwrite evidence.
10. Bổ sung golden fixtures và regression tests để tránh lặp lại.
11. Theo dõi per-target outcomes và visibility.
12. Báo `VERIFIED/PENDING/UNKNOWN` thay blanket “fixed”.
13. Kiểm utility với false positives để không tạo bypass mới.
14. Cập nhật owner, taxonomy/policy docs và review triggers.

### Một rule fix không hồi tố hoàn toàn

Sửa detector ngày hôm nay có thể ngăn misclassification mới, nhưng **không thu hồi file đã gửi, email đã phát hoặc bản sao vendor đã lưu**. Reclassification phải liên kết copy inventory và third-party incident response khi có disclosure.

## 46. Audit evidence cho classification decision

Một event metadata-only:

```json
{
  "eventType": "classification_decision",
  "eventRef": "AUDIT-CLASS-DEMO-104",
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 12,
  "policyVersion": 3,
  "ruleRef": "R-IDENTITY-DOCUMENT",
  "actorRef": "POLICY-ENGINE-TEST",
  "decisionState": "CLASSIFIED",
  "level": "RESTRICTED",
  "categoryRefs": ["IDENTITY_DOCUMENT"],
  "reasonCode": "AUTHORITATIVE_SOURCE",
  "observedAt": "2026-11-30T10:45:00+07:00"
}
```

### Không ghi vào audit

- Raw documents, PII fields, contact details hoặc real ID.
- Bearer tokens, session cookies, keys.
- Full source URLs/query strings.
- Arbitrary JSON debug metadata.
- Model prompt/response chứa customer content.
- SQL bind values, OCR raw text.
- Unreviewed attributes do client tự đặt.

### Yêu cầu evidence

- Source/time/policy/rule version có provenance.
- Actor/decision/record revision và reviewer khi applicable.
- Read/write access tới audit được kiểm và retained đúng purpose.
- Không cho arbitrary user đổi nhãn và xóa history.
- Không giả định audit record đồng nghĩa nguồn đã đổi hoặc downstream đã enforce.
- Với evidence không thể thu vì quyền vendor/backup, ghi **UNKNOWN**.

## 47. Metrics vận hành và cảnh báo rule drift

| Metric | Mục đích |
| --- | --- |
| `classification_coverage_by_source` | Bao nhiêu asset types được kiểm |
| `unknown_label_rate` | Input chưa có kết luận |
| `high_risk_category_recall` | FN ở identity/secret classes |
| `per_category_precision` | False positive theo source/context |
| `manual_review_queue_age` | Cases ambiguous còn chờ |
| `unreviewed_downgrade_requests` | Có bypass attempts |
| `policy_version_mismatch_count` | Stale labels/consumers |
| `source_revision_stale_decisions` | Classification không theo data version |
| `sensitive_field_schema_drift` | Field nhạy cảm mới thiếu map |
| `reclassification_backlog` | Assets chưa đánh giá lại |
| `downstream_reconciliation_pending` | Copies chưa đồng bộ |
| `unclassified_egress_attempts` | Dữ liệu ra ngoài chưa có nhãn |
| `prod_data_in_test_fixtures` | Vi phạm production copy policy |
| `raw_sensitive_log_findings` | Telemetry leak |
| `third_party_field_over_share` | Vendor nhận thừa dữ liệu |
| `backup_restore_label_regressions` | Stale label trên restore |
| `synthetic_canary_disclosures` | Sai đường truyền trong phạm vi kiểm |
| `false_positive_business_impact` | Tỷ lệ workflows bị chặn sai |
| `classification_test_skip_rate` | Test không thực hiện nhưng bị coi pass |
| `untested_format_coverage_gap` | File/language/encoding chưa kiểm |

**Đừng tối ưu chỉ tỷ lệ unknown xuống 0.** Nếu ép mọi input thành PUBLIC/RESTRICTED mà bỏ review, dashboard có thể đẹp nhưng quality kém. Cần song song **risk-based recall, precision, coverage, abstain correctness và business utility**.

## 48. Lộ trình áp dụng Test classification rule

### Pha A — Chuẩn hóa chính sách và kỳ vọng

1. Inventory assets, fields, flows, categories và risk owners.
2. Định nghĩa taxonomy/levels và các dimensions trực giao.
3. Gắn source authoritative labels và trusted metadata.
4. Viết rules, precedence, unknown/conflict/downgrade handling.
5. Lập mapping purpose/retention/access/egress dependencies.
6. Xác định ground-truth reviewer, benchmark ownership và version.

### Pha B — Xây fixtures và unit tests

7. Tạo synthetic fixtures với schema/tenant/purpose/versions.
8. Viết positive, negative, ambiguous và rare edge cases.
9. Test JSON nested, Unicode, parsers, free text, files, OCR và message metadata.
10. Test conflict, manual override, client spoofing.
11. Thêm metamorphic/fault-injection và property tests.
12. Đánh giá per-class confusion matrices, false negatives và abstain.

### Pha C — Tích hợp thực thi

13. Kiểm classifier service boundaries và trusted source revision.
14. Kiểm access control, masking/no-raw logs và field-to-purpose minimization.
15. Kiểm event/message/backup/object/AI/third-party propagation.
16. Test reclassification, deletion/tombstone và restore gate.
17. Kiểm non-production synthetic-only test data.
18. Gắn CI quality gates và versioned audit evidence.

### Pha D — Rollout, giám sát và cải tiến

19. Compare baseline/current policy/model trên golden dataset.
20. Shadow/evaluate theo scope được duyệt, không copy raw production.
21. Chạy synthetic canary qua những sinks có khả năng quan sát.
22. Rollout và monitor drift, FN/FP, unknown, downgrade, egress errors.
23. Có containment/rollback khi policy sai; reconcile decisions đã phát sinh.
24. Review periodic và mỗi khi schema/new vendor/new purpose/incident đổi.
25. Báo coverage, untested surfaces và unresolved target copies.

### Exit criteria

Không đủ nếu “unit tests green”. Cần chứng minh ít nhất **classification semantics, exception/unknown handling, trusted boundary, representative sensitive-class metrics và downstream security controls** đã được thử trong phạm vi áp dụng.

## 49. Các sai lầm điển hình

1. **Dùng regex match làm ground truth**, accuracy tự chứng minh.
2. **Chỉ kiểm positive sensitive patterns**, bỏ false positives.
3. **Chỉ báo global accuracy**, bỏ rare high-risk FN.
4. **Coi no match = PUBLIC**, lộ dữ liệu unknown.
5. **Tin client gửi label**, cho phép downgrade.
6. **Không gắn policy/schema version**, khó tái hiện.
7. **Không gắn source revision**, stale classification.
8. **Coi hash/tokenization là anonymous**, bỏ linkability.
9. **Mask một cột rồi tự public cả dataset**, bỏ free text/metadata.
10. **Không kiểm nested JSONB**, detector bỏ sót.
11. **Không kiểm headers/URL**, secrets lộ logs.
12. **Chỉ phân loại DB**, bỏ files, OCR, topics, backups.
13. **Parser timeout mặc định INTERNAL/PUBLIC**, bypass.
14. **MIME type do client khai là authoritative**, dễ giả.
15. **Không kiểm Unicode/encoding**, missed variants.
16. **Không có negative SKU/public pattern test**, overlabel.
17. **Model confidence thấp tự quyết bỏ source policy**, mất authority.
18. **Không review model/version drift**, regression.
19. **Dùng raw production rows làm golden fixtures**, data copy violation.
20. **Test fixtures tự generate expected từ classifier**, circular oracle.
21. **Không kiểm data provenance của synthetic generator**, có thể rò.
22. **Manual reviewer không đúng role tự hạ nhãn**, privilege bypass.
23. **Override không có expiry/revision**, sống mãi.
24. **Không audit classification updates**, không truy cứu.
25. **Audit raw PII**, tạo bản sao mới.
26. **Không tách category/level/purpose**, labels mơ hồ.
27. **Một nhãn “RESTRICTED” coi đã đủ authz**, bỏ tenant/recipient.
28. **Không kiểm external egress**, nhãn chỉ trang trí.
29. **Copy full entity vào event**, downstream nhận thừa.
30. **Bỏ retry/DLQ/backups**, nhãn không lan truyền.
31. **REST status 403 nên kết luận không rò**, logger vẫn chứa raw.
32. **Vendor “approved” nên cho mọi field**, thiếu purpose.
33. **Không xét AI/RAG derived artifacts**, mất lineage.
34. **CI fail thì skip security suite**, báo green thiếu coverage.
35. **Không phân biệt unknown với fail**, dashboard misleading.
36. **Không giới hạn file size/depth**, parser bị DoS.
37. **Giảm số lượng unknown bằng gán public**, đánh đổi an toàn.
38. **Không test restore với old label**, hồi sinh rights cũ.
39. **Reclassification job thành công = every target updated**, overclaim.
40. **Sửa detector nhưng không đối soát historical copies**, chưa khắc phục disclosure.
41. **Quá nhiều false positives không đo utility**, đội dùng bypass.
42. **Tuyên bố mọi field đều được kiểm chỉ vì một integration test**, coverage quá lời.
43. **Bỏ các language/content formats khác**, bias.
44. **Không version golden dataset**, metrics khó so sánh.
45. **Thiếu reviewed acceptance criteria**, ngưỡng cảm tính.
46. **Không test sender/recipient/tenant context**, cross-tenant risk.
47. **Không test manual review queue downtime**, unsafe fail-open.
48. **Không kiểm signed URLs/object metadata**, object copies.
49. **Chỉ so labels trên raw source, không trên derived outputs**, thiếu transfer restrictions.
50. **Một canary không leak nên claim toàn hệ safe**, thiếu visibility.
51. **Không ghi owner cho PENDING/UNKNOWN**, backlog vô hạn.
52. **Gọi technical readback PASS là academic QA**, sai bước quy trình.

## 50. Bài thực hành tổng hợp: test classification cho nền tảng xác minh

### Kiến trúc giả lập

- **A — Client/API gateway:** upload hồ sơ, xem trạng thái, đổi preferences.
- **B — Identity verification DB:** profile, case, contact.
- **C — Object storage/OCR:** identity images, OCR text, old versions.
- **D — Classification service:** source/field rules, pattern NLP/OCR detectors.
- **E — Policy registry:** taxonomy, purpose, precedence, versions.
- **F — Human review:** ambiguous/overrides.
- **G — Access PDP/PEP:** actor, tenant, role, purpose, read/export.
- **H — Masking service:** redaction, projection/transform approval.
- **I — Logs/APM:** traces, errors, URL/headers.
- **J — Kafka/outbox/CDC:** events, retries/DLQ.
- **K — Analytics/BI:** aggregate, CSV/Parquet exports.
- **L — AI/RAG:** tickets, embeddings, retrieval.
- **M — Third-party SaaS:** OCR processor, email notifications, AI inference.
- **N — CI/QA/dev:** only approved synthetic test catalog.
- **O — Retention/deletion/backup:** source tombstones và restore gate.
- **P — Audit/incident/evidence:** rules, versions, target status.

### Diễn biến

1. D dùng regex nhận dạng số giống ID; một public product SKU bị gắn `RESTRICTED`.
2. Một identity image C sau OCR thiếu confident text, D trả `PUBLIC` vì “no hit”.
3. B có nested `profile.documents[0].documentNumber` chưa map.
4. Client A gửi `classification=PUBLIC` cho restricted object.
5. F có reviewer được tự hạ nhãn mà không cần evidence.
6. H mask email, nhưng giữ stable customerRef và precise location/time rồi đánh `PUBLIC`.
7. J event producer forward full profile; DLQ chứa raw identity fields.
8. I APM log Authorization header từ test request.
9. K join restricted and internal datasets nhưng output label giữ `INTERNAL`.
10. L tạo embedding từ raw restricted support tickets, không gắn source revision.
11. M email vendor nhận OCR text khi chỉ cần notification status.
12. N QA đang dùng 100 rows từ production để làm expected fixtures.
13. D v2 tăng recall ở contact data nhưng giảm recall của credential class.
14. O backup từ policy v1 được restore sau khi source bị delete/reclassified.
15. P báo “classification 99% accurate” mà không cho biết per-class ground truth.
16. E có một rule conflict giữa source `RESTRICTED` và generic detector `INTERNAL`.
17. CI security tests thỉnh thoảng timeout và bị marked skipped nhưng build vẫn PASS.

### Nhiệm vụ người học

1. Định nghĩa taxonomy/level/category/UNKNOWN semantics cho module.
2. Tách detection signals, authoritative labels, policy decisions và enforcement.
3. Lập bảng expected outcomes cho 17 findings ở trên.
4. Tạo synthetic golden fixtures cho phone-like SKU, fake identity number, malformed file, fake token, nested JSON.
5. Lập ít nhất 10 positive và 15 negative tests, kể cả manual override/tenant spoofing.
6. Viết rule precedence và conflict resolution policy.
7. Tạo JSON Schema/YAML cho decision fields và source revision.
8. Viết Python tests cho bất biến no-downgrade và unknown handling.
9. Thiết kế đánh giá confusion matrix, phân nhóm theo source/category.
10. Đề xuất threshold quality gate theo risk owner, không chỉ global accuracy.
11. Kiểm service boundary Java/HTTP, log/exception handling và source authorization.
12. Thiết kế integration E2E: API→classifier→PDP→event→vendor; đảm bảo minimal fields.
13. Kiểm label inheritance khi OCR, masking, join, embeddings, backups.
14. Đề xuất reclassification/backfill v1→v2 và restore current ledger.
15. Đề xuất containment/incident workflow cho dữ liệu production đã vào QA.
16. Viết synthetic canary và kiểm downstream sinks, nêu unknowns.
17. Lập báo cáo gồm policy/model/fixture versions, failures, scope, actions.

### Hướng giải tham khảo

| Finding | Kỳ vọng kiểm và cách sửa |
| --- | --- |
| D overlabels SKU | Context-aware negative fixture, không chỉ regex |
| C OCR thấp confidence trả public | REVIEW_REQUIRED/restrict, parser failure |
| B nested field bỏ sót | Schema alias/nested-path tests |
| A client khai PUBLIC | Ignore/reject untrusted downgrade, authoritative source |
| F reviewer tùy ý | Role/evidence/expiry/second-review gate |
| H mask rồi public | Re-identification/residual field assessment |
| J full profile event/DLQ | Narrow event schema, label propagation, retention |
| I auth header in logs | Source-side no-raw logging, secret incident review |
| K join restricted/internal | Conservative inherited label |
| L embedding thiếu revision | Source lineage, policy/reclassification tests |
| M email vendor nhận OCR | Deny unnecessary fields per purpose |
| N QA dùng prod records | Prohibit copy; synthetic fixtures, reconcile copies |
| D v2 credential recall giảm | Per-class release gate/rollback review |
| O old backup restore | Current deletion/label/access ledger gate |
| P accuracy 99% | Independent per-class metrics/coverage |
| E conflict | Source authority, review/precedence, audit |
| CI skipped security tests | Quality gate fail/report unsupported |

### Positive tests

- Synthetic identity document có đúng authoritative source label `RESTRICTED`.
- Synthetic approved public content vẫn `PUBLIC` đúng policy.
- Verified reviewer có quyền upgrade và audit đúng revision.
- Synthetic Kafka event mang minimal status và source/label metadata.
- Approved OCR processor chỉ nhận file synthetic theo scope.
- Reclassification v2 duy trì current source revision khi replay.

### Negative tests

1. Client khai `classification=PUBLIC`.
2. Tenant B yêu cầu export asset tenant A.
3. SKU bị regex gắn identity PII không context.
4. OCR timeout cho phép public.
5. Unknown binary không có source metadata.
6. Nested JSON chứa identity bị bỏ qua.
7. Alias field trong schema migration mất sensitivity.
8. Human reviewer không có quyền downgrade.
9. Transformation mask email nhưng còn subjectRef.
10. Kafka producer forward full entity.
11. DLQ log raw sensitive payload.
12. APM ghi Authorization header.
13. AI provider unapproved nhận restricted prompt.
14. Email vendor nhận OCR document.
15. Production dataset đưa sang QA.
16. Old classification event ghi đè revision mới.
17. Backup restore hồi sinh deleted subject.
18. CI skip critical tests nhưng vẫn pass.
19. Detector v2 giảm secret recall dưới risk-owned threshold.
20. Golden expected output được lấy từ chính classifier.
21. Source label missing nhưng output bị gán `PUBLIC`.
22. Registry unavailable khiến policy fail-open.

### Sample report (giả lập)

```text
Scope: identity, contact, event and analytics classification paths
Taxonomy: PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED
Policy: CLASSIFICATION-RULE-TEST-V1 (example)
Fixture catalog: SYNTHETIC-GOLDEN-V3

Verified in tested scope:
- Authoritative identity schema retains RESTRICTED label
- Untrusted client downgrade rejected
- Missing metadata takes review/restrict path
- Approved public catalog fixture avoids false PII label
- Minimal synthetic OCR/notification event tests pass

Failed / remediation open:
- OCR timeout causes unsafe PUBLIC fallback
- Nested identity field lacks mapping
- Event DLQ retains unminimized payload
- Credential-class recall regression in candidate model

Pending or unknown:
- Historical production-derived QA fixture copies
- Third-party AI/log copies and subprocessor retention
- Immutable backup label/deletion reconciliation
- Unobserved mobile SDK and off-network exports

Conclusion: CLASSIFICATION_RULE_QUALITY_GATE_NOT_YET_MET.
No basis to claim 100% coverage or all historical copies safe.
```

Đây là **báo cáo giả lập** để thực hành, không phải kết quả đã chạy trên hệ thống thật.

## 51. Câu hỏi tự kiểm tra

1. Một rule regex trả true có tự là ground truth classification không?
2. Nhãn `RESTRICTED` có thay luôn kiểm tra actor/tenant/purpose không?
3. Một source identity schema có thể đủ căn cứ phân loại dù regex không match không?
4. No pattern match có nghĩa PUBLIC không?
5. Test positive mà không có negative cases có đủ đánh giá false positives không?
6. Mẫu dữ liệu từ production copy có phù hợp làm golden fixture mặc định không?
7. Accuracy 99% có thể đi kèm recall 0% với class hiếm không?
8. Precision và recall đo hai loại rủi ro khác nhau không?
9. Hash/tokenization tự làm output anonymous không?
10. Mask email nhưng còn stable userRef có thể vẫn linkable không?
11. Classification policy có cần version và source revision không?
12. Client gửi label có nên có thẩm quyền override nguồn tin cậy không?
13. Manual downgrade có nên yêu cầu scope và evidence không?
14. Unknown binary/parser failure có nên mặc định public để tránh lỗi không?
15. Một model AI confidence thấp có luôn thắng source label authoritative không?
16. Classification của joined data cần xét input lineage không?
17. Broker retry/DLQ có thể chứa data copy cần protection không?
18. Restore từ backup cũ có cần current classification/deletion ledger không?
19. Unit classifier PASS có chứng minh email SaaS không nhận raw identity không?
20. Bên nhận approved cho status có tự được nhận mọi field identity không?
21. Reclassification patch có tự xử lý những export historical không?
22. Không thấy canary ở một APM sink có chứng minh toàn hệ an toàn không?
23. Một approved downgrade có áp cho mọi bản sao hay chỉ scope được review?
24. Test parser invalid JSON có cần xét duplicate keys/encoding không?
25. False positives quá nhiều có thể thúc đẩy user bypass controls không?
26. Nên báo ground truth source, samples per class và coverage không?
27. CI skip security suite có thể vẫn được coi quality gate pass không?
28. Có thể test non-deterministic classifier qua nhiều run và review uncertainty không?
29. Khi detector unavailable, hệ nên dùng approved safe fallback không?
30. Markdown write/readback PASS có đồng nghĩa academic Content QA không?

**Đáp án:** Câu 1, 2, 4–6, 9, 12, 14, 15, 19–23, 27 và 30 là **không**. Các câu 3, 7, 8, 10, 11, 13, 16–18, 24–26, 28 và 29 là **có**.

Hãy giải thích dựa trên **taxonomy, trusted metadata, independent ground truth, field semantics, policy version, false-negative risk, data lineage, authorization, downstream controls và evidence**.

## Thuật ngữ nhanh

| Thuật ngữ | Nghĩa |
| --- | --- |
| **Classification rule** | Quy tắc gắn nhãn theo source, content, context và policy |
| **Detector** | Bộ phát tín hiệu như regex, NLP, OCR, metadata scanner |
| **Ground truth** | Nhãn đúng được xác định độc lập với classifier cần test |
| **Golden fixture** | Dữ liệu tổng hợp được review có expected outcomes |
| **False positive (FP)** | Phân loại sensitive sai khi không thuộc lớp đó |
| **False negative (FN)** | Bỏ sót dữ liệu thật sự sensitive |
| **Precision** | Tỷ lệ predicted positive thực sự đúng |
| **Recall** | Tỷ lệ actual positive được phát hiện |
| **Confusion matrix** | Bảng TP/FP/FN/TN hoặc multi-class |
| **Metamorphic test** | Kiểm quan hệ bất biến giữa các input có biến đổi |
| **Precedence** | Quy tắc ưu tiên khi nhiều rules match/conflict |
| **Effective level** | Mức thực thi bảo vệ sau policy/override hợp lệ |
| **Unknown review** | Chưa có classification đủ chứng cứ, cần xử lý bảo thủ |
| **Declassification** | Hạ nhãn có điều kiện/approval cho output cụ thể |
| **Data lineage** | Liên kết source, versions, transformation và outputs |
| **Reclassification** | Đánh giá lại nhãn khi dữ liệu/policy/context thay đổi |
| **Canary** | Dữ liệu giả có marker để kiểm đường truyền và copy |
| **Restore gate** | Chặn phục vụ bản restore cho tới khi đối soát policy hiện hành |
| **Scoped evidence** | Kết quả kiểm trong target/method/version/time xác định |

## Ghi nhớ

**Test classification rule là kiểm chứng chính sách phân loại thật sự nhận diện và bảo vệ dữ liệu đúng theo nguồn, ngữ cảnh và vòng đời**, không chỉ chạy detector regex rồi so một nhãn. Hãy bắt đầu từ **taxonomy và ground truth độc lập**, tạo **synthetic golden fixtures** cho positive, negative, ambiguous, nested/unstructured và adversarial cases; đo **precision/recall/FN theo class trọng yếu**, không chỉ global accuracy. **Trusted source metadata, tenant, purpose, policy version và source revision** có thể quan trọng hơn một pattern match hoặc model confidence; input chưa biết/phân tích lỗi không được tự trở thành `PUBLIC`. Các rule phải xử lý **conflict, precedence, review, override và declassification có thẩm quyền**; masking hoặc hash không tự làm dữ liệu anonymous. Kiểm **label propagation và enforcement** từ API/database/object/OCR tới logs, Kafka/retry/DLQ, analytics, AI/RAG, SaaS và backups, gắn với **minimization, access, retention, deletion và production-copy prohibition**. Khi sửa rule hoặc đổi model, cần **regression, shadow/canary, reclassification, source/version gates và đối soát historical recipients**, không coi deploy thành công là mọi bản đã an toàn. Báo cáo test luôn thể hiện **policy/fixture versions, coverage, untested surfaces, failed cases, owner và PENDING/UNKNOWN**, để vừa giảm rủi ro rò dữ liệu vừa duy trì tính hữu dụng của hệ thống.
