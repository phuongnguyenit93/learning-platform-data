# Thiết kế điều kiện bắt buộc vượt lên trên điểm trung bình

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **điểm chất lượng tổng hợp cao** không đủ để cho phép sử dụng hoặc công bố dữ liệu nếu **điều kiện bắt buộc** (mandatory gate, hard gate) bị vi phạm.
2. Phân biệt **điểm theo chiều chất lượng**, **điểm có trọng số**, **ngưỡng điểm tối thiểu**, **quy tắc bắt buộc**, **độ bao phủ phép kiểm** và **quyết định cho phép phát hành**.
3. Thiết kế cơ chế kết luận tách bạch **BLOCKED**, **INDETERMINATE/NOT_READY**, **BELOW_SCORE_FLOOR** và **ELIGIBLE_TO_PUBLISH**; xử lý đúng `NOT_APPLICABLE` có căn cứ thay vì giả định phép kiểm thiếu kết quả là đạt.
4. Xây dựng hợp đồng cho từng gate: **đơn vị và phạm vi đo, mẫu số, phép so sánh, ngưỡng, mức độ nghiêm trọng, hiệu lực, điều kiện áp dụng, nguồn tham chiếu, bằng chứng, chủ sở hữu và chính sách ngoại lệ**.
5. Áp dụng gate ở **cấp trường, bản ghi, kỳ dữ liệu, tập dữ liệu và data product**; hiểu sự khác nhau giữa lỗi chắc chắn ở một bản ghi và ước lượng lỗi trên toàn tập qua lấy mẫu.
6. Thực hành **PostgreSQL** tính điểm trung bình có trọng số, phát hiện cấu hình điểm thiếu/hỏng, kiểm tra danh mục gate kỳ vọng và quyết định phát hành với thứ tự ưu tiên rõ ràng.
7. Thực hành **Java 17+** xây bộ quyết định bất biến trên các bản đánh giá có phiên bản, có bằng chứng và không thể dùng điểm số che một gate thất bại.
8. Xây dựng chỉ số và quy trình giám sát, cách ly, xử lý ngoại lệ, phát hành lại và kiểm thử chống tình trạng **“điểm đẹp nhưng dữ liệu nguy hiểm”**.

**Bối cảnh:** Bài thuộc chương **Chấm điểm chất lượng** trong module **DATA_QUALITY**. Module đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline, kiểm soát chất lượng bằng **SQL/Java**. Bài này tập trung vào **quyền ưu tiên của điều kiện bắt buộc so với điểm trung bình**, chứ không xem một điểm số duy nhất là giấy phép sử dụng dữ liệu.

**Nguyên tắc cốt lõi:** **Điểm có trọng số mô tả mức chất lượng tổng thể theo mô hình chấm; gate bắt buộc quyết định điều kiện tối thiểu được phép sử dụng cho một mục đích cụ thể.** Một vi phạm quan trọng không thể được “bù” bởi hàng triệu trường khác đúng.

## 1. Tình huống mở đầu: 98,47/100 nhưng vẫn phải chặn

Hệ thống tài chính chuẩn bị công bố một snapshot `payments-2026-12-09-v2`. Sáu chiều chất lượng được chấm như sau (dữ liệu **minh họa**):

| Chiều chất lượng | Điểm `S_d` (0–100) | Trọng số `w_d` | Đóng góp vào điểm |
| --- | ---: | ---: | ---: |
| Completeness — đầy đủ | 99,0 | 0,20 | 19,80 |
| Validity — hợp lệ | 100,0 | 0,20 | 20,00 |
| Accuracy — chính xác | 97,0 | 0,20 | 19,40 |
| Consistency — nhất quán | 98,0 | 0,15 | 14,70 |
| Uniqueness — duy nhất | 99,8 | 0,15 | 14,97 |
| Timeliness — kịp thời | 96,0 | 0,10 | 9,60 |
| **Tổng** |  | **1,00** | **98,47** |

\[
S_{\mathrm{weighted}}=
\sum_{d=1}^{6} w_d S_d
=98{,}47/100.
\]

Theo chính sách phân phối snapshot thanh toán, có hai gate:

| Gate bắt buộc | Ngưỡng | Quan sát trên snapshot | Kết luận |
| --- | --- | --- | --- |
| `PAYMENT_ID_NO_DUPLICATES` | Số khóa giao dịch trùng tại grain đã định nghĩa **bằng 0** | Có **1 nhóm trùng** chưa giải quyết | **FAIL** |
| `LEDGER_BALANCE_RECONCILED` | Chênh lệch đã chuẩn hóa theo đơn vị tiền tệ **bằng 0**, khi hai nguồn đã chốt | Đã đối soát, chênh lệch 0 | PASS |

**Điểm tổng là 98,47, nhưng quyết định phải là `BLOCKED_MANDATORY_GATE`.** Một giao dịch thanh toán bị nhân đôi có thể tạo rủi ro đối soát hoặc tính tiền sai; `99,8` điểm uniqueness tổng thể **không hủy bỏ** một yêu cầu `0` lỗi trùng ở một khóa trọng yếu.

Nếu gate đối soát ledger chưa thể chạy vì ledger kỳ đó chưa đóng sổ, kết luận phù hợp là **`INDETERMINATE`/`NOT_READY`**, **không** phải PASS với `0` chênh lệch. Nếu đồng thời một gate đã FAIL và một gate khác PENDING, hệ thống phải **giữ lý do FAIL và PENDING**, đồng thời ưu tiên **không được phát hành**.

### 1.1. Vì sao tổng điểm cao che lỗi nghiêm trọng?

Vì phép lấy trung bình **có tính bù trừ**:

```text
10.000 bản ghi, 20 thuộc tính/bản ghi
199.999 ô dữ liệu đúng, 1 ô sai
Điểm cell-level tổng = 199.999 / 200.000 = 99,9995%
```

Nếu ô sai duy nhất là **số tài khoản nhận tiền**, việc có 199.999 ô khác đúng **không chứng minh giao dịch an toàn**. Điểm tổng làm mất thông tin về **vị trí và hậu quả của lỗi**.

**Ngược lại**, score thấp không tự là lý do cấm toàn bộ khi các gate đều PASS: một data product dùng cho **khám phá**, có hợp đồng chấp nhận điểm thấp hơn và công bố hạn chế, có thể được sử dụng có điều kiện. Mục đích sử dụng và policy quyết định ngưỡng; không có số `95` hay `99` áp dụng cho mọi hệ thống.

### 1.2. Bốn câu hỏi khác nhau

| Câu hỏi | Cơ chế trả lời |
| --- | --- |
| Dữ liệu **tốt đến mức nào** theo những chiều được chấm? | Điểm `S_d`, trọng số, phân bố và bằng chứng |
| Có vi phạm điều kiện **không được phép vượt qua** không? | Hard gates với threshold/scope rõ |
| Đã **kiểm tra đủ** để kết luận chưa? | Evidence completeness, expected gate coverage, `PENDING/ERROR` |
| Dữ liệu có **được phép phát hành cho mục đích này** không? | Policy phát hành áp gate + điểm sàn + phê duyệt/điều kiện |

Một dashboard tốt không dùng một ô `score=98,47%` để trả lời cả bốn câu hỏi.

## 2. Phân biệt điểm tổng, ngưỡng và điều kiện bắt buộc

| Khái niệm | Đơn vị | Có thể bù trừ? | Ví dụ |
| --- | --- | --- | --- |
| `dimension_score` | 0–100 theo chiều | Có thể tổng hợp cùng chiều theo rule | Completeness 99% |
| `weighted_composite_score` | 0–100 trên bộ chiều và trọng số | **Có**; chính vì vậy cần gate | 98,47/100 |
| `score_floor` | Điểm tối thiểu theo policy | Không phải gate dữ liệu cụ thể, nhưng có thể là điều kiện phát hành riêng | Phải ≥95/100 |
| `mandatory_rule` | PASS/FAIL/INDETERMINATE và evidence | **Không**; FAIL không được bù bởi điểm | `duplicate_group_count = 0` |
| `evaluation_coverage` | Tỷ lệ các phép kiểm cần chạy đã kết luận | Không thể giả định missing là PASS | 9/10 gate đã đo |
| `release_decision` | Trạng thái kiểm soát data product | **Tổ hợp logic có thứ tự** | BLOCKED / NOT_READY / ELIGIBLE |

Một chiều như uniqueness có thể chứa cả:

- **Chỉ số mềm:** tỷ lệ trùng so với toàn tập để theo dõi và ưu tiên cải thiện.
- **Điều kiện cứng:** “Không tồn tại **bất cứ** `transaction_id` được xác nhận nào có hai giao dịch hiệu lực theo grain nghiệp vụ trong snapshot kế toán.”

Hai cơ chế có **phạm vi, ý nghĩa, mẫu số và hậu quả** khác nhau, dù đều thuộc “uniqueness”.

### 2.1. Scoring là phép tóm tắt; hard gate là ràng buộc

\[
S=\sum_d w_dS_d,\qquad w_d\ge0,\quad \sum_d w_d=1.
\]

Gate `g`:

\[
g(\text{snapshot},\text{policy},\text{as-of})
\in \{\mathrm{PASS},\mathrm{FAIL},
\mathrm{INDETERMINATE},\mathrm{NOT\_APPLICABLE}\}.
\]

Một chính sách phát hành tối giản:

\[
\mathrm{Eligible} \iff
(\text{snapshot/rule/evidence đã chốt})
\land(\forall g\in G_{\mathrm{applicable}},\,g=\mathrm{PASS})
\land(S\ge S_{\min})
\land(\text{approval đủ điều kiện}).
\]

**Quan trọng:** `G_{\mathrm{applicable}}` phải được suy từ **danh mục gate kỳ vọng có hiệu lực**. Không lấy “các gate đã trả về dòng kết quả” làm danh mục, vì lúc đó một gate bị timeout hoặc chưa cấu hình có thể **biến mất khỏi mẫu số**.

### 2.2. Score không được dùng làm bằng chứng cho gate

Sai:

```text
if composite_score >= 95:
    publish()
else:
    investigate()
```

Đúng về mặt tư duy:

```text
assure source manifest and expected gates are final
evaluate mandatory rules with evidence
if any mandatory rule FAIL:
    block and explain
else if any required evaluation missing/unknown:
    not_ready and explain
else if composite score invalid or missing:
    not_ready and explain
else if score below approved floor:
    below_score_floor
else if approval/process checks missing:
    not_ready
else:
    eligible_for_publication (not yet published)
```

`ELIGIBLE_FOR_PUBLICATION` chỉ là **đủ điều kiện** theo bộ kiểm; thao tác thực sự phát hành có thể cần transaction, approval và quyền hạn riêng.

## 3. Trước khi viết gate: xác định data product và đơn vị chịu rủi ro

Một gate bắt buộc phải gắn với **mục đích sử dụng**, không phải tên cột chung chung. Ví dụ:

| Data product | Grain | Rủi ro ưu tiên | Ví dụ gate |
| --- | --- | --- | --- |
| Payment ledger | Một giao dịch tài chính hiệu lực | Tính tiền sai, ghi sổ sai | `NO_DUPLICATE_POSTINGS`, đối soát ledger |
| Danh bạ marketing | Một liên hệ được phép sử dụng | Gửi sai người, quyền riêng tư | `CONSENT_PRESENT`, không liên hệ khi bị từ chối |
| Báo cáo thử nghiệm | Một sự kiện đo lường | So sánh bị sai lệch | `GROUP_ASSIGNMENT_VALID`, có khung đầy đủ |
| Dữ liệu vận hành thời gian thực | Sự kiện theo cửa sổ | Kết quả quá cũ để ra quyết định | `FRESHNESS_WITHIN_SLA`, kỳ dữ liệu chưa thiếu |
| Bảng tổng hợp tài khoản | Một tài khoản ở cutoff | Sai số dư, join nhầm | `REFERENTIAL_INTEGRITY`, `BALANCE_RECONCILED` |
| Feature dùng huấn luyện | Một feature row tại event/as-of | Leakage và drift | `NO_FUTURE_FEATURES`, snapshot tái hiện được |

**Một dữ liệu có thể dùng được cho phân tích tổng quan nhưng không đủ an toàn cho quyết toán.** Vì thế cần `data_product_id`, `purpose`, `consumer/risk_tier` và `policy_version`. Một “global quality score” không thể thay mọi quyết định sử dụng.

### 3.1. Phân biệt cấp áp dụng

| Cấp | Đơn vị kiểm tra | Minh họa |
| --- | --- | --- |
| Field | Một field của một record version | `account_id IS NOT NULL` |
| Record | Một bản ghi nghiệp vụ | `quantity × price - discount = amount` |
| Key group | Một khóa nghiệp vụ trong namespace | Không có hai bản hiệu lực cùng transaction ID |
| Batch/partition | Một lô và kỳ | Tổng input/output đối soát |
| Dataset snapshot | Tập dữ liệu cố định tại cutoff | Mọi kỳ bắt buộc đã tới, tất cả gate đạt |
| Data product/release | Một phiên bản được công bố | Bộ snapshot phụ thuộc đều đạt, có approvals |

Nếu chỉ phát hiện **10 record không đạt** và cách ly đúng 10 record, có thể **công bố phần còn lại** khi hợp đồng cho phép, nhưng phải có quyết định/lineage cho từng vùng và **không âm thầm bỏ bản ghi lỗi khỏi mẫu số tổng thể**. Đối với đối soát tổng tiền, một record lỗi có thể làm **cả batch không thể phát hành**.

### 3.2. Grain và namespace là điều kiện tối thiểu

Ví dụ “duplicate count = 0” vô nghĩa nếu không xác định:

- `transaction_id` duy nhất **trong merchant**, **tenant**, **hệ thống nguồn**, hay toàn công ty?
- Các `retries` có là giao dịch mới không?
- `status=REVERSED` có tính vào số giao dịch hiệu lực không?
- Hai bản cập nhật cùng `transaction_id` qua thời gian là **history hợp lệ** hay trùng?
- Kiểm tra toàn snapshot hay chỉ 10.000 dòng đã load thành công?

Gate sai grain có thể tạo hàng loạt false FAIL hoặc bỏ lọt duplicate thực sự. Điều kiện cứng **phải có định nghĩa chính xác hơn** một tên metric.

## 4. Những nhóm điều kiện bắt buộc thường gặp

Không phải mọi metric DATA_QUALITY đều cần biến thành hard gate. Chọn gate dựa trên **mức độ tổn hại nếu thất bại** và khả năng xác minh rule.

| Nhóm | Gate minh họa | Quan sát và phạm vi | Rủi ro nếu chỉ dùng điểm trung bình |
| --- | --- | --- | --- |
| Đầy đủ trọng yếu | `CRITICAL_ACCOUNT_ID_NON_NULL` | `null_count=0` trên payment rows bắt buộc | Một thanh toán không có tài khoản đích |
| Hợp lệ | `APPROVED_CURRENCY_CODES` | Số mã tiền tệ nằm ngoài danh mục hiệu lực =0 | Đơn vị tiền tệ không xác định |
| Chính xác | `SOURCE_AMOUNT_RECONCILED` | Chênh lệch so nguồn có thẩm quyền trong tolerance được duyệt | Số tiền sai, dù 99% field khớp |
| Nhất quán | `DEBIT_CREDIT_BALANCED` | Mỗi batch có balance delta =0 theo đơn vị | Lệch ghi sổ |
| Duy nhất | `POSTING_KEY_UNIQUE` | Số nhóm duplicate active posting =0 | Đếm hai lần giao dịch |
| Kịp thời | `NO_MISSING_CRITICAL_PERIOD` | Các kỳ expected phải có bản finalized trước deadline | Báo cáo dựa trên kỳ chưa đủ |
| Tham chiếu | `ALL_ACTIVE_FK_RESOLVED` | Orphan FK ở tập cần đối soát =0 | Join mất giao dịch |
| Nguồn/bằng chứng | `REQUIRED_SOURCE_FINALIZED` | Manifest và nguồn chuẩn kỳ đã chốt | Kiểm trên tập dữ liệu thiếu |
| Bảo mật/ngữ nghĩa | `CONSENT_ENFORCED` | Không bản ghi bị cấm xử lý vào output | Rò dữ liệu hoặc dùng sai quyền |
| Quy trình | `APPROVED_POLICY_VERSION` | Policy/owner có hiệu lực, không bị revoke | Dùng điều kiện cũ để tự tuyên bố PASS |

**Đặc biệt với nguồn chuẩn:** Nếu nguồn ledger chưa sẵn sàng, không tự thay `NULL` bằng `0` và nói gate chênh lệch bằng 0. Outcome là **`REFERENCE_NOT_READY`** thuộc họ chưa đủ căn cứ.

### 4.1. Gate tuyệt đối và gate theo tỷ lệ

Ví dụ tuyệt đối:

```text
G1: active_duplicate_posting_groups = 0
G2: ledger_balance_delta_minor = 0
G3: mandatory_fraud_hold_rows_published = 0
```

Ví dụ theo tỷ lệ:

```text
G4: verified_customer_contact_coverage >= 99.9%
G5: critical_partition_arrived_within_sla >= 100%
```

Gate theo tỷ lệ vẫn là **hard gate** nếu chính sách không cho công bố dưới ngưỡng. Tuy nhiên, phải nêu:

- **Mẫu số:** tất cả đối tượng đủ điều kiện hay chỉ đã đánh giá?
- **Mức độ chắc chắn:** tính toàn tập hay ước lượng theo mẫu?
- **So sánh chính xác:** `>=99.9` khác `>99.9`; tỷ lệ có làm tròn trước khi so không?
- **Đơn vị:** phần trăm, tỷ phần [0,1], số lượng hay tiền tệ minor units?
- **Xử lý tập rỗng:** expected=0 hợp lệ, nguồn chưa tới hay chưa biết mẫu số?

Không dùng `0.999` và `99.9` thay nhau nếu không định nghĩa đơn vị.

### 4.2. Gate “0 lỗi” từ mẫu không tương đương “0 lỗi” toàn tập

Nếu chỉ chọn ngẫu nhiên 100 record và không thấy duplicate, điều đó **không chứng minh** `duplicate_count_total=0`. Một gate tuyệt đối yêu cầu **không có bản trùng toàn snapshot** phải được kiểm bằng cơ chế có **coverage đầy đủ**, constraint/registry đúng grain, hoặc một quy trình xác minh có khả năng đáp ứng tuyên bố đó.

Mẫu rất hữu ích để **giám sát rủi ro và chẩn đoán**; nhưng muốn dùng một ngưỡng thống kê làm hard gate, phải có hợp đồng rõ về **ước lượng, khoảng bất định, độ tin cậy, xử lý thiếu sample và chấp nhận rủi ro**. Không tự thay đổi ý nghĩa gate từ “0 lỗi” sang “mẫu không thấy lỗi”.

## 5. Hệ trạng thái: FAIL, chưa biết và không áp dụng

Một trong những lỗi nguy hiểm nhất là hệ thống chỉ hỗ trợ hai giá trị:

```text
pass = true / false
```

Trong thực tế, ít nhất cần phân biệt:

| Outcome phép kiểm | Điều kiện | Ảnh hưởng tới quyết định |
| --- | --- | --- |
| `PASS` | Đã chạy đúng rule/scope, có bằng chứng đầy đủ, đạt ngưỡng | Đáp ứng gate đó |
| `FAIL` | Đã chạy và có bằng chứng vi phạm ngưỡng | **Chặn phát hành** theo gate bắt buộc |
| `NOT_EVALUATED` | Chưa chạy/chưa có kết quả | **Chưa đủ điều kiện kết luận** |
| `EVALUATION_ERROR` | Job/SQL/Java lỗi, không có đánh giá đáng tin | **Chưa đủ điều kiện kết luận** |
| `REFERENCE_NOT_READY` | Manifest/danh mục nguồn chuẩn chưa có | **Chưa đủ điều kiện kết luận** |
| `INCOMPLETE_EVIDENCE` | Có kết quả nhưng thiếu coverage/source refs | **Chưa đủ điều kiện kết luận** |
| `NOT_APPLICABLE` | Đã chứng minh gate không thuộc scope, có reason/version | Không tính vào tập applicable; cần audit |
| `CONFLICTING_RESULTS` | Các attempt/revision hiệu lực có kết quả mâu thuẫn | **Chưa đủ điều kiện kết luận**, chặn release |

**`NOT_APPLICABLE` không phải “không thấy record lỗi” hay “chưa chạy được”.** Nó là một quyết định **phạm vi áp dụng** có căn cứ, ví dụ kiểm tra COD không áp dụng cho data product chỉ có giao dịch chuyển khoản đã được xác nhận theo contract.

### 5.1. Thứ tự ưu tiên khi kết luận release

Một chính sách rõ ràng có thể sử dụng:

1. **Có ít nhất một mandatory gate `FAIL`:** `BLOCKED_MANDATORY`; vẫn công bố các gate chưa đánh giá để người vận hành thấy mọi vấn đề.
2. **Không FAIL nhưng có gate bắt buộc chưa đánh giá, lỗi, thiếu bằng chứng, chưa có phạm vi hợp lệ:** `INDETERMINATE`.
3. **Có kết quả PASS nhưng run/snapshot/manifest/policy chưa chốt hoặc score cấu hình hỏng:** `INDETERMINATE`.
4. **Tất cả gate applicable PASS và cấu hình hợp lệ nhưng điểm dưới score floor:** `BELOW_SCORE_FLOOR` theo policy, không phải lỗi một gate cụ thể.
5. **Tất cả điều kiện đạt và approval cần thiết đầy đủ:** `ELIGIBLE_TO_PUBLISH`.
6. **Hệ thống publish thực sự** chuyển sang `PUBLISHED` bằng một bước kiểm soát riêng, không phải do hàm tính điểm tự chuyển.

**Ưu tiên FAIL trước UNKNOWN** nhằm phản ánh rằng đã có bằng chứng chặn phát hành, nhưng `INDETERMINATE` vẫn phải được ghi thêm. Ngược lại, `PENDING` **không bao giờ được coi là PASS** chỉ vì `score` cao.

### 5.2. Bảng quyết định minh họa

| Gate bắt buộc trong scope | Điểm | Snapshot/policy | Kết luận |
| --- | --- | --- | --- |
| Tất cả PASS | 98,47 ≥ 95 | Đã chốt | `ELIGIBLE_TO_PUBLISH` |
| Một FAIL, các gate khác PASS | 98,47 | Đã chốt | `BLOCKED_MANDATORY` |
| Một FAIL và một `EVALUATION_ERROR` | 98,47 | Đã chốt | `BLOCKED_MANDATORY` **và** ghi pending/error |
| Không FAIL, một `NOT_EVALUATED` | 99,90 | Đã chốt | `INDETERMINATE` |
| Không FAIL, một `NOT_APPLICABLE` có bằng chứng, các applicable PASS | 98,47 | Đã chốt | Có thể `ELIGIBLE_TO_PUBLISH` |
| Không FAIL, một `NOT_APPLICABLE` nhưng không chứng minh scope | 98,47 | Đã chốt | `INDETERMINATE` |
| Tất cả PASS | 93,00 dưới floor 95 | Đã chốt | `BELOW_SCORE_FLOOR` |
| Tất cả PASS | Không tính được | Đã chốt | `INDETERMINATE` |
| Tất cả PASS | 99,00 | Snapshot `RUNNING` | `INDETERMINATE` |

**Không được dùng `COALESCE(failed_count,0)` để biến thiếu kết quả thành không có lỗi.** Phải phân biệt **số 0 đã đo trên phạm vi đầy đủ** và **không có số đo**.

## 6. Thiết kế hợp đồng gate bắt buộc

Một gate đủ điều kiện vận hành cần thể hiện:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| `gate_id` / `rule_id` | Điều kiện nào? | `DQ.PAYMENT.NO_DUPLICATE_POSTINGS` |
| `rule_version` | Logic kiểm tra phiên bản nào? | `2.1.0` |
| `policy_version` | Bộ điều kiện phát hành nào áp dụng? | `FINANCE_RELEASE_V4` |
| `scope` / `entity_grain` | Kiểm ở đâu, trên grain gì? | `ledger_snapshot`, active posting key |
| `applies_when` | Khi nào gate cần chạy? | Finance postings với `state=ACTIVE` |
| `metric_definition` | Giá trị đo là gì? | Số **nhóm** posting key có hơn 1 bản hiệu lực |
| `denominator` | Tỷ lệ dựa trên tập nào (nếu có)? | Tất cả active posting trong manifest |
| `comparison` / `threshold` | Phép so với giới hạn? | `EQ 0`, đơn vị group count |
| `evaluation_mode` | Full census, constraint hay sample? | Full snapshot, không chỉ sample |
| `evidence_requirement` | Cần bằng chứng gì? | Snapshot IDs, duplicate key refs, SQL version |
| `dependencies` | Cần nguồn nào đã chốt? | Ledger, accounting cutoff, mapping currency |
| `valid_from` / `as_of` | Rule và dữ liệu có hiệu lực lúc nào? | `[start,end)` và cutoff |
| `severity` / `risk_owner` | Ai chịu trách nhiệm nếu FAIL? | P0, finance data owner |
| `exception_policy` | Có loại ngoại lệ nào được phép? | Không waiver, hoặc waiver có giới hạn/approval |
| `remediation` | Hệ thống xử lý thế nào? | Block, quarantine, replay với snapshot mới |

Ví dụ cấu hình **minh họa**, không phải schema bắt buộc của một thư viện:

```yaml
policy_id: FINANCE_PAYMENT_RELEASE
policy_version: "4.0.0"
data_product: payment_ledger
snapshot_state_required: FINALIZED
manifest_state_required: FINALIZED
score:
  scale: PERCENT_0_TO_100
  minimum_weighted_score: "95.00"
  required_dimensions:
    completeness: "0.20"
    validity: "0.20"
    accuracy: "0.20"
    consistency: "0.15"
    uniqueness: "0.15"
    timeliness: "0.10"
mandatory_gates:
  - gate_id: DQ.PAYMENT.NO_DUPLICATE_POSTINGS
    rule_version: "2.1.0"
    scope: ACTIVE_POSTINGS_PER_LEDGER_SNAPSHOT
    evaluation_mode: FULL_CENSUS
    metric: duplicate_group_count
    comparator: EQ
    threshold: "0"
    unit: GROUP_COUNT
    on_missing_evidence: INDETERMINATE
    waiver_allowed: false
  - gate_id: DQ.PAYMENT.LEDGER_BALANCE_RECONCILED
    rule_version: "1.4.0"
    scope: FINALIZED_LEDGER_BY_CURRENCY
    evaluation_mode: FULL_CENSUS
    metric: absolute_balance_delta_minor
    comparator: EQ
    threshold: "0"
    unit: MINOR_CURRENCY_UNITS
    on_reference_not_ready: INDETERMINATE
    waiver_allowed: false
```

**Không bịa fallback:** Nếu ledger chưa đóng, policy không cho phép “thử tính trên nguồn chưa hoàn chỉnh rồi PASS”. Nếu một tổ hợp source/currency chưa có bản đồ kiểm soát, trả `REFERENCE_NOT_READY` và escalation thay vì dùng default silently.

### 6.1. Phép so phải rõ cả ở biên

| Comparator | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `EQ` | Bằng đúng giá trị hoặc sai số được định nghĩa | `duplicate_group_count = 0` |
| `LE` | Không lớn hơn | `late_recovered_count ≤ 5` nếu policy cho phép |
| `LT` | Nhỏ hơn nghiêm ngặt | `orphan_rate < 0.001` |
| `GE` | Không nhỏ hơn | `critical_completeness ≥ 0.999` |
| `GT` | Lớn hơn nghiêm ngặt | Ít dùng cho quality floor |
| `IN` | Thuộc danh mục được duyệt | State/country mapping |
| `ALL` | Mọi phần tử trong tập phải đạt | Không kỳ bắt buộc bị thiếu |

**Không làm tròn metric trước khi so threshold**, trừ khi chính sách định nghĩa rõ quy tắc làm tròn. Ví dụ `99,8996%` **chưa** đạt ngưỡng `99,9%` dù giao diện làm tròn thành `99,90%`.

### 6.2. Ngữ nghĩa của tolerance

Gate đối soát:

```text
ABS(sum_ledger_minor - sum_payments_minor) <= tolerance_minor
```

Nếu tolerance bằng 0, cần thống nhất **currency, đơn vị minor, cách làm tròn và thời kỳ**. Nếu có nhiều currency, **không cộng VND và EUR thành một số** rồi so 0. Nếu mỗi currency cần đạt, gate phải **kiểm ALL currency partitions** hoặc tổng hợp số partition vi phạm.

Tương tự, một rate threshold như `0.001` là **tỷ phần** 0,1%, không phải 0,001%. Cấu hình nên lưu `unit='FRACTION'` và chuyển đổi rõ ở layer hiển thị.

## 7. Cấu hình và quản trị tập gate kỳ vọng

Một lỗi thiết kế nghiêm trọng:

```text
required_gates = SELECT * FROM gate_results WHERE run_id = ...
```

Nếu job bị timeout ở gate `NO_DUPLICATE_POSTINGS`, bảng `gate_results` không có hàng; phép tổng hợp trên những hàng còn lại có thể kết luận **“100% gates PASS”** dù chính gate quan trọng nhất chưa chạy.

**Cần một danh mục kỳ vọng độc lập**:

```text
Approved policy
    -> resolve applicability for data product and snapshot
    -> expected_gates manifest (with gate_id, version, scope)
    -> execute each required gate
    -> join expected -> actual (LEFT JOIN)
    -> any missing outcome = INDETERMINATE
```

### 7.1. Điều kiện áp dụng phải được quyết định có căn cứ

Ví dụ rule `CASH_SETTLEMENT_PROOF_PRESENT`:

- **APPLIES:** snapshot có giao dịch tiền mặt đủ điều kiện.
- **NOT_APPLICABLE:** data product có contract chứng minh chỉ chứa chuyển khoản; cần evidence và scope/version.
- **UNKNOWN_APPLICABILITY:** không thể xác minh phương thức thanh toán vì trường payment method thiếu hoặc source chưa chốt.

**`UNKNOWN_APPLICABILITY` không được biến thành `NOT_APPLICABLE`.** Nếu xác minh thiếu nguồn, không tự bỏ gate khỏi tập kỳ vọng.

### 7.2. Gate phụ thuộc nhau

Một gate đối chiếu có thể chỉ chạy đúng khi các bước trước đạt:

```mermaid
flowchart TD
    A["Source manifest + policy hợp lệ"] --> B{"Snapshot FINALIZED?"}
    B -->|"Không"| P["INDETERMINATE / NOT_READY"]
    B -->|"Có"| C["Check grain + record identities"]
    C --> D["Check required reference availability"]
    D --> E["Duplicate / orphan / balance / timeliness gates"]
    E --> F["Expected gate manifest LEFT JOIN results"]
    F --> G{"Có gate FAIL?"}
    G -->|"Có"| H["BLOCKED_MANDATORY + evidence"]
    G -->|"Không"| I{"Có gate pending/unknown?"}
    I -->|"Có"| P
    I -->|"Không"| J["Validate dimensions and weighted score"]
    J --> K{"Điểm đạt floor?"}
    K -->|"Không"| L["BELOW_SCORE_FLOOR"]
    K -->|"Có"| M["Approval / purpose-specific checks"]
    M --> N["ELIGIBLE_TO_PUBLISH, chưa phải PUBLISHED"]
```

Sơ đồ nêu **thứ tự logic để đủ điều kiện công bố**; hệ thống có thể chạy nhiều rule song song rồi quyết định một lần, nhưng không được đánh `PASS` cho một gate thiếu dependency. Nếu một gate đã FAIL rõ ràng và các gate khác chờ, kết quả tổng là **BLOCKED** đồng thời ghi mọi `PENDING` để xử lý.

### 7.3. Cơ chế thay đổi policy

- Gate mới hoặc threshold mới cần `policy_version` mới, chủ sở hữu, kiểm thử, thời gian hiệu lực.
- Không tự sửa bản policy đã dùng để phát hành kỳ cũ.
- `as_of` phải xác định **snapshot/source reference/policy versions** nào được dùng; `evaluated_at` chỉ nói lúc engine chạy.
- Khi sửa bug evaluator, tạo kết quả đánh giá/run mới có `supersedes`, giữ lịch sử lỗi cũ và lý do.
- Gate bị revoke không có nghĩa mọi kết quả cũ tự nhiên hợp lệ; cần quyết định nghiệp vụ về việc tính lại/điều chỉnh báo cáo.

## 8. Mô hình chấm điểm không được che mất mẫu số

Một điểm tổng có trọng số chỉ có nghĩa nếu **định nghĩa và nguồn điểm theo chiều rõ ràng**. Với `D` chiều:

\[
S_{\mathrm{weighted}}=\sum_{d=1}^{D}w_dS_d,
\qquad \sum_d w_d=1,\ w_d\ge0,\ 0\le S_d\le100.
\]

**Không renormalize trên những chiều tình cờ có kết quả** nếu policy yêu cầu đủ cả sáu chiều. Ví dụ:

```text
Expected dimensions: 6
Observed dimensions: 5
Missing: accuracy (weight=0.20)
```

Nếu cộng năm chiều rồi chia cho tổng trọng số còn 0,80, dashboard có thể trả một điểm đẹp nhưng **accuracy đã biến mất**. Theo policy yêu cầu đủ sáu chiều, kết quả đúng là **`INDETERMINATE_SCORE`**, không phải điểm có trọng số được phép công bố.

### 8.1. Một chiều cũng cần mẫu số

Ví dụ completeness ở một bảng:

\[
\mathrm{Completeness}
=\frac{\text{eligible mandatory field checks satisfied}}
{\text{eligible mandatory field checks expected}}\times100.
\]

Nếu đối tượng đo là cột `account_id`, công thức có thể đơn giản là `non_null_eligible_rows / expected_eligible_rows`. Nếu đo toàn tập nhiều field, cần **quy tắc về trường bắt buộc và trọng số trường**, không xem mọi ô có giá trị tương đương nhau.

Điểm `S_d=99` nhưng chỉ được tính trên **50% records đã nạp thành công** không đủ bảo đảm toàn tập đạt. Vì vậy cần các gate về **manifest/source coverage** và measurement coverage riêng.

### 8.2. Không trộn ước lượng và census tùy tiện

| Metric | Phương pháp | Ý nghĩa |
| --- | --- | --- |
| `duplicate_group_count=1` | FULL_CENSUS theo grain và snapshot | Có ít nhất một nhóm trùng được xác minh |
| `accuracy_sample_fail_rate=1%` | SRS 200 hồ sơ | Ước lượng trên khung và rule tương ứng |
| `timely_period_pct=98%` | Đếm các kỳ expected vs completed | Tỷ lệ kỳ đạt theo lịch |
| `consistency_score=98` | Aggregate các phép kiểm | Cần định nghĩa grain/mẫu số và rule |

Nếu hard gate đặt `accuracy_true_fail_rate < 0.1%` mà dữ liệu accuracy chỉ đo theo mẫu, không đủ cơ sở chỉ so `sample_rate=0.05%` rồi PASS. Một thiết kế có thể yêu cầu **upper confidence bound** từ đúng sampling design thấp hơn threshold; nếu không đủ mẫu, trả `INDETERMINATE`. Ngưỡng tin cậy và cách lấy mẫu phải được chủ sở hữu duyệt, không tự chọn.

### 8.3. Gate ở cấp record và cấp dataset có quan hệ khác nhau

Giả sử có 100.000 records:

```text
99.999 records đạt mọi kiểm tra bắt buộc.
1 record thiếu beneficiary_account_id.
```

Nếu chính sách là **toàn snapshot không được có bản thanh toán thiếu tài khoản người nhận**, gate dataset `invalid_critical_record_count=0` sẽ FAIL. Nếu sản phẩm cho phép phát hành **chỉ records hợp lệ**, có thể đưa record này vào quarantine và phát hành một **output snapshot mới**, kèm:

- `expected_records=100000`;
- `published_records=99999`;
- `quarantined_records=1`;
- `exclusion_policy_id` và reason;
- đối soát số tiền, đầy đủ kỳ và tác động downstream;
- lưu manifest/lineage của record bị cách ly.

**Không chạy lại cùng gate trên 99.999 records rồi giấu việc loại 1 record** nếu tính đầy đủ toàn tập là một điều kiện bắt buộc khác. Quyết định phát hành phần hợp lệ phải có **chính sách phân vùng và coverage riêng**.

## 9. Cơ chế ngoại lệ và trách nhiệm phê duyệt

“Gate bắt buộc” không nên bị biến thành công tắc `skip_rule=true` khi dashboard báo đỏ. Có ít nhất hai loại:

| Loại | Nguyên tắc | Ví dụ |
| --- | --- | --- |
| **Non-waivable** | Không cho vượt trong phạm vi dữ liệu/mục đích quy định | Không phát hành hai posting hiệu lực trùng key trong ledger đã chốt |
| **Waiver-eligible có điều kiện** | Chỉ cho ngoại lệ khi policy cho phép, có người duyệt, thời hạn, phạm vi và biện pháp kiểm soát | Dữ liệu dashboard nội bộ chậm 15 phút khi hệ thống nguồn bảo trì |

Một waiver đúng phải chứa **`waiver_id`, `gate_id`, scope/source/partition, reason, owner, approver, `valid_from/to`, limit, downstream restrictions và evidence**. Waiver không làm `FAIL` thành `PASS` trong lịch sử; hệ thống có thể có quyết định riêng như **`RELEASED_WITH_APPROVED_EXCEPTION`** nếu chính sách cho phép và đã qua kiểm soát.

**Không tạo waiver cho dữ liệu nhạy cảm/đòi hỏi pháp lý chỉ để đạt KPI.** Nếu gate được xác định non-waivable, thẩm quyền vận hành không thể tự “hạ cấp severity” trong một run. Muốn thay chính sách, phải có quy trình governance và version.

### 9.1. Ngoại lệ khác NOT_APPLICABLE

- **NOT_APPLICABLE:** Gate *không thuộc scope* và có bằng chứng về điều đó.
- **WAIVED:** Gate *thuộc scope*, có thể FAIL, nhưng có quyết định ngoại lệ theo policy, giới hạn thời gian và mục đích.
- **PASS:** Gate áp dụng, đã được kiểm tra và đạt.

Không gộp ba trạng thái trên thành `status='OK'` vì sẽ che lịch sử rủi ro và gây sai khi kiểm toán.

## 10. Bằng chứng cho từng gate và quyết định tổng

Một kết quả kiểm tra đơn lẻ nên cho phép trả lời **gate nào, khi nào, trên dữ liệu nào, bằng rule nào, có đủ bao phủ không và tại sao FAIL/PASS**:

```json
{
  "run_id": "dq-payment-release-20261210-v1",
  "data_product_id": "payment_ledger",
  "dataset_snapshot_id": "payments-20261209-v2",
  "policy_version": "FINANCE_RELEASE_V4",
  "gate_id": "DQ.PAYMENT.NO_DUPLICATE_POSTINGS",
  "rule_version": "2.1.0",
  "scope": "ACTIVE_POSTINGS",
  "grain": "tenant_id + ledger_id + posting_id",
  "evaluation_mode": "FULL_CENSUS",
  "metric_name": "duplicate_group_count",
  "metric_unit": "GROUP_COUNT",
  "comparator": "EQ",
  "threshold": "0",
  "observed_value": "1",
  "expected_scanned_records": 100000,
  "actual_scanned_records": 100000,
  "outcome": "FAIL",
  "reason_code": "DUPLICATE_ACTIVE_POSTING_KEY",
  "evidence_ref": "restricted:payment-duplicate-groups-run-v1",
  "source_manifest_id": "payments-manifest-20261209-final",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:02:00Z",
  "evaluator_build": "approved-sql-build-v3"
}
```

**Lưu ý về timestamp:** `as_of` là mốc các phiên bản nguồn/policy đủ điều kiện được dùng; `evaluated_at` chỉ là lúc engine tính. Nếu sự kiện đến muộn được nạp sau cutoff, không dùng nó để sửa ngầm kết quả ở cutoff trước — cần run/revision mới.

### 10.1. Bằng chứng cấp quyết định

```json
{
  "run_id": "dq-payment-release-20261210-v1",
  "policy_version": "FINANCE_RELEASE_V4",
  "dataset_snapshot_id": "payments-20261209-v2",
  "weighted_score": "98.47",
  "score_floor": "95.00",
  "expected_mandatory_gates": 2,
  "evaluated_applicable_gates": 2,
  "passed_gates": 1,
  "failed_gates": 1,
  "indeterminate_gates": 0,
  "not_applicable_gates": 0,
  "decision": "BLOCKED_MANDATORY",
  "blocking_rule_ids": [
    "DQ.PAYMENT.NO_DUPLICATE_POSTINGS"
  ],
  "evidence_refs": [
    "restricted:payment-duplicate-groups-run-v1",
    "restricted:reconciliation-proof-run-v1"
  ],
  "reason_code": "MANDATORY_GATE_FAILURE",
  "publication_allowed": false,
  "owner": "finance-data-steward"
}
```

**Không dùng tổng `failed_gates=1` làm đủ bằng chứng.** Cần giữ **ID gate, threshold, observed value, scope, nguồn chuẩn và link đến bản ghi lỗi**; bằng chứng nên có quyền truy cập, retention và lịch sử sửa. Một cảnh báo chung “data quality below target” thiếu dữ kiện để điều tra.

### 10.2. Khi kết quả là INDETERMINATE

Ví dụ gate `LEDGER_BALANCE_RECONCILED` không tính được vì ledger chưa finalize:

```json
{
  "gate_id": "DQ.PAYMENT.LEDGER_BALANCE_RECONCILED",
  "outcome": "REFERENCE_NOT_READY",
  "observed_value": null,
  "reference_snapshot_id": null,
  "reason_code": "LEDGER_SOURCE_NOT_FINALIZED",
  "publication_allowed": false
}
```

**`observed_value=null` không được mặc định là `0`.** Khi nguồn ledger sẵn sàng, phải ghi bản đánh giá mới gắn đúng reference snapshot. Đối với các rule phụ thuộc danh mục có hiệu lực, lưu `valid_from/to` và `recorded_from/to` hoặc snapshot/manifest đủ tái hiện tại cutoff.

### 10.3. Quy tắc gộp lý do và bằng chứng

Một run có thể cùng lúc:

```text
FAIL gate A (1 duplicate group)
PASS gate B (ledger balanced)
REFERENCE_NOT_READY gate C (tax reference)
WARN score freshness 88/100
```

Quyết định tổng có thể là **`BLOCKED_MANDATORY`**, nhưng trả về **cả ba nguyên nhân gate và cảnh báo điểm**. Không “ngừng kiểm hết phần còn lại” rồi biến những gate chưa chạy thành PASS. Hệ thống có thể **fail-fast để bảo vệ phát hành** trong lúc vẫn ghi `NOT_EVALUATED` và sắp xếp các phép kiểm còn cần hoàn tất.

## 11. PostgreSQL: mô hình lưu policy, score và expected gates

Các đoạn SQL sử dụng **PostgreSQL**, minh họa một thiết kế **bất biến theo run**. Chỉ thực thi trong môi trường thử nghiệm; production cần phân quyền, transaction/outbox, phân vùng, kiểm tra phiên bản policy và quản lý retention. Thiết kế cố ý **tách danh mục gate kỳ vọng khỏi kết quả gate**.

```sql
CREATE TABLE dq_release_runs (
    run_id                TEXT PRIMARY KEY,
    data_product_id       TEXT NOT NULL,
    dataset_snapshot_id   TEXT NOT NULL,
    policy_version        TEXT NOT NULL,
    run_state             TEXT NOT NULL,
    source_manifest_state TEXT NOT NULL,
    gate_manifest_state   TEXT NOT NULL,
    policy_state          TEXT NOT NULL,
    score_floor_pct       NUMERIC(6,3) NOT NULL
        CHECK (score_floor_pct BETWEEN 0 AND 100),
    as_of                 TIMESTAMPTZ NOT NULL,
    evaluated_at          TIMESTAMPTZ
);

CREATE TABLE dq_policy_dimension_weights (
    policy_version   TEXT NOT NULL,
    dimension_code   TEXT NOT NULL,
    weight           NUMERIC(10,8) NOT NULL
        CHECK (weight >= 0 AND weight <= 1),
    PRIMARY KEY (policy_version, dimension_code)
);

CREATE TABLE dq_run_dimension_scores (
    run_id           TEXT NOT NULL REFERENCES dq_release_runs(run_id),
    dimension_code   TEXT NOT NULL,
    score_pct        NUMERIC(8,4) NOT NULL
        CHECK (score_pct BETWEEN 0 AND 100),
    evaluated_units  BIGINT NOT NULL CHECK (evaluated_units >= 0),
    expected_units   BIGINT NOT NULL CHECK (expected_units >= 0),
    evidence_ref     TEXT NOT NULL,
    score_rule_version TEXT NOT NULL,
    PRIMARY KEY (run_id, dimension_code)
);

CREATE TABLE dq_run_expected_gates (
    run_id           TEXT NOT NULL REFERENCES dq_release_runs(run_id),
    gate_id          TEXT NOT NULL,
    gate_rule_version TEXT NOT NULL,
    applicability_state TEXT NOT NULL,
    applicability_evidence_ref TEXT,
    required         BOOLEAN NOT NULL DEFAULT TRUE,
    metric_name      TEXT NOT NULL,
    metric_unit      TEXT NOT NULL,
    comparator       TEXT NOT NULL
        CHECK (comparator IN ('EQ', 'LE', 'LT', 'GE', 'GT')),
    threshold_value  NUMERIC(24,8) NOT NULL,
    expected_scanned_n BIGINT NOT NULL
        CHECK (expected_scanned_n >= 0),
    PRIMARY KEY (run_id, gate_id)
);

CREATE TABLE dq_run_gate_measurements (
    run_id           TEXT NOT NULL,
    gate_id          TEXT NOT NULL,
    gate_rule_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL,
    observed_value   NUMERIC(24,8),
    metric_unit      TEXT,
    scanned_n        BIGINT CHECK (scanned_n >= 0),
    evidence_ref     TEXT,
    evaluated_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, gate_id),
    FOREIGN KEY (run_id, gate_id)
        REFERENCES dq_run_expected_gates(run_id, gate_id)
);
```

**Giải thích mô hình:**

- `dq_release_runs` chốt **data product, snapshot, policy version và cutoff**. `run_state='FINALIZED'` chỉ có nghĩa các phép tính đã chốt, **chưa** đồng nghĩa dữ liệu được phát hành.
- `dq_policy_dimension_weights` là cấu hình **đã được phê duyệt**, không phát sinh từ các score hiện có. Tổng weight cần đúng `1` và ít nhất một dimension; schema trên chưa tự enforce tổng xuyên hàng.
- `dq_run_dimension_scores` lưu từng score đúng scale `0–100`, số đơn vị đã đánh giá và `expected_units`. Query sẽ từ chối điểm nếu thiếu coverage/evidence.
- `dq_run_expected_gates` là **bản manifest áp dụng policy lên scope snapshot**. Gate `NOT_APPLICABLE` vẫn có hàng trong manifest và phải có `applicability_evidence_ref`.
- `dq_run_gate_measurements` chỉ lưu kết quả thực đo khi có; **không có hàng** là thiếu đánh giá, không phải PASS. `metric_unit`, phiên bản rule và `scanned_n` được đối chiếu với manifest.
- `required=false` có thể dành cho phép kiểm bổ sung/warning. **Không được biến một gate bắt buộc thành optional trong cùng run** để vượt qua FAIL.

**Giới hạn triển khai:** Để bảo vệ chặt hơn, cần bảng policy gốc có chữ ký/approval, khóa ngoại đảm bảo `policy_version` hợp lệ, kiểm tra `gate_manifest` chính xác bằng bộ hash/snapshot chính sách, và ràng buộc scope/reference. Nếu ai có quyền sửa manifest trước khi chấm, câu SQL dù đúng cũng có thể bị “lách” bằng việc xóa gate. **Quản trị quyền và versioned policy là điều kiện bảo mật**, không chỉ cú pháp tính điểm.

### 11.1. Dữ liệu minh họa: score 98,47 và một gate FAIL

```sql
INSERT INTO dq_release_runs (
    run_id, data_product_id, dataset_snapshot_id,
    policy_version, run_state,
    source_manifest_state, gate_manifest_state, policy_state,
    score_floor_pct, as_of, evaluated_at
) VALUES (
    'payment-release-run-v1',
    'payment_ledger',
    'payments-20261209-v2',
    'FINANCE_RELEASE_V4',
    'FINALIZED', 'FINALIZED', 'FINALIZED', 'APPROVED',
    95.00,
    TIMESTAMPTZ '2026-12-10 12:00:00+07',
    TIMESTAMPTZ '2026-12-10 12:02:00+07'
);

INSERT INTO dq_policy_dimension_weights (
    policy_version, dimension_code, weight
) VALUES
('FINANCE_RELEASE_V4','completeness',0.20),
('FINANCE_RELEASE_V4','validity',0.20),
('FINANCE_RELEASE_V4','accuracy',0.20),
('FINANCE_RELEASE_V4','consistency',0.15),
('FINANCE_RELEASE_V4','uniqueness',0.15),
('FINANCE_RELEASE_V4','timeliness',0.10);

INSERT INTO dq_run_dimension_scores (
    run_id, dimension_code, score_pct,
    evaluated_units, expected_units, evidence_ref,
    score_rule_version
) VALUES
('payment-release-run-v1','completeness',99.0,100000,100000,
 'restricted:completeness-v1','c-v3'),
('payment-release-run-v1','validity',100.0,100000,100000,
 'restricted:validity-v1','v-v2'),
('payment-release-run-v1','accuracy',97.0,100000,100000,
 'restricted:accuracy-v1','a-v1'),
('payment-release-run-v1','consistency',98.0,100000,100000,
 'restricted:consistency-v1','co-v2'),
('payment-release-run-v1','uniqueness',99.8,100000,100000,
 'restricted:uniqueness-v1','u-v4'),
('payment-release-run-v1','timeliness',96.0,100000,100000,
 'restricted:timeliness-v1','t-v3');

INSERT INTO dq_run_expected_gates (
    run_id, gate_id, gate_rule_version, applicability_state,
    applicability_evidence_ref, required, metric_name, metric_unit,
    comparator, threshold_value, expected_scanned_n
) VALUES
('payment-release-run-v1','NO_DUPLICATE_POSTINGS','2.1.0',
 'APPLIES','restricted:scope-active-postings',true,
 'duplicate_group_count','GROUP_COUNT','EQ',0,100000),
('payment-release-run-v1','LEDGER_BALANCED','1.4.0',
 'APPLIES','restricted:scope-ledger',true,
 'absolute_balance_delta_minor','MINOR_UNITS','EQ',0,100000);

INSERT INTO dq_run_gate_measurements (
    run_id, gate_id, gate_rule_version, evaluation_state,
    observed_value, metric_unit, scanned_n,
    evidence_ref, evaluated_at
) VALUES
('payment-release-run-v1','NO_DUPLICATE_POSTINGS','2.1.0',
 'MEASURED',1,'GROUP_COUNT',100000,
 'restricted:duplicate-groups-v1',
 TIMESTAMPTZ '2026-12-10 12:01:00+07'),
('payment-release-run-v1','LEDGER_BALANCED','1.4.0',
 'MEASURED',0,'MINOR_UNITS',100000,
 'restricted:ledger-reconciliation-v1',
 TIMESTAMPTZ '2026-12-10 12:01:30+07');
```

Ví dụ **không** cung cấp SQL gốc để chứng minh số điểm 99,0 hoặc đếm một nhóm trùng — chúng được đưa vào như **đầu vào đo lường có evidence refs**. Trong production, evaluator phải ghi **cả kết quả và bằng chứng truy hồi được** và có quy trình đối soát lại với raw. `evaluated_units=100000` của một dimension không có nghĩa từng dimension thực sự dùng **cùng loại đơn vị**: ở đây cố ý giả định tất cả là record-level cho ví dụ; hệ thống thật cần metric contract theo dimension.

## 12. PostgreSQL: tính score và kiểm tra cấu hình trọng số

Truy vấn xuất phát từ **các dimension mà policy kỳ vọng**, `LEFT JOIN` sang kết quả, tránh tình huống chiều bị thiếu nhưng không được tính.

```sql
WITH target_run AS (
    SELECT *
    FROM dq_release_runs
    WHERE run_id = 'payment-release-run-v1'
),
dimension_checks AS (
    SELECT
        r.run_id,
        p.dimension_code,
        p.weight,
        s.score_pct,
        s.expected_units,
        s.evaluated_units,
        s.evidence_ref,
        CASE
            WHEN s.dimension_code IS NULL THEN 'MISSING_SCORE'
            WHEN s.expected_units <= 0 THEN 'INVALID_DENOMINATOR'
            WHEN s.evaluated_units <> s.expected_units
                THEN 'INCOMPLETE_SCORE_COVERAGE'
            WHEN NULLIF(BTRIM(s.evidence_ref), '') IS NULL
                THEN 'MISSING_SCORE_EVIDENCE'
            ELSE 'READY'
        END AS check_outcome
    FROM target_run AS r
    JOIN dq_policy_dimension_weights AS p
      ON p.policy_version = r.policy_version
    LEFT JOIN dq_run_dimension_scores AS s
      ON s.run_id = r.run_id
     AND s.dimension_code = p.dimension_code
),
summary AS (
    SELECT
        run_id,
        COUNT(*) AS expected_dimension_n,
        COUNT(*) FILTER (
            WHERE check_outcome = 'READY'
        ) AS ready_dimension_n,
        COALESCE(SUM(weight),0) AS total_weight,
        SUM(weight * score_pct) AS raw_weighted_score
    FROM dimension_checks
    GROUP BY run_id
)
SELECT
    expected_dimension_n,
    ready_dimension_n,
    total_weight,
    CASE
        WHEN expected_dimension_n > 0
         AND ready_dimension_n = expected_dimension_n
         AND ABS(total_weight - 1) < 0.00000001
            THEN ROUND(raw_weighted_score, 2)
        ELSE NULL
    END AS publishable_composite_score,
    CASE
        WHEN expected_dimension_n = 0 THEN 'NO_SCORE_POLICY'
        WHEN ABS(total_weight - 1) >= 0.00000001
            THEN 'INVALID_WEIGHT_SUM'
        WHEN ready_dimension_n <> expected_dimension_n
            THEN 'INDETERMINATE_SCORE'
        ELSE 'SCORE_READY'
    END AS score_state
FROM summary;
```

**Kỳ vọng trên dữ liệu mẫu:** sáu dimension đều READY, tổng trọng số `1,00`, `publishable_composite_score=98,47` và `score_state='SCORE_READY'`.

**Lưu ý toán và SQL:**

- `SUM(weight*score_pct)` trả `NULL` nếu không có score được join. Điều kiện ở `CASE` chặn việc công bố trong tình huống đó.
- Khi `expected_units=0`, query chọn `INVALID_DENOMINATOR` theo hợp đồng ví dụ. Với dataset thật sự không có bản ghi kỳ vọng, cần trạng thái nguồn/kỳ hợp lệ (`NOT_APPLICABLE` hoặc score-specific policy), **không** tự biến `0/0` thành 100%.
- Tính toán dùng `NUMERIC`; chỉ làm tròn ở `SELECT` hiển thị. Khi so ngưỡng, nên so **raw numeric** trước khi làm tròn, không lấy `ROUND(score,2)` làm giá trị quyết định nếu policy không cho.
- Nếu policy có score dimension thừa trong bảng kết quả nhưng không trong danh mục trọng số, truy vấn này sẽ **không cộng dimension thừa**. Cần kiểm tra extra dimensions riêng: chúng có thể là dữ liệu run sai policy/version.
- `score_rule_version` chưa được so với mapping version mong đợi vì schema minh họa chưa có bảng mapping chi tiết; production cần **policy-dimensional rule manifest** để không chấp nhận một score từ evaluator sai phiên bản.

### 12.1. Phát hiện score thừa không được policy cho phép

```sql
SELECT
    s.run_id,
    s.dimension_code,
    s.score_rule_version
FROM dq_run_dimension_scores AS s
JOIN dq_release_runs AS r
  ON r.run_id = s.run_id
LEFT JOIN dq_policy_dimension_weights AS w
  ON w.policy_version = r.policy_version
 AND w.dimension_code = s.dimension_code
WHERE s.run_id = 'payment-release-run-v1'
  AND w.dimension_code IS NULL;
```

Đây là phép kiểm **tính hợp lệ của manifest kết quả**, không phải score dimension mới tự được phép góp vào điểm. Nếu một dimension mới được bổ sung, phải có **policy version mới** và weight sum được duyệt.

## 13. PostgreSQL: kiểm tra gate bắt buộc từ danh mục kỳ vọng

Phần quan trọng nhất: **không đếm PASS trên những hàng đo đã tồn tại**. Bắt đầu từ `dq_run_expected_gates` và `LEFT JOIN` sang `dq_run_gate_measurements`.

```sql
WITH gate_diagnostics AS (
    SELECT
        g.run_id, g.gate_id,
        g.gate_rule_version, g.required,
        g.applicability_state,
        g.applicability_evidence_ref,
        g.metric_name, g.metric_unit,
        g.comparator, g.threshold_value,
        g.expected_scanned_n,
        m.gate_rule_version AS measured_rule_version,
        m.evaluation_state,
        m.observed_value,
        m.scanned_n,
        m.metric_unit AS measured_unit,
        m.evidence_ref AS measurement_evidence_ref,
        CASE
            WHEN g.applicability_state = 'NOT_APPLICABLE'
             AND NULLIF(BTRIM(g.applicability_evidence_ref),'')
                 IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN g.applicability_state <> 'APPLIES'
                THEN 'INDETERMINATE'
            WHEN NULLIF(BTRIM(g.applicability_evidence_ref),'')
                 IS NULL
                THEN 'INDETERMINATE'
            WHEN m.gate_id IS NULL
                THEN 'INDETERMINATE'
            WHEN m.evaluation_state <> 'MEASURED'
              OR m.evaluation_state IS NULL
                THEN 'INDETERMINATE'
            WHEN m.gate_rule_version <> g.gate_rule_version
              OR m.metric_unit IS DISTINCT FROM g.metric_unit
                THEN 'INDETERMINATE'
            WHEN m.observed_value IS NULL
              OR m.scanned_n IS NULL
              OR g.expected_scanned_n <= 0
              OR m.scanned_n <> g.expected_scanned_n
              OR NULLIF(BTRIM(m.evidence_ref),'') IS NULL
                THEN 'INDETERMINATE'
            WHEN
                (g.comparator='EQ'
                    AND m.observed_value = g.threshold_value)
             OR (g.comparator='LE'
                    AND m.observed_value <= g.threshold_value)
             OR (g.comparator='LT'
                    AND m.observed_value < g.threshold_value)
             OR (g.comparator='GE'
                    AND m.observed_value >= g.threshold_value)
             OR (g.comparator='GT'
                    AND m.observed_value > g.threshold_value)
                THEN 'PASS'
            ELSE 'FAIL'
        END AS derived_outcome
    FROM dq_run_expected_gates AS g
    LEFT JOIN dq_run_gate_measurements AS m
      ON m.run_id = g.run_id
     AND m.gate_id = g.gate_id
    WHERE g.run_id = 'payment-release-run-v1'
)
SELECT
    gate_id,
    gate_rule_version,
    applicability_state,
    evaluation_state,
    comparator,
    threshold_value,
    observed_value,
    expected_scanned_n,
    scanned_n,
    measured_unit,
    derived_outcome,
    measurement_evidence_ref
FROM gate_diagnostics
WHERE required
ORDER BY gate_id;
```

**Kết quả dự kiến:**

| Gate | Quan sát | Ngưỡng | `derived_outcome` |
| --- | ---: | --- | --- |
| `NO_DUPLICATE_POSTINGS` | 1 nhóm trùng | `EQ 0` | `FAIL` |
| `LEDGER_BALANCED` | 0 minor units | `EQ 0` | `PASS` |

**Phân biệt trạng thái thật với kết luận suy ra:**

- `m.evaluation_state='MEASURED'` chỉ nói evaluator có số đo; query **tự so** số đo với threshold đã được cấu hình.
- Nếu `m.gate_id` thiếu, `derived_outcome='INDETERMINATE'`, dù `COUNT(*) FILTER (WHERE m.evaluation_state='MEASURED')` của những gate còn lại bằng 100%.
- Nếu `scanned_n<expected_scanned_n`, không công bố một số `observed_value=0` như PASS; nó chỉ có nghĩa **trên phần đã quét chưa thấy lỗi**.
- `NOT_APPLICABLE` chỉ được chấp nhận khi manifest scope đã được quyết định có evidence; tuyệt đối không dùng nó để vượt một gate đang FAIL. Production nên kiểm tra **một measurement không phù hợp xuất hiện trên gate đã N/A** là anomaly cấu hình, không âm thầm bỏ.
- `g.required=false` không được coi là mandatory release blocker, nhưng vẫn cần theo dõi warning/error cho chất lượng tổng thể và audit.

### 13.1. Giới hạn của query mẫu

Các phép `EQ/LE/LT/GE/GT` ở đây áp trên **một scalar metric đã được tính đúng và cùng đơn vị**. Gate `“mọi currency phải đối soát”` cần evaluator bảo đảm đã kiểm tra đủ từng currency, hoặc dùng metric `violating_currency_count` với `EQ 0`. Không thể lấy một tổng tiền nhiều đồng tiền khác nhau rồi so bằng 0.

Nếu `expected_scanned_n=0` và chính sách xác nhận đó là kỳ rỗng hợp lệ, phải có quy tắc riêng nêu liệu gate là **N/A đã xác minh**, **PASS trên nguồn rỗng** hay cần chờ source. Query chọn `INDETERMINATE` cho mọi gate `APPLIES` có mẫu số 0 nhằm tránh PASS vô căn cứ; doanh nghiệp có thể thay rule này bằng hợp đồng rõ hơn.

### 13.2. Kết quả ngắn gọn dưới dạng tổng hợp

```sql
-- Hãy tái sử dụng CTE gate_diagnostics từ mục 13,
-- thay SELECT cuối bằng phần tổng hợp sau.
SELECT
    COUNT(*) FILTER (WHERE required) AS expected_required_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'PASS'
    ) AS pass_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'FAIL'
    ) AS fail_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'INDETERMINATE'
    ) AS indeterminate_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'NOT_APPLICABLE'
    ) AS not_applicable_n
FROM gate_diagnostics;
```

**Đây là một đoạn thay thế `SELECT` của cùng CTE**, không chạy riêng như một query độc lập. Trên dữ liệu mẫu kết quả là `expected_required_n=2`, `pass_n=1`, `fail_n=1`.

Nếu tất cả mandatory gates bị xóa nhầm khỏi manifest thì `expected_required_n=0`; **không** dùng `fail_n=0` để tuyên bố PASS. Query quyết định cuối sẽ kiểm tra `expected_required_n>0` và trạng thái manifest đã chốt. Với policy cho phép số gate applicable bằng 0, cần một quy tắc phê duyệt rõ thay vì ngầm suy từ việc danh sách trống.

## 14. PostgreSQL: quyết định cuối với ưu tiên gate hơn score

Query sau là **một khối SQL tự chứa**, có thể chạy sau khi tạo bảng và nạp dữ liệu ví dụ mục 11. Nó dùng **điểm chưa làm tròn khi so score floor** và đưa gate **FAIL lên trước** score trong `CASE`.

```sql
WITH target_run AS (
    SELECT *
    FROM dq_release_runs
    WHERE run_id = 'payment-release-run-v1'
),
score_check AS (
    SELECT
        r.run_id,
        COUNT(p.dimension_code) AS expected_dimensions,
        COUNT(s.dimension_code) AS present_dimensions,
        COUNT(*) FILTER (
            WHERE p.dimension_code IS NOT NULL
              AND (
                  s.dimension_code IS NULL
                  OR s.expected_units <= 0
                  OR s.evaluated_units <> s.expected_units
                  OR NULLIF(BTRIM(s.evidence_ref), '') IS NULL
              )
        ) AS unready_dimensions,
        COALESCE(SUM(p.weight), 0) AS weight_sum,
        SUM(p.weight * s.score_pct) AS raw_score
    FROM target_run AS r
    LEFT JOIN dq_policy_dimension_weights AS p
      ON p.policy_version = r.policy_version
    LEFT JOIN dq_run_dimension_scores AS s
      ON s.run_id = r.run_id
     AND s.dimension_code = p.dimension_code
    GROUP BY r.run_id
),
gate_details AS (
    SELECT
        g.run_id,
        g.gate_id,
        CASE
            WHEN g.applicability_state = 'NOT_APPLICABLE'
              AND NULLIF(BTRIM(g.applicability_evidence_ref),'')
                  IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN g.applicability_state <> 'APPLIES'
                THEN 'INDETERMINATE'
            WHEN NULLIF(BTRIM(g.applicability_evidence_ref),'')
                  IS NULL
              OR m.gate_id IS NULL
              OR m.evaluation_state IS DISTINCT FROM 'MEASURED'
              OR m.gate_rule_version <> g.gate_rule_version
              OR m.metric_unit IS DISTINCT FROM g.metric_unit
              OR m.observed_value IS NULL
              OR m.scanned_n IS NULL
              OR g.expected_scanned_n <= 0
              OR m.scanned_n <> g.expected_scanned_n
              OR NULLIF(BTRIM(m.evidence_ref),'') IS NULL
                THEN 'INDETERMINATE'
            WHEN
                (g.comparator = 'EQ'
                    AND m.observed_value = g.threshold_value)
             OR (g.comparator = 'LE'
                    AND m.observed_value <= g.threshold_value)
             OR (g.comparator = 'LT'
                    AND m.observed_value < g.threshold_value)
             OR (g.comparator = 'GE'
                    AND m.observed_value >= g.threshold_value)
             OR (g.comparator = 'GT'
                    AND m.observed_value > g.threshold_value)
                THEN 'PASS'
            ELSE 'FAIL'
        END AS gate_outcome
    FROM dq_run_expected_gates AS g
    JOIN target_run AS r
      ON r.run_id = g.run_id
    LEFT JOIN dq_run_gate_measurements AS m
      ON m.run_id = g.run_id
     AND m.gate_id = g.gate_id
    WHERE g.required
),
gate_summary AS (
    SELECT
        COUNT(*) AS expected_required_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'PASS'
        ) AS passed_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'FAIL'
        ) AS failed_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'INDETERMINATE'
        ) AS indeterminate_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_gates
    FROM gate_details
)
SELECT
    r.run_id,
    r.data_product_id,
    r.dataset_snapshot_id,
    r.policy_version,
    s.expected_dimensions,
    s.present_dimensions,
    s.unready_dimensions,
    s.weight_sum,
    ROUND(s.raw_score, 2) AS weighted_score_display,
    r.score_floor_pct,
    g.expected_required_gates,
    g.passed_gates,
    g.failed_gates,
    g.indeterminate_gates,
    g.not_applicable_gates,
    CASE
        WHEN g.failed_gates > 0
            THEN 'BLOCKED_MANDATORY'
        WHEN r.run_state <> 'FINALIZED'
          OR r.source_manifest_state <> 'FINALIZED'
          OR r.gate_manifest_state <> 'FINALIZED'
          OR r.policy_state <> 'APPROVED'
          OR g.expected_required_gates = 0
          OR g.indeterminate_gates > 0
          OR s.expected_dimensions = 0
          OR s.present_dimensions <> s.expected_dimensions
          OR s.unready_dimensions > 0
          OR ABS(s.weight_sum - 1) >= 0.00000001
          OR s.raw_score IS NULL
            THEN 'INDETERMINATE'
        WHEN s.raw_score < r.score_floor_pct
            THEN 'BELOW_SCORE_FLOOR'
        ELSE 'ELIGIBLE_TO_PUBLISH'
    END AS release_decision
FROM target_run AS r
JOIN score_check AS s ON s.run_id = r.run_id
CROSS JOIN gate_summary AS g;
```

**Dự kiến trên dữ liệu mẫu:** `weighted_score_display=98.47`, `failed_gates=1`, `indeterminate_gates=0`, `release_decision='BLOCKED_MANDATORY'`. Giá trị 98,47 không bao giờ được dùng để “bỏ qua” gate trùng.

### 14.1. Thử các trường hợp lỗi cần đặc biệt quan tâm

| Thay đổi đối với một run thử **mới** | Đầu ra cần kỳ vọng | Vì sao? |
| --- | --- | --- |
| `NO_DUPLICATE_POSTINGS` đo 1 thay vì 0 | `BLOCKED_MANDATORY` | So `EQ 0` thất bại |
| Thiếu measurement `NO_DUPLICATE_POSTINGS` | `INDETERMINATE` | Gate kỳ vọng vẫn tồn tại, đo chưa xong |
| `scanned_n=99000` so expected 100000 | `INDETERMINATE` | Không đủ coverage để xác nhận 0 lỗi |
| Measurement rule `2.0.0`, expected `2.1.0` | `INDETERMINATE` | Phiên bản evaluator không khớp |
| Measurement `metric_unit=NULL` | `INDETERMINATE` | Không xác minh cùng đơn vị |
| `NOT_APPLICABLE` không có scope evidence | `INDETERMINATE` | Không được bỏ gate vô căn cứ |
| Mọi gate PASS nhưng thiếu dimension accuracy | `INDETERMINATE` | Không tính score đủ chiều |
| Mọi gate PASS, điểm 94,99, floor 95 | `BELOW_SCORE_FLOOR` | Score floor là ràng buộc riêng |
| Mọi gate PASS, điểm 98,47, manifest RUNNING | `INDETERMINATE` | Nguồn chưa chốt |
| Một FAIL và một measurement thiếu | `BLOCKED_MANDATORY`, báo pending cùng lúc | Fail đã đủ chặn, còn điều chưa đánh giá |

**Cách thử an toàn:** Các thay đổi bảng ở cột trái chỉ là **scenario tests**; tạo **run/snapshot/measurements phiên bản thử mới**, không ghi `UPDATE` trực tiếp vào run v1 đã chốt. Nếu muốn tự động hóa test, dùng transaction rollback trong database test hoặc fixtures riêng có những `run_id` khác nhau.

### 14.2. Phân tích điểm khác biệt giữa gate-level và release-level

Query này vẫn có một số **giả định có chủ đích**:

1. `dq_run_expected_gates` đã được tạo **đúng, đủ** từ policy ký duyệt; chỉ kiểm `gate_manifest_state='FINALIZED'` không chứng minh bảng manifest không bị chỉnh sửa trái phép.
2. `scanned_n=expected_scanned_n` chứng minh **đủ số lượng theo metadata**, chưa chứng minh toàn bộ danh tính record đúng; cần source locator/hash/checksum hoặc bằng chứng manifest ở lớp source.
3. `dimension_scores` được tính bởi evaluator đúng phiên bản và đúng grain; trong production phải so với manifest rule dimensions và reference versions, không chỉ tham số `score_pct`.
4. Policy giả định **mọi gate bắt buộc thuộc cùng một data product/release scope**. Khi một snapshot có nhiều tenant/merchant với policy khác nhau, cần quyết định **theo partition** rồi tổng hợp theo hợp đồng, không dùng một ngưỡng chung sai phạm vi.
5. Query là **bộ đánh giá eligibility** chứ không tự publish. Nếu cần approval thủ công/waiver hợp lệ, kiểm tra ở bước release riêng.
6. `g.failed_gates>0` ưu tiên dù run chưa finalized. Đây là lựa chọn **fail-closed** để tránh phát hành; record-level evidence có thể tiếp tục được hoàn thiện. Không được nhầm nó với kết luận rằng **mọi gate còn lại** đã được chốt.

## 15. PostgreSQL: đo gate thực tế trên tập dữ liệu

Để thấy một số đo `0` hay `1` hình thành như thế nào, dùng một tập ledger **giả lập và nhỏ**. Từ `active posting` ta đếm **số nhóm trùng khóa** và **số dòng trong nhóm trùng** riêng:

```sql
WITH source_records (
    tenant_id, ledger_id, posting_id, posting_state
) AS (
    VALUES
        ('T1','L1','P-001','ACTIVE'),
        ('T1','L1','P-002','ACTIVE'),
        ('T1','L1','P-002','ACTIVE'),
        ('T1','L1','P-003','REVERSED'),
        ('T2','L1','P-002','ACTIVE')
),
eligible AS (
    SELECT tenant_id, ledger_id, posting_id
    FROM source_records
    WHERE posting_state = 'ACTIVE'
),
duplicate_groups AS (
    SELECT
        tenant_id, ledger_id, posting_id,
        COUNT(*) AS rows_in_group
    FROM eligible
    GROUP BY tenant_id, ledger_id, posting_id
    HAVING COUNT(*) > 1
)
SELECT
    (SELECT COUNT(*) FROM eligible)
        AS scanned_active_postings,
    COUNT(*) AS duplicate_group_count,
    COALESCE(SUM(rows_in_group),0)
        AS rows_in_duplicate_groups,
    COALESCE(SUM(rows_in_group - 1),0)
        AS surplus_rows_from_groups
FROM duplicate_groups;
```

**Kết quả:**

- `scanned_active_postings=4` (3 thuộc T1 và 1 thuộc T2).
- `duplicate_group_count=1`: nhóm `(T1,L1,P-002)`.
- `rows_in_duplicate_groups=2`.
- `surplus_rows_from_groups=1`.

**Ý nghĩa:** Số **nhóm trùng** khác số **dòng nằm trong nhóm trùng** và số **dòng dư**. Gate phải chọn đúng metric name. Cùng posting ID `P-002` ở tenant T2 **không** bị coi trùng với tenant T1 nếu namespace bao gồm tenant. Record `REVERSED` không ở tập ACTIVE nên không phải duplicate active posting theo hợp đồng ví dụ.

**Ràng buộc kiểm toán:** Tập dữ liệu nguồn ví dụ chưa có `source_snapshot_id` hoặc manifest/record version. Trong production, `eligible` phải xuất phát từ **snapshot đã chốt**, kiểm tra nguồn và row-count, không chỉ một truy vấn trên bảng current vốn có thể thay đổi trong lúc quét.

### 15.1. Ví dụ gate completeness ở cấp trường

```sql
WITH source_records (
    payment_id, beneficiary_account_id, state
) AS (
    VALUES
        ('P1','ACCT-001','FINALIZED'),
        ('P2',NULL,'FINALIZED'),
        ('P3','ACCT-003','REVERSED'),
        ('P4','ACCT-004','FINALIZED')
),
eligible AS (
    SELECT *
    FROM source_records
    WHERE state='FINALIZED'
)
SELECT
    COUNT(*) AS expected_finalized_payments,
    COUNT(*) FILTER (
        WHERE beneficiary_account_id IS NULL
           OR BTRIM(beneficiary_account_id) = ''
    ) AS critical_account_missing_n,
    CASE
        WHEN COUNT(*) = 0 THEN 'NO_ELIGIBLE_RECORDS_REVIEW'
        WHEN COUNT(*) FILTER (
            WHERE beneficiary_account_id IS NULL
               OR BTRIM(beneficiary_account_id) = ''
        ) > 0 THEN 'FAIL'
        ELSE 'PASS'
    END AS account_gate_outcome
FROM eligible;
```

**Dự kiến:** 3 finalized payments, 1 thiếu tài khoản, outcome FAIL. Nhưng trong thực tế, `BTRIM` chỉ phát hiện ASCII spaces theo hợp đồng cụ thể; nếu account ID có Unicode vô hình hoặc chuẩn hóa khác, phải có rule validity/canonicalization phiên bản hóa trước đó. `NULL` từ raw cũng có thể do parser lỗi — cần giữ bằng chứng nguồn.

### 15.2. Gate tham chiếu và nguồn chưa sẵn sàng

Giả sử kiểm tra `foreign key` tới master data:

```sql
-- Pseudocode SQL quan hệ tham chiếu; thay bằng bảng thực tế đã có.
-- Nếu reference snapshot chưa finalized, KHÔNG chạy rồi PASS từ
-- một danh sách rỗng hoặc bảng tham chiếu đang cập nhật dở.
SELECT p.payment_id
FROM payments_finalized AS p
LEFT JOIN accounts_master_at_asof AS a
  ON a.account_id = p.beneficiary_account_id
 AND a.reference_snapshot_id = 'accounts-20261210-final'
WHERE p.source_snapshot_id = 'payments-20261209-v2'
  AND p.state = 'FINALIZED'
  AND a.account_id IS NULL;
```

**Đây là mẫu truy vấn minh họa, không runnable với schema mục 11** vì `payments_finalized` và `accounts_master_at_asof` chưa được tạo. Trước khi dùng kết quả, hệ thống phải xác minh **reference snapshot tồn tại, đầy đủ, đã final và đúng hiệu lực**. Nếu không, outcome là `REFERENCE_NOT_READY`, không coi tất cả giao dịch là orphan hoặc không orphan.

### 15.3. Cách xử lý một kỳ rỗng

Một kỳ có **`expected_rows=0`** theo lịch đã được phê duyệt có thể hợp lệ (ví dụ ngày nghỉ đóng sổ). Nhưng `observed_rows=0` khi expected manifest chưa có **không** có nghĩa cùng tình huống.

| Kỳ | Expected manifest | Observed | Hành động |
| --- | --- | --- | --- |
| Kỳ đóng, nguồn xác nhận 0 dòng | `FINALIZED, expected=0` | 0 | Quyết định `NOT_APPLICABLE` hoặc `PASS_EMPTY` **theo policy** |
| Kỳ hoạt động, expected=2.000 | `FINALIZED` | 0 | `MISSING_DATA/FAIL` của completeness/timeliness |
| Chưa có manifest | `NOT_READY` | 0 | `INDETERMINATE` |
| Manifest lỗi, expected không đáng tin | `ERROR` | 2.000 | `INDETERMINATE` và điều tra nguồn |

Không tự lấy `COUNT(*)=0` làm PASS một quy tắc `no_errors` nếu **không biết đã kiểm trên tập đầu vào đầy đủ chưa**.

## 16. Java 17+: bộ quyết định gate vượt lên score có trọng số

Ví dụ Java dưới đây giữ các thành phần **policy**, **dimension results**, **gate expectations**, **gate measurements** tách rời và chỉ trả `ELIGIBLE_TO_PUBLISH` khi tất cả điều kiện bắt buộc được kiểm chứng.

**Thiết kế chủ đích:**

- Dimension score nằm trong `[0,100]`; trọng số là `BigDecimal` và tổng đúng 1; phiên bản evaluator của mỗi dimension phải trùng policy.
- Gate có `Applicability` và expected scanned count. `NOT_APPLICABLE` chỉ hợp lệ khi có bằng chứng rõ; `UNKNOWN` chặn kết luận.
- `MEASURED` **không** có nghĩa PASS — luôn so `observedValue` và `threshold` theo comparator.
- Nếu gate FAIL nhưng dimension score vẫn tính được, trả **cả score lẫn BLOCKED** để người vận hành có bức tranh đầy đủ.
- Nếu thiếu gate result, missing score, reference chưa chốt hoặc mismatch version/unit, trả `INDETERMINATE` (nếu chưa có FAIL nào).
- Hàm **không gọi API publish** và không sửa bản ghi nguồn; nó chỉ kết luận **eligibility** của một run với dữ liệu đã cho.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class MandatoryGatePriorityExample {
    enum Applicability {
        APPLIES, NOT_APPLICABLE, UNKNOWN
    }

    enum MeasurementState {
        MEASURED,
        NOT_EVALUATED,
        EVALUATION_ERROR,
        REFERENCE_NOT_READY,
        INCOMPLETE_EVIDENCE
    }

    enum Compare {
        EQ, LE, LT, GE, GT
    }

    enum GateDecision {
        PASS, FAIL, INDETERMINATE, NOT_APPLICABLE
    }

    record ReleaseContext(
        String runId,
        String snapshotId,
        String policyVersion,
        boolean runFinalized,
        boolean sourceManifestFinalized,
        boolean gateManifestFinalized,
        boolean policyApproved,
        BigDecimal scoreFloorPct
    ) {}

    record DimensionSpec(
        String dimensionCode,
        BigDecimal weight,
        String scoreRuleVersion
    ) {}

    record DimensionResult(
        String dimensionCode,
        BigDecimal scorePct,
        long expectedUnits,
        long evaluatedUnits,
        String scoreRuleVersion,
        String evidenceRef
    ) {}

    record GateSpec(
        String gateId,
        String ruleVersion,
        Applicability applicability,
        String applicabilityEvidenceRef,
        boolean required,
        Compare comparator,
        BigDecimal threshold,
        String metricUnit,
        long expectedScannedN
    ) {}

    record GateResult(
        String gateId,
        String ruleVersion,
        MeasurementState state,
        BigDecimal observedValue,
        String metricUnit,
        long scannedN,
        String evidenceRef
    ) {}

    record ReleaseDecision(
        String outcome,
        BigDecimal compositeScore,
        List<String> failedGateIds,
        List<String> indeterminateReasons,
        List<String> notApplicableGateIds,
        Map<String, GateDecision> gateOutcomes
    ) {}

    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static boolean compare(
        BigDecimal observed,
        BigDecimal threshold,
        Compare comparator
    ) {
        int relation = observed.compareTo(threshold);
        return switch (comparator) {
            case EQ -> relation == 0;
            case LE -> relation <= 0;
            case LT -> relation < 0;
            case GE -> relation >= 0;
            case GT -> relation > 0;
        };
    }

    static GateDecision checkGate(
        GateSpec spec, GateResult measurement
    ) {
        Objects.requireNonNull(spec);
        if (spec.applicability() == Applicability.NOT_APPLICABLE) {
            // N/A phải là quyết định có căn cứ; measurement trên
            // gate N/A cần được xem là conflict cấu hình.
            return hasText(spec.applicabilityEvidenceRef())
                && measurement == null
                ? GateDecision.NOT_APPLICABLE
                : GateDecision.INDETERMINATE;
        }
        if (spec.applicability() != Applicability.APPLIES
                || !hasText(spec.applicabilityEvidenceRef())
                || spec.expectedScannedN() <= 0
                || spec.threshold() == null
                || spec.comparator() == null
                || !hasText(spec.metricUnit())) {
            return GateDecision.INDETERMINATE;
        }
        if (measurement == null
                || measurement.state() != MeasurementState.MEASURED
                || !Objects.equals(
                    measurement.gateId(), spec.gateId()
                )
                || !Objects.equals(
                    measurement.ruleVersion(), spec.ruleVersion()
                )
                || !Objects.equals(
                    measurement.metricUnit(), spec.metricUnit()
                )
                || measurement.observedValue() == null
                || measurement.scannedN() != spec.expectedScannedN()
                || !hasText(measurement.evidenceRef())) {
            return GateDecision.INDETERMINATE;
        }
        return compare(
            measurement.observedValue(),
            spec.threshold(),
            spec.comparator()
        ) ? GateDecision.PASS : GateDecision.FAIL;
    }

    static BigDecimal validatedCompositeScore(
        List<DimensionSpec> policyDimensions,
        Map<String, DimensionResult> results
    ) {
        if (policyDimensions == null
                || policyDimensions.isEmpty()
                || results == null) {
            return null;
        }
        Set<String> expectedNames = new HashSet<>();
        BigDecimal weightSum = BigDecimal.ZERO;
        BigDecimal weightedScore = BigDecimal.ZERO;

        for (DimensionSpec spec : policyDimensions) {
            if (spec == null
                    || !hasText(spec.dimensionCode())
                    || spec.weight() == null
                    || spec.weight().signum() < 0
                    || spec.weight().compareTo(
                        BigDecimal.ONE
                    ) > 0
                    || !hasText(spec.scoreRuleVersion())
                    || !expectedNames.add(spec.dimensionCode())) {
                return null; // Policy trùng/không hợp lệ.
            }
            DimensionResult result =
                results.get(spec.dimensionCode());
            if (result == null
                    || !Objects.equals(
                        result.dimensionCode(), spec.dimensionCode()
                    )
                    || !Objects.equals(
                        result.scoreRuleVersion(),
                        spec.scoreRuleVersion()
                    )
                    || result.scorePct() == null
                    || result.scorePct().signum() < 0
                    || result.scorePct().compareTo(
                        new BigDecimal("100")
                    ) > 0
                    || result.expectedUnits() <= 0
                    || result.evaluatedUnits()
                        != result.expectedUnits()
                    || !hasText(result.evidenceRef())) {
                return null;
            }
            weightSum = weightSum.add(spec.weight());
            weightedScore = weightedScore.add(
                spec.weight().multiply(result.scorePct())
            );
        }
        // Không cho score thừa hoặc thiếu chiều đã quy định.
        if (weightSum.compareTo(BigDecimal.ONE) != 0
                || !results.keySet().equals(expectedNames)) {
            return null;
        }
        return weightedScore; // Chưa làm tròn trước khi so floor.
    }

    static ReleaseDecision evaluate(
        ReleaseContext ctx,
        List<DimensionSpec> dimensions,
        Map<String, DimensionResult> dimensionResults,
        List<GateSpec> expectedGates,
        Map<String, GateResult> measuredGates
    ) {
        Objects.requireNonNull(ctx);
        Objects.requireNonNull(expectedGates);
        Objects.requireNonNull(measuredGates);

        List<String> failed = new ArrayList<>();
        List<String> unknown = new ArrayList<>();
        List<String> notApplicable = new ArrayList<>();
        Map<String, GateDecision> gateStates = new HashMap<>();
        Set<String> seenGateIds = new HashSet<>();
        int requiredCount = 0;

        for (GateSpec gate : expectedGates) {
            if (gate == null || !hasText(gate.gateId())
                    || !seenGateIds.add(gate.gateId())) {
                unknown.add("INVALID_GATE_MANIFEST");
                continue;
            }
            if (!gate.required()) {
                // Optional warnings được quản lý riêng.
                continue;
            }
            requiredCount++;
            GateDecision result = checkGate(
                gate, measuredGates.get(gate.gateId())
            );
            gateStates.put(gate.gateId(), result);
            switch (result) {
                case FAIL -> failed.add(gate.gateId());
                case INDETERMINATE -> unknown.add(
                    "UNREADY_GATE:" + gate.gateId()
                );
                case NOT_APPLICABLE ->
                    notApplicable.add(gate.gateId());
                case PASS -> { /* PASS có evidence */ }
            }
        }
        if (requiredCount == 0) {
            unknown.add("NO_REQUIRED_GATES_IN_MANIFEST");
        }
        for (String measuredId : measuredGates.keySet()) {
            if (!seenGateIds.contains(measuredId)) {
                unknown.add("UNEXPECTED_GATE_RESULT:" + measuredId);
            }
        }

        if (!ctx.runFinalized()) {
            unknown.add("RUN_NOT_FINALIZED");
        }
        if (!ctx.sourceManifestFinalized()) {
            unknown.add("SOURCE_MANIFEST_NOT_FINALIZED");
        }
        if (!ctx.gateManifestFinalized()) {
            unknown.add("GATE_MANIFEST_NOT_FINALIZED");
        }
        if (!ctx.policyApproved()) {
            unknown.add("POLICY_NOT_APPROVED");
        }
        if (!hasText(ctx.runId())
                || !hasText(ctx.snapshotId())
                || !hasText(ctx.policyVersion())) {
            unknown.add("INVALID_RUN_CONTEXT");
        }

        BigDecimal score = validatedCompositeScore(
            dimensions, dimensionResults
        );
        if (score == null) {
            unknown.add("DIMENSION_SCORE_NOT_READY");
        }
        if (ctx.scoreFloorPct() == null
                || ctx.scoreFloorPct().signum() < 0
                || ctx.scoreFloorPct().compareTo(
                    new BigDecimal("100")
                ) > 0) {
            unknown.add("INVALID_SCORE_FLOOR");
        }

        // Không dùng score hoặc pending để che FAIL.
        String overall;
        if (!failed.isEmpty()) {
            overall = "BLOCKED_MANDATORY";
        } else if (!unknown.isEmpty()) {
            overall = "INDETERMINATE";
        } else if (score.compareTo(ctx.scoreFloorPct()) < 0) {
            overall = "BELOW_SCORE_FLOOR";
        } else {
            overall = "ELIGIBLE_TO_PUBLISH";
        }

        return new ReleaseDecision(
            overall,
            score,
            List.copyOf(failed),
            List.copyOf(unknown),
            List.copyOf(notApplicable),
            Map.copyOf(gateStates)
        );
    }

    public static void main(String[] args) {
        ReleaseContext context = new ReleaseContext(
            "payment-release-run-v1",
            "payments-20261209-v2",
            "FINANCE_RELEASE_V4",
            true, true, true, true,
            new BigDecimal("95.00")
        );

        List<DimensionSpec> dimensions = List.of(
            new DimensionSpec(
                "completeness", new BigDecimal("0.20"), "c-v3"
            ),
            new DimensionSpec(
                "validity", new BigDecimal("0.20"), "v-v2"
            ),
            new DimensionSpec(
                "accuracy", new BigDecimal("0.20"), "a-v1"
            ),
            new DimensionSpec(
                "consistency", new BigDecimal("0.15"), "co-v2"
            ),
            new DimensionSpec(
                "uniqueness", new BigDecimal("0.15"), "u-v4"
            ),
            new DimensionSpec(
                "timeliness", new BigDecimal("0.10"), "t-v3"
            )
        );

        Map<String, DimensionResult> scores = Map.of(
            "completeness", new DimensionResult(
                "completeness", new BigDecimal("99.0"),
                100000,100000,"c-v3","restricted:c"
            ),
            "validity", new DimensionResult(
                "validity", new BigDecimal("100.0"),
                100000,100000,"v-v2","restricted:v"
            ),
            "accuracy", new DimensionResult(
                "accuracy", new BigDecimal("97.0"),
                100000,100000,"a-v1","restricted:a"
            ),
            "consistency", new DimensionResult(
                "consistency", new BigDecimal("98.0"),
                100000,100000,"co-v2","restricted:co"
            ),
            "uniqueness", new DimensionResult(
                "uniqueness", new BigDecimal("99.8"),
                100000,100000,"u-v4","restricted:u"
            ),
            "timeliness", new DimensionResult(
                "timeliness", new BigDecimal("96.0"),
                100000,100000,"t-v3","restricted:t"
            )
        );

        List<GateSpec> gates = List.of(
            new GateSpec(
                "NO_DUPLICATE_POSTINGS", "2.1.0",
                Applicability.APPLIES,
                "restricted:active-postings-scope",
                true, Compare.EQ,
                BigDecimal.ZERO, "GROUP_COUNT", 100000
            ),
            new GateSpec(
                "LEDGER_BALANCED", "1.4.0",
                Applicability.APPLIES,
                "restricted:ledger-scope",
                true, Compare.EQ,
                BigDecimal.ZERO, "MINOR_UNITS", 100000
            )
        );

        Map<String, GateResult> measurements = Map.of(
            "NO_DUPLICATE_POSTINGS", new GateResult(
                "NO_DUPLICATE_POSTINGS", "2.1.0",
                MeasurementState.MEASURED, BigDecimal.ONE,
                "GROUP_COUNT", 100000, "restricted:duplicates"
            ),
            "LEDGER_BALANCED", new GateResult(
                "LEDGER_BALANCED", "1.4.0",
                MeasurementState.MEASURED, BigDecimal.ZERO,
                "MINOR_UNITS", 100000, "restricted:ledger"
            )
        );

        ReleaseDecision result = evaluate(
            context, dimensions, scores, gates, measurements
        );
        System.out.println(
            "Score = " + result.compositeScore()
                .setScale(2, RoundingMode.HALF_UP)
        ); // Score = 98.47
        System.out.println(
            "Outcome = " + result.outcome()
        ); // Outcome = BLOCKED_MANDATORY
        System.out.println(
            "Failed gates = " + result.failedGateIds()
        ); // [NO_DUPLICATE_POSTINGS]

        // Kết quả là eligibility, KHÔNG tự gọi publish API.
    }
}
```

### 16.1. Các bất biến quan trọng trong Java

1. **Gate nào chưa có measurement:** `measuredGates.get(gateId)=null` ⇒ `INDETERMINATE`. Không thể bỏ nó khỏi danh sách bằng cách lấy `measuredGates.keySet()` làm kỳ vọng.
2. **Gate nào đo thiếu:** `scannedN != expectedScannedN` ⇒ `INDETERMINATE`, ngay cả khi `observedValue=0`.
3. **Thiếu score:** `validatedCompositeScore` trả `null`, không renormalize các chiều còn lại.
4. **Lỗi gate có quyền ưu tiên:** `failed` không rỗng ⇒ `BLOCKED_MANDATORY` dù score đạt 98,47 hay policy chưa có một dependency khác.
5. **Điểm không được làm tròn sớm:** `BigDecimal.compareTo` sử dụng giá trị thô, `setScale` chỉ dành cho hiển thị.
6. **N/A có evidence:** một gate chỉ được loại khỏi tập applicable khi `Applicability.NOT_APPLICABLE` có chứng cứ; measurement phát sinh trái ngữ nghĩa N/A được coi là chưa ổn định, cần review.
7. **Thiếu gate manifest:** `requiredCount==0` ⇒ `INDETERMINATE`. Production cần so **manifest hash/chữ ký policy** với bản đã phê duyệt, không chỉ đếm hàng.
8. **Unexpected measurements:** xuất hiện gate đo không có trong danh mục ⇒ đánh dấu `UNEXPECTED_GATE_RESULT`, tránh tự dùng kết quả evaluator không thuộc policy.

### 16.2. Một giới hạn nhỏ nhưng rất quan trọng

Java ví dụ **không tự chứng minh** rằng `100000` records đã được quét thật, rằng ID evidence resolve được, hoặc rằng source manifest đủ chính xác. Những điều này cần **kiểm tra hạ tầng và lineage**. Một program có thể tính logic đúng trên **đầu vào bị giả mạo hoặc khuyết**; đó không phải đảm bảo toàn bộ data product đáng tin.

Trong production, thêm:

- `source_snapshot_id`, `as_of`, `valid_from/to` và versioned references vào context/gate result.
- Bảng danh mục policy được phê duyệt bằng quyền/chữ ký; không để evaluator tự viết lại `required`.
- Kiểm tra kết quả mâu thuẫn giữa nhiều attempts, transaction/outbox và audit append-only.
- Logic `NOT_APPLICABLE` từ reference scope có chữ ký/evidence và time validity, thay vì caller tự chuyển enum.
- Waiver chỉ qua một **policy exception evaluator** có quyền riêng, không phải đổi `GateDecision.FAIL` thành PASS trong code.

## 17. Kiểm soát đa cấp: record gates, partition gates và product gates

Trong pipeline lớn, dùng một `SELECT gate_count FROM snapshot` duy nhất có thể quá thô. Có thể chia:

```mermaid
flowchart TD
    A["Raw/source manifests"] --> B["Record-level rules"]
    B --> C["Record FAIL => quarantine/blocked member"]
    B --> D["Record PASS => eligible subset"]
    C --> E["Partition-level coverage and reconciliation"]
    D --> E
    E --> F{"Partition gates PASS?"}
    F -->|"Không"| G["Partition BLOCKED / NOT_READY"]
    F -->|"Có"| H["Dataset-level expected periods / uniqueness"]
    H --> I{"Dataset gates PASS?"}
    I -->|"Không"| J["Dataset BLOCKED / NOT_READY"]
    I -->|"Có"| K["Dimension scores + policy floor"]
    K --> L{"Data product dependencies + approval?"}
    L -->|"Không"| M["Release NOT_READY"]
    L -->|"Có"| N["ELIGIBLE_TO_PUBLISH"]
```

**Lưu ý ranh giới:** Khi quarantine record thất bại, các phép **coverage, completeness, reconciliation và timeliness** phải xét đúng **toàn bộ tập kỳ vọng**, không chỉ tập record PASS. Nếu đơn vị lỗi bị loại khỏi đối soát tiền, một batch có thể trông “balanced” giả vì những dòng khó đã biến mất.

### 17.1. Thiết kế các gate chuyển tầng

| Tầng | Gate | Nếu FAIL | Nếu thiếu đánh giá |
| --- | --- | --- | --- |
| Raw ingest | `EXPECTED_SOURCE_MANIFEST_COMPLETE` | Chặn công bố tập thiếu | `NOT_READY` |
| Record | `CRITICAL_FIELDS_VALID` | Quarantine bản ghi (nếu policy cho phép) | Pending record, không publish như PASS |
| Partition | `SOURCE_OUTPUT_COUNT_RECONCILED` | Chặn partition | Pending partition |
| Partition | `CURRENCY_BALANCE_DELTA_EQ_ZERO` | Chặn partition/currency | Reference not ready |
| Dataset | `ALL_REQUIRED_PARTITIONS_FINALIZED` | Chặn dataset | Missing expected periods |
| Dataset | `ACTIVE_POSTING_KEY_UNIQUE` | Chặn dataset | Full scan chưa xong |
| Data product | `ALL_DEPENDENCY_DATASETS_APPROVED` | Chặn release | Chờ snapshot upstream |

Nếu một partition FAIL, **không nên gộp kết luận dataset theo số partition PASS/total** khi chính sách yêu cầu **tất cả** partition pass. Gate `ALL` có ngữ nghĩa **phép hội**, không phải điểm trung bình.

### 17.2. Phạm vi hợp lệ của “partial release”

Một số data product cho phép:

```text
Release scope:
    country=VN, source=A, partitions=2026-12-09 only
Excluded:
    source=B pending reconciliation
```

Để hợp lệ, phải:

1. Cấp **snapshot/release ID riêng** cho phần được công bố.
2. Công bố **scope rõ ràng**, không đặt tên như thể đây là toàn bộ kỳ.
3. Đối soát số kỳ, nguồn và record bị loại.
4. Bảo đảm downstream không tự dùng partial snapshot cho quyết định yêu cầu full coverage.
5. Ghi policy và phê duyệt ngoại lệ nếu có, không đổi `FAIL` thành `PASS` ở bản gốc.

Với sản phẩm ledger đóng sổ cần toàn bộ nguồn, partial release có thể **bị cấm hoàn toàn**. Khả năng chia partition không có nghĩa là quyền sử dụng dữ liệu thiếu.

## 18. Chỉ số theo dõi gate, score và quyết định phát hành

Một dashboard chỉ hiển thị **điểm trung bình 98,47** có thể bỏ qua những lỗi quan trọng nhất. Cần tối thiểu ba khu vực: **điểm theo chiều**, **tình trạng gate bắt buộc** và **khả năng phát hành**.

| Chỉ số | Định nghĩa | Vì sao cần? |
| --- | --- | --- |
| `weighted_score_raw` | Điểm tổng chưa làm tròn theo bộ trọng số có version | Diễn giải xu hướng, kiểm floor đúng |
| `dimension_score_d` | Điểm mỗi chiều với mẫu số và rule version | Tránh score chung che nguồn lỗi |
| `expected_dimension_n` | Số chiều policy yêu cầu | Nhận biết cấu hình thiếu |
| `ready_dimension_n` | Số chiều đo đủ coverage và evidence | Không tính score khi thiếu chiều |
| `expected_required_gate_n` | Số gate bắt buộc đã được resolve vào manifest | **Mẫu số độc lập với kết quả chạy** |
| `applicable_gate_n` | Gate có áp dụng, trừ N/A hợp lệ | Mẫu số để tính tỷ lệ gate áp dụng |
| `passed_gate_n` | Gate applicable đã PASS | Không đại diện cho toàn bộ độ an toàn khi gate khác chưa chạy |
| `failed_gate_n` | Gate bắt buộc đã FAIL | **Bất kỳ FAIL nào** có thể chặn |
| `indeterminate_gate_n` | Gate cần kiểm nhưng chưa kết luận | Bảo vệ fail-closed |
| `not_applicable_gate_n` | Gate có kết luận N/A có bằng chứng | Tránh báo thừa PASS |
| `mandatory_coverage` | `(pass+fail)/applicable` khi denominator >0 | Biết bao nhiêu gate applicable đã kết luận |
| `record_rule_coverage` | Record versions được kiểm / expected trong mỗi rule | Tránh metric 0 lỗi trên quét thiếu |
| `data_product_release_state` | BLOCKED/INDETERMINATE/ELIGIBLE/PUBLISHED | Tránh đọc điểm thành quyền phát hành |
| `blocked_release_count` | Số release attempts bị gate chặn | Theo dõi hiệu quả kiểm soát và sự cố |
| `gate_failure_by_source` | Failure theo source/tenant/rule/version | Khoanh vùng lỗi đúng nơi |
| `time_to_resolve_gate` | Thời gian từ phát hiện tới xử lý được duyệt | Theo dõi backlog/SLA |
| `approved_exception_count` | Số ngoại lệ có thẩm quyền và scope | Kiểm nguy cơ “waiver bừa bãi” |
| `unexpected_gate_results` | Kết quả không thuộc policy manifest | Phát hiện cấu hình/evaluator sai |
| `policy_version_distribution` | Tỷ lệ releases theo policy version | Nhìn thay đổi cách đo, tránh so nhầm |

### 18.1. Đo coverage không bị đánh lừa

Giả sử có **10 gate applicable**:

```text
PASS:              8
FAIL:              1
INDETERMINATE:     1
NOT_APPLICABLE:    2 gate khác, có bằng chứng
Expected gates:   12
Applicable gates: 10
```

\[
\mathrm{MandatoryCoverage}
=\frac{8+1}{10}=90\%.
\]

**Kết luận release là BLOCKED**, không phải “9/10 gate đạt” và càng không phải “90% chất lượng”. Có một gate FAIL, một gate còn chưa đủ bằng chứng. Khi hiển thị dashboard, cần ghi **cả 12 expected, 10 applicable, 8 pass, 1 fail, 1 indeterminate, 2 N/A** để không trộn các mẫu số.

### 18.2. Chỉ số score và gate có thể dịch khác chiều

Một lần cập nhật policy thêm gate mới có thể:

- Giữ `weighted_score` không đổi.
- Tăng `expected_required_gate_n` từ 10 lên 11.
- Gate mới phát hiện 2 vi phạm đã tồn tại.
- Tăng số release bị BLOCKED dù dữ liệu nguồn không đổi.

Đó có thể là **phát hiện rủi ro tốt hơn** chứ không phải dữ liệu đột ngột xuống cấp. Ngược lại, đổi trọng số làm điểm tăng từ 95 lên 98 không có nghĩa lỗi nghiệp vụ giảm. Khi so lịch sử phải theo **policy version và metric definition**, hoặc chạy **shadow evaluation** hai policy trên cùng snapshot để phân biệt tác động của nguồn và cách đo.

### 18.3. Khi nào cảnh báo?

| Tín hiệu | Hành động |
| --- | --- |
| `failed_gate_n > 0` trên non-waivable rule | Chặn publish, tạo incident có severity phù hợp |
| Mandatory gate thiếu/ERROR quá deadline | NOT_READY, cảnh báo hạ tầng hoặc source |
| `expected_gate_n=0` ngoài policy cho phép | Chặn và điều tra mất manifest/config |
| Score cao nhưng một gate FAIL | Gắn nhãn **HIGH_SCORE_BLOCKED** để chống hiểu nhầm |
| Nhiều N/A mới xuất hiện | Kiểm tra thay đổi scope và bằng chứng N/A |
| Tỷ lệ waiver tăng | Governance review và kiểm tra dấu hiệu lách gate |
| Điểm giảm nhưng gate vẫn PASS | Theo dõi cải thiện, score floor và impact |
| Gate FAIL lặp cùng source/producer release | Gom incident, ưu tiên điều tra producer |

**Tránh alert storm:** Có thể nhóm các lỗi giống nhau theo `(gate_id,policy_version,source,partition,as_of,reason_code)` nhưng phải giữ đường dẫn tới **từng record version lỗi** trong kho evidence đủ quyền.

## 19. Quy trình xử lý khi điểm cao nhưng gate thất bại

### 19.1. Luồng quyết định và khắc phục

```mermaid
flowchart TD
    A["Finalized source snapshot và policy"] --> B["Compute dimensions + mandatory gates"]
    B --> C["Join expected gate manifest với actual outcomes"]
    C --> D{"Mandatory FAIL?"}
    D -->|"Có"| E["BLOCKED_MANDATORY"]
    D -->|"Không"| F{"Mandatory unknown/error?"}
    F -->|"Có"| G["INDETERMINATE / NOT_READY"]
    F -->|"Không"| H{"Score valid và >= floor?"}
    H -->|"Không hợp lệ"| G
    H -->|"Dưới floor"| I["BELOW_SCORE_FLOOR"]
    H -->|"Đạt"| J["Approval + release eligibility"]
    E --> K["Quarantine/incident + source evidence"]
    G --> L["Retry missing dependency / fix evaluator"]
    K --> M["Owner xác minh nguyên nhân + tác động"]
    L --> M
    I --> M
    M --> N["Repair source/policy by approved process"]
    N --> O["New snapshot/run; re-evaluate ALL required gates"]
    O --> C
    J --> P["Publish separately with audit + manifest"]
```

**Không “sửa” kết quả gate bằng cách chỉnh số `observed_value` về 0.** Sửa phải xảy ra ở **dữ liệu nguồn hoặc logic đã được phê duyệt**, tạo version/run mới, giữ lịch sử trước/sau và đối soát downstream.

### 19.2. Tình huống: duplicate posting ở ledger

Run `R1`:

```text
Dataset snapshot: payments-20261209-v2
Weighted score:   98.47
Duplicate groups: 1 (FAIL; threshold 0)
Ledger balance:   0 (PASS)
Release:          BLOCKED_MANDATORY
```

Quy trình xử lý đề xuất:

1. **Khoanh vùng và ngăn phát hành** snapshot R1. Gắn reason code và evidence refs đúng group key.
2. **Truy hồi raw và lineage** của cả hai postings: cùng event bị retry hay hai giao dịch khác nhau bị nhầm khóa? Đối chiếu source event IDs, recorded time, business grain và trạng thái.
3. **Không xóa một dòng chỉ vì nó “trông như trùng”.** Nếu hai record là phiên bản hợp lệ hoặc trạng thái reverse, chính rule cần được điều chỉnh đúng và phê duyệt.
4. Nếu phát hiện ingestion replay tạo posting dư: sửa logic idempotency/canonicalization và tạo **snapshot R2** với bản ghi đã xử lý đúng.
5. Chạy lại **toàn bộ mandatory gates**, không chỉ gate uniqueness; việc sửa trùng có thể tác động đến đối soát sum và timeliness.
6. So score và scope R1/R2; kiểm tra expected/actual manifest, record counts, duplicate groups và ledger balance.
7. Nếu R2 đủ điều kiện, ghi `supersedes_snapshot_id`, owner, evidence của correction, thông báo downstream từng dùng R1 nếu R1 đã bị lộ.

**Nếu không chứng minh được duplicate là lỗi** và cần đối chiếu thêm chứng từ, giữ trạng thái review/block theo policy thay vì quyết định dựa vào điểm tổng.

### 19.3. Tình huống: nguồn tham chiếu chưa chốt

```text
Score:             99.20
Critical currency: PASS
Ledger reference:  REFERENCE_NOT_READY
Missing periods:   PASS
Release:           INDETERMINATE
```

Khi reference ledger được chốt:

- Ghi chính xác `reference_snapshot_id`, cutoff/valid time, owner và version.
- Tạo evaluation/run hợp lệ mới; không sửa lịch sử `REFERENCE_NOT_READY` thành `PASS`.
- Nếu đối soát có chênh lệch, chuyển sang `BLOCKED_MANDATORY` và xử lý nguồn.
- Nếu đủ evidence và threshold đạt, mới tiếp tục score floor và approval.

### 19.4. Tình huống: score thấp nhưng các gate đều PASS

```text
Mandatory gates: all PASS
Weighted score:   93.00
Score floor:      95.00
Release:          BELOW_SCORE_FLOOR
```

Policy cho data product quan trọng có thể chặn tiếp. Policy cho thử nghiệm nội bộ có thể **cho phép release có phạm vi hạn chế** với approval và cảnh báo, nhưng phải là một phiên bản chính sách rõ, không mặc định bỏ floor khi người dùng muốn báo cáo nhanh.

## 20. Kiểm thử để tránh “điểm cao nhưng phát hành sai”

Một bộ test chất lượng nên kiểm tra **logic ưu tiên, tính đầy đủ của danh mục và chính xác ngưỡng**:

| Test | Input | Kết luận kỳ vọng |
| --- | --- | --- |
| T01 | Score 98,47, có gate FAIL | `BLOCKED_MANDATORY` |
| T02 | Score 100, gate FAIL | `BLOCKED_MANDATORY` |
| T03 | Score 100, 1 gate không có measurement | `INDETERMINATE` |
| T04 | Score 99, 1 gate `REFERENCE_NOT_READY` | `INDETERMINATE` |
| T05 | Score 98,47, 1 gate FAIL và 1 gate pending | `BLOCKED_MANDATORY`, giữ pending evidence |
| T06 | Không có expected mandatory gate | `INDETERMINATE`; không auto PASS |
| T07 | Gate `NOT_APPLICABLE` có bằng chứng, các gate còn lại PASS | Có thể `ELIGIBLE_TO_PUBLISH` nếu các điều kiện khác đạt |
| T08 | Gate `NOT_APPLICABLE` không có evidence | `INDETERMINATE` |
| T09 | Measurement `observed=0`, coverage 90/100 | `INDETERMINATE` |
| T10 | Measurement rule version lệch policy | `INDETERMINATE` |
| T11 | Comparator `GE 0.999`, observed `0.998996` | FAIL dù giao diện có thể hiển thị 99,90% |
| T12 | Comparator `GE 0.999`, observed chính xác `0.999` | PASS |
| T13 | Mọi gate PASS, thiếu score accuracy | `INDETERMINATE` |
| T14 | Mọi gate PASS, tổng weight `0,8` | `INDETERMINATE` |
| T15 | Mọi gate PASS, score 94,999, floor 95 | `BELOW_SCORE_FLOOR` |
| T16 | Mọi gate PASS, score 95 chính xác, floor 95 | `ELIGIBLE_TO_PUBLISH` |
| T17 | Mọi gate PASS, snapshot `RUNNING` | `INDETERMINATE` |
| T18 | Mọi gate PASS, nguồn manifest không finalized | `INDETERMINATE` |
| T19 | Một gate kiểm tra 0 lỗi trên 100 mẫu, policy yêu cầu full scan 10.000 | `INDETERMINATE` |
| T20 | Gate chính sách `EQ 0` mà metric là `NULL` | `INDETERMINATE`, không `PASS` |
| T21 | Gate có measured unit VND, policy muốn EUR | `INDETERMINATE`, không cộng tiền tệ |
| T22 | Một gate kết luận mâu thuẫn giữa hai attempts | `CONFLICTING_RESULTS` và chặn release |
| T23 | Một run có thêm measurement từ gate lạ | Cảnh báo `UNEXPECTED_GATE_RESULT` |
| T24 | Waiver non-waivable được thử dùng | Từ chối waiver, gate FAIL vẫn chặn |
| T25 | Tất cả gate PASS nhưng approval required chưa xong | Chỉ có eligibility kỹ thuật; chưa được `PUBLISHED` |
| T26 | Gate timeliness kỳ rỗng đã có chứng cứ hợp lệ | `N/A` hoặc PASS_EMPTY đúng theo policy |
| T27 | Quarantine một record rồi bỏ nó khỏi mẫu số source | Chặn/đánh cảnh báo coverage, không tuyên PASS giả |
| T28 | Rule version mới làm ngưỡng đổi nhưng source không đổi | Tạo policy version mới, shadow comparison |
| T29 | Duplicate key không phân biệt tenant | Test phát hiện sai grain, không dùng kết quả |
| T30 | Source reference còn pending nhưng sample score đẹp | `INDETERMINATE`, không bù bằng score |

### 20.1. Các bất biến nên viết thành assertion

```text
assert FAIL_mandatory_count > 0
       => release_decision == BLOCKED_MANDATORY

assert expected_gate_missing_result
       and FAIL_mandatory_count == 0
       => release_decision == INDETERMINATE

assert missing_required_dimension
       and FAIL_mandatory_count == 0
       => release_decision == INDETERMINATE

assert release_decision == ELIGIBLE_TO_PUBLISH
       => all applicable mandatory gates PASS
          and all required evidence ready
          and weighted score valid
          and score >= floor
          and snapshot/policy/manifest finalized

assert policy.gate_non_waivable && gate == FAIL
       => no exception can turn result into PASS
```

Đối với phép kiểm N/A, cần kiểm cả **bằng chứng applicability**. Đối với score dimension, cần kiểm cả **trọng số, score rule version, expected/evaluated scope và dữ liệu nguồn**. Một unit test chỉ kiểm giá trị `98,47` là chưa đủ chứng minh hệ thống phát hành an toàn.

### 20.2. Kiểm thử SQL–Java parity

Khi hai engine cùng chấm quality:

- Dùng **cùng fixtures** với `run_id`, policy version, expected gate manifest, measurements, score dimensions.
- Kiểm tra so ngưỡng bằng **NUMERIC/BigDecimal**, không chuyển đổi qua `double` rồi so tại biên.
- Đối chiếu trạng thái chi tiết từng gate trước khi đối chiếu release decision.
- Đối chiếu xử lý `NULL`, missing row, N/A, EVALUATION_ERROR, rule version và unit mismatch.
- Kiểm tra join không làm nhân bản measurement; kiểm tra UNIQUE key theo `run_id+gate_id`.
- Khi hai engine có logic không đồng nhất, báo **EVALUATOR_CONFLICT**, không chọn engine báo ít FAIL hơn.
- Giữ build fingerprint và source snapshot; test replay trên phiên bản dữ liệu đã chốt.

**Ý nghĩa của parity test:** Hai bản triển khai có thể cùng cho `weighted_score=98,47` nhưng khác nhau ở việc có phát hiện một gate thiếu kết quả hay không. Vì vậy, đối chiếu **quyết định và nguyên nhân chi tiết** quan trọng không kém đối chiếu con số cuối.

## 21. Bài tập thực hành

### 21.1. Tình huống dùng chung

Một data product `payment_ledger` có hai phiên bản snapshot theo thời gian. Policy `FINANCE_RELEASE_V4` yêu cầu:

- Bộ sáu dimension với các trọng số `(0,20;0,20;0,20;0,15;0,15;0,10)` tương ứng completeness, validity, accuracy, consistency, uniqueness, timeliness.
- `score_floor=95/100`.
- Gate G1: `duplicate_group_count EQ 0` trên mọi active postings ở grain `(tenant_id,ledger_id,posting_id)`.
- Gate G2: `absolute_balance_delta_minor EQ 0` trên mỗi currency partition đã chốt, với nguồn tham chiếu ledger đã FINALIZED.
- Gate G3: `critical_beneficiary_account_missing_n EQ 0` trên tất cả giao dịch đủ điều kiện.
- Gate G4: `required_periods_finalized=100%` theo lịch kỳ đã được phê duyệt.
- Tất cả các gate trên là **mandatory, non-waivable** trong chính sách này.
- Manifest source và expected gates phải được chốt; mỗi gate cần bằng chứng đầy đủ và đúng phiên bản.

Giả sử các dimension scores của snapshot R1:

| Dimension | Score |
| --- | ---: |
| Completeness | 99,0 |
| Validity | 100,0 |
| Accuracy | 97,0 |
| Consistency | 98,0 |
| Uniqueness | 99,8 |
| Timeliness | 96,0 |

Đánh giá gate R1:

| Gate | Trạng thái | Quan sát |
| --- | --- | --- |
| G1 | MEASURED | 1 duplicate group |
| G2 | MEASURED | 0 minor units, đủ currencies |
| G3 | MEASURED | 0 missing critical accounts |
| G4 | REFERENCE_NOT_READY | Lịch kỳ nguồn chưa finalized |

### 21.2. Câu hỏi

1. Tính điểm có trọng số của R1. Nếu chỉ có một rule `score≥95`, hệ thống sẽ đưa ra kết luận gì? Vì sao kết luận đó chưa an toàn?
2. Tính trạng thái của G1, G2, G3, G4. Kết luận release R1 là gì theo thứ tự ưu tiên? Có cần ghi các gate chưa đánh giá trong evidence không?
3. Một kỹ sư đề xuất `score=98,47≥95` nên “bỏ qua một nhóm duplicate”. Bạn phản biện thế nào theo grain và nguy cơ downstream?
4. Giả sử G1 đã được sửa trong **run R2**, nhưng G4 vẫn `REFERENCE_NOT_READY`. Score R2 vẫn 98,47. Outcome release phù hợp là gì?
5. Giả sử cả G1–G4 đã PASS, nhưng score R2 chỉ là 93/100. Đây là lỗi gate hay không đạt score floor? Có được tự chuyển score floor từ 95 về 90 trong cùng run không?
6. Nếu G4 chứng minh `NOT_APPLICABLE` do data product **không có kỳ expected** theo hợp đồng, cần bằng chứng gì? Nếu chỉ do rule chưa chạy, có được N/A không?
7. Nếu chính sách đòi tất cả 4 mandatory gate, nhưng bảng `gate_results` chỉ có 3 hàng PASS, vì sao `COUNT(*) FILTER(WHERE outcome='PASS')=3` không đủ để kết luận mọi gate đạt?
8. Trong 10.000 giao dịch, `beneficiary_account_id` có 9.991 giá trị hợp lệ và 9 giá trị thiếu. Completeness của field đó là bao nhiêu? Gate G3 `missing_n EQ 0` có đạt không?
9. Nếu một rule coverage phải đạt ít nhất 99,9% và tỷ lệ thực là 99,8996%, giao diện làm tròn hai chữ số có thể hiển thị 99,90%. Có nên PASS không? Vì sao?
10. Một mẫu SRS 100 record không thấy duplicate, trong khi snapshot có 100.000 record. Nếu G1 yêu cầu FULL_CENSUS, có thể dùng số 0 mẫu để PASS không?
11. Với score dimension accuracy thiếu hoàn toàn nhưng các chiều khác rất cao, nên renormalize trọng số trên 0,80 còn lại hay trả `INDETERMINATE_SCORE`?
12. Nếu số source expected=2 nhưng một source thiếu, trong khi tất cả dữ liệu đã nạp của source còn lại đạt, gate tổng thể cần xử lý thế nào?
13. Gate G2 kiểm soát VND và EUR. Nếu VND lệch +1.000.000 minor units, EUR lệch -1.000.000 minor units, tổng số học bằng 0. Có thể PASS bằng cách cộng hai số đó không?
14. Phân biệt `FAIL`, `EVALUATION_ERROR` và `NOT_APPLICABLE`. Vì sao ba trạng thái không được gộp vào một boolean?
15. Phân biệt `NOT_APPLICABLE` với một waiver được duyệt có thời hạn. Một gate non-waivable có được chuyển thành PASS bằng waiver không?
16. Một record lỗi bị quarantine làm output có 99.999/100.000 record. Nếu data product cần full coverage, có thể tính G1 trên 99.999 record rồi nói toàn bộ snapshot đã đạt không?
17. Thiết kế một `gate evidence JSON` cho G1 có rule/version, scope/grain, observed/threshold, expected vs actual scanned, source manifest, cutoff và reason.
18. Viết query SQL xác định các **nhóm posting trùng** bằng `GROUP BY tenant_id,ledger_id,posting_id HAVING COUNT(*)>1`; phân biệt số nhóm và số dòng trong nhóm.
19. Viết truy vấn kiểm tra các gate **bắt buộc nhưng không có measurement** bằng `LEFT JOIN` từ `dq_run_expected_gates`.
20. Viết công thức điều kiện để kết luận `ELIGIBLE_TO_PUBLISH` và chỉ ra vị trí kiểm tra score floor.
21. Một release có 12 expected gates, gồm 2 N/A có evidence, 8 PASS, 1 FAIL và 1 pending. Tính applicable count, coverage và trạng thái release.
22. Nếu bổ sung một gate mới qua `policy_version=V5`, các snapshot cũ đã chốt với V4 có tự đổi outcome không? Làm thế nào so V4 và V5 trên cùng source để hiểu thay đổi?
23. Nếu evaluator trả `observed_value=0` nhưng thiếu `evidence_ref` và `scanned_n`, outcome đúng là gì? Vì sao?
24. Nếu score tổng tăng nhưng số waiver tăng nhanh, dashboard cần theo dõi thêm metric nào ngoài score?
25. Nếu một gate theo tỷ lệ có threshold `LE 0.001` (tỷ phần), và có 10 errors trên 10.000 eligible records, rule có đạt không? Nếu có 11 errors?
26. Một nhóm quốc gia có mức `record_accuracy=94%` nhưng toàn hệ thống 99%. Nếu quốc gia đó là khu vực tuân thủ trọng yếu, nên đặt gate/cảnh báo theo scope nào?
27. Thiết kế quy trình khắc phục khi G1 FAIL: owner, dữ liệu nguồn, logic idempotency, data revision, re-evaluation và downstream notification.
28. Khi chạy SQL và Java cùng rule, cần so những thông tin gì ngoài `weighted_score` để chứng minh kết quả parity?
29. Nếu một gate FAIL và một gate chưa có kết quả do timeout, bạn ưu tiên BLOCKED hay INDETERMINATE? Có nên làm mất thông tin timeout không?
30. Nếu tất cả gate PASS và score đạt floor nhưng approver chưa duyệt, có được đánh `PUBLISHED` không? Trạng thái phù hợp là gì?

### 21.3. Đáp án định hướng

**Câu 1–5:**

- Điểm R1:

\[
0,20(99,0)+0,20(100,0)+0,20(97,0)
+0,15(98,0)+0,15(99,8)+0,10(96,0)
=98,47.
\]

- Chỉ dùng score floor thì 98,47 ≥95 sẽ cho qua, nhưng **G1 có một nhóm duplicate** và G4 chưa đánh giá được. Gate G1 là **FAIL**; G2 và G3 **PASS**; G4 **REFERENCE_NOT_READY/INDETERMINATE**.
- Vì G1 FAIL, R1 là **`BLOCKED_MANDATORY`**; vẫn phải lưu G4 pending. Một lỗi duplicate posting quan trọng không được điểm trung bình bù trừ.
- Khi sửa G1 ở R2 nhưng G4 vẫn pending, **`INDETERMINATE`** nếu các mandatory gates khác PASS.
- Nếu mọi gate PASS nhưng score 93<95, outcome **`BELOW_SCORE_FLOOR`**. Không được sửa policy trong cùng run để vượt score; muốn đổi floor phải có policy mới và phê duyệt.

**Câu 6–10:**

- N/A phải có **contract applicability, source manifest, scope, decision provenance, thời gian/version và evidence** chứng minh không thuộc phạm vi. Rule chưa chạy là **NOT_EVALUATED**, không phải N/A.
- `gate_results` không quyết định danh mục kỳ vọng. Gate thứ tư thiếu measurement phải hiện trong `expected LEFT JOIN actual` và được tính vào pending.
- Field completeness `9991/10000×100%=99,91%`. **G3 FAIL** vì `missing_n=9>0`, dù completeness tương đối cao.
- `99,8996%` **chưa đạt** `99,9%`. Không so một số đã làm tròn để cho PASS.
- Mẫu SRS 100 dòng không trùng không chứng minh full snapshot 100.000 dòng không trùng; G1 `FULL_CENSUS` cần kiểm đủ hoặc phương thức chứng minh tương đương được policy duyệt. Không dùng sample outcome thay nghĩa gate.

**Câu 11–16:**

- Thiếu accuracy: `INDETERMINATE_SCORE`, không renormalize 0,80 nếu policy yêu cầu sáu chiều.
- Thiếu source phải là **`FRAME/SOURCE_INCOMPLETE`**, không kết luận mọi gate tổng thể PASS dựa trên một nguồn đã nạp.
- Không cộng chênh lệch **VND và EUR** để triệt tiêu. G2 phải được kiểm **theo từng currency** với đơn vị và nguồn có thẩm quyền.
- `FAIL` có bằng chứng vi phạm; `EVALUATION_ERROR` không có kết luận đáng tin; `NOT_APPLICABLE` có chứng cứ không thuộc scope. Gộp sẽ phá decision logic và audit.
- Waiver là ngoại lệ được phê duyệt **khi gate vẫn áp dụng**, không phải N/A hoặc PASS. Với gate non-waivable, **không có waiver hợp lệ** trong phạm vi policy.
- Sau quarantine, full coverage có thể vẫn không đạt; cần công bố số expected/quarantined/published, quyết định release scope và quy tắc đối soát. Không giấu record lỗi khỏi mẫu số.

**Câu 17–23:**

- Evidence tối thiểu: `run_id, dataset_snapshot_id, policy_version, gate_id, gate_rule_version, scope/grain, metric_name/unit, comparator, threshold, observed_value, expected_scanned_n, scanned_n, evidence_ref, source_manifest_id, as_of, evaluated_at, reason_code`.
- Đếm `COUNT(*)` trên `GROUP BY tenant,ledger,posting HAVING COUNT(*)>1` cho **nhóm trùng**; `SUM(rows_in_group)` cho số dòng nằm trong nhóm và `SUM(rows_in_group-1)` cho dòng dư.
- `LEFT JOIN` từ manifest expected giúp thấy gate thiếu row actual. Những missing rows không phải PASS.
- `ELIGIBLE_TO_PUBLISH` cần nguồn/policy/manifest finalized, mọi gate applicable PASS hoặc N/A hợp lệ có chứng cứ, không có unknown, dimension scores đủ và hợp lệ, score ≥ floor và approval phù hợp.
- Với 12 expected gồm 2 N/A: `applicable=10`; `resolved applicable=8+1=9`; coverage `9/10=90%`. Outcome **BLOCKED** vì một FAIL, đồng thời còn một pending.
- Policy V5 phải có version mới; kết quả V4 đã công bố vẫn là lịch sử V4. Có thể chạy shadow V4/V5 trên **cùng snapshot và cutoff** để so tác động policy thay vì khẳng định dữ liệu đột ngột đổi.
- `observed_value=0` nhưng thiếu evidence/coverage ⇒ **`INDETERMINATE`**, không thể chứng minh đã đo toàn bộ.

**Câu 24–30:**

- Theo dõi `waiver_count`, `nonwaivable_fail_n`, `gate_failure_rate`, `manifest/measurement coverage`, `reason_codes` và thời gian giải quyết.
- `10/10000=0,001` **bằng** ngưỡng `LE 0.001` nên PASS nếu đủ coverage và policy cho phép; `11/10000=0,0011` lớn hơn nên FAIL.
- Một vùng trọng yếu cần gate theo **country/tenant/merchant scope**, không để tỷ lệ toàn tập 99% che thất bại 94% ở vùng đó.
- Sửa G1 phải điều tra raw/source event và grain, sửa duplication tại nguồn hoặc ingestion, version lại snapshot, chạy lại **tất cả** gate và đối soát downstream.
- SQL–Java parity cần cùng snapshot, policy/rule version, metric units, threshold comparator, applicability, scanned/expected counts, score dimensions, weights, source references, evidence và final decision.
- Một FAIL + một timeout ⇒ **`BLOCKED_MANDATORY`** về phát hành; ghi timeout là **indeterminate** ở gate đó để vận hành không bỏ sót.
- Gate PASS và score đạt nhưng approval chưa xong ⇒ **chưa PUBLISHED**; có thể `ELIGIBLE_TECHNICALLY/WAITING_APPROVAL` tùy state model.

## 22. Checklist triển khai

- [ ] Xác định **data product, purpose, risk tier, snapshot, grain, tenant/source và cutoff** trước khi chấm điểm.
- [ ] Quy định rõ **sáu chiều DQ**, nguồn điểm, mẫu số, scope và rule version.
- [ ] Kiểm tra `weight≥0`, `sum(weights)=1` và mọi required dimension có score/evidence đủ coverage.
- [ ] Không renormalize bỏ dimension thiếu nếu policy không cho; không làm tròn score trước khi so floor.
- [ ] Xác lập hard gates dựa trên rủi ro nghiệp vụ, không biến mọi metric thành hard gate tùy tiện.
- [ ] Định nghĩa rõ `gate_id`, condition, metric name, comparator, threshold, unit, phạm vi, grain, severity và owner.
- [ ] Mỗi gate có **policy version** và hiệu lực; lưu source/reference snapshot và `as_of`.
- [ ] Tách **expected gates manifest** khỏi **actual measurements**; không suy gate kỳ vọng từ các hàng đã chạy.
- [ ] Dùng `LEFT JOIN`, missing measurement => `INDETERMINATE`, không `COALESCE(NULL,0)` rồi PASS.
- [ ] Kiểm tra **scanned_n, expected_n, source manifest, record IDs và evidence refs**, không chỉ số lượng.
- [ ] Tách `PASS/FAIL/NOT_EVALUATED/EVALUATION_ERROR/REFERENCE_NOT_READY/NOT_APPLICABLE`.
- [ ] Chỉ chấp nhận N/A khi có bằng chứng scope và policy cho phép.
- [ ] **Một hard gate FAIL chặn phát hành**, dù weighted score cao; không cộng điểm để bù.
- [ ] Nếu không FAIL nhưng bất kỳ gate required nào chưa sẵn sàng, kết luận **INDETERMINATE**.
- [ ] Chỉ xét **score floor sau** khi gate applicable đầy đủ và đạt; tách BELOW_SCORE_FLOOR khỏi FAIL gate.
- [ ] Không coi **ELIGIBLE_TO_PUBLISH** là đã PUBLISHED; approval và publication có bước riêng.
- [ ] Với gate theo tỷ lệ, ghi mẫu số, sampling design và uncertainty; không dùng “0 lỗi trong mẫu” như “0 lỗi toàn tập”.
- [ ] Nếu dữ liệu có nhiều currency, segment hoặc partition, kiểm từng scope trước khi tổng hợp; không cộng chênh lệch khác đơn vị.
- [ ] Không xóa record lỗi khỏi tập kỳ vọng để làm tỷ lệ/gate đẹp hơn; quarantine phải có lineage và coverage report.
- [ ] Quản lý gate **non-waivable** và ngoại lệ có quyền, hạn hiệu lực, reason, evidence; waiver không làm FAIL thành PASS.
- [ ] Ghi rõ **blocking gate IDs, threshold, observed, scanned coverage, reference and source IDs** ở mỗi release decision.
- [ ] Giám sát gate FAIL, UNKNOWN, N/A, manifest drift, score theo chiều, source-level failures và waiver trends.
- [ ] Test biên `EQ/LE/LT/GE/GT`, `NULL`, expected=0, no policy, missing dimension, extra measurement, wrong version và timeout.
- [ ] Test SQL–Java parity và replay từ cùng snapshot/manifest, code/build và policy versions.
- [ ] Khắc phục bằng snapshot/run mới, giữ lịch sử và `supersedes`; không overwrite raw hoặc sự kiện FAIL cũ.
- [ ] Phân biệt kết luận kỹ thuật từ data quality với quyết định nghiệp vụ/pháp lý cuối cùng theo quyền phê duyệt.

## Ghi nhớ

**Điểm trung bình có trọng số cho biết chất lượng tổng thể theo một mô hình; điều kiện bắt buộc bảo vệ các yêu cầu không thể bù trừ.** Một snapshot `98,47/100` vẫn có thể gây hại nếu chứa một posting trùng, một tham chiếu tài khoản sai hoặc một kỳ dữ liệu quan trọng bị thiếu. Do đó, trong module **DATA_QUALITY**, hãy thiết kế **policy có phiên bản, expected gate manifest độc lập, bằng chứng đầy đủ, thứ tự ưu tiên FAIL → INDETERMINATE → score floor → eligibility**, và giám sát cả gate lẫn score theo đúng mẫu số. SQL/Java giúp thực thi nhất quán; **người sở hữu dữ liệu, nguồn chuẩn, phạm vi áp dụng, khả năng truy vết và quy trình khắc phục** mới khiến kết quả chấm điểm có giá trị để quyết định phát hành và sử dụng dữ liệu an toàn.





